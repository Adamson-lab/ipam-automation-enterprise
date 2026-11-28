from dataclasses import dataclass
import ipaddress
from typing import Any

PROVIDER_RESERVED_HOST_COUNTS: dict[str, int] = {
    "aws-ipam": 5,         # .0 network, .1 VPC router, .2 DNS, .3 future, .255 broadcast
    "azure-ipam": 5,       # .0 network, .1 default gateway, .2/.3 Azure DNS, .255 broadcast
    "gcp-ipam": 4,         # .0 network, .1 default gateway, second-to-last reserved, broadcast
    "onprem-infoblox": 3,  # .0 network, .1 HSRP/VRRP VIP, broadcast
}


@dataclass(frozen=True)
class AllocatedSubnet:
    reservation_id: str
    pool_id: str
    provider: str
    region: str
    environment: str
    vrf_domain: str
    workload_name: str
    tier: str
    allocated_cidr: str
    network_address: str
    broadcast_address: str
    netmask: str
    prefix_len: int
    gateway_ip: str
    dhcp_range_start: str
    dhcp_range_end: str
    total_addresses: int
    usable_host_ips: int
    vlan_id: int
    dhcp_enabled: bool
    dns_reverse_zone: bool
    reverse_dns_zone_name: str
    owner_team: str
    posture_tags: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "reservation_id": self.reservation_id,
            "pool_id": self.pool_id,
            "provider": self.provider,
            "region": self.region,
            "environment": self.environment,
            "vrf_domain": self.vrf_domain,
            "workload_name": self.workload_name,
            "tier": self.tier,
            "allocated_cidr": self.allocated_cidr,
            "network_address": self.network_address,
            "broadcast_address": self.broadcast_address,
            "netmask": self.netmask,
            "prefix_len": self.prefix_len,
            "gateway_ip": self.gateway_ip,
            "dhcp_range_start": self.dhcp_range_start,
            "dhcp_range_end": self.dhcp_range_end,
            "total_addresses": self.total_addresses,
            "usable_host_ips": self.usable_host_ips,
            "vlan_id": self.vlan_id,
            "dhcp_enabled": self.dhcp_enabled,
            "dns_reverse_zone": self.dns_reverse_zone,
            "reverse_dns_zone_name": self.reverse_dns_zone_name,
            "owner_team": self.owner_team,
            "posture_tags": list(self.posture_tags),
        }


def detect_pool_overlaps(pools: list[dict[str, Any]]) -> list[str]:
    """Detect CIDR overlaps across pools sharing the same VRF routing domain."""
    errors: list[str] = []
    parsed: list[tuple[str, str, ipaddress.IPv4Network]] = []
    for pool in pools:
        net = ipaddress.ip_network(str(pool["supernet_cidr"]), strict=True)
        if not isinstance(net, ipaddress.IPv4Network):
            errors.append(f"pool {pool['pool_id']}: only IPv4 networks are supported")
            continue
        parsed.append((str(pool["pool_id"]), str(pool["vrf_domain"]), net))

    for i in range(len(parsed)):
        id_a, vrf_a, net_a = parsed[i]
        for j in range(i + 1, len(parsed)):
            id_b, vrf_b, net_b = parsed[j]
            if vrf_a == vrf_b and net_a.overlaps(net_b):
                errors.append(
                    f"CIDR overlap in VRF '{vrf_a}': pool '{id_a}' ({net_a}) overlaps '{id_b}' ({net_b})"
                )
    return errors


def evaluate_subnet_posture(pool: dict[str, Any], res: dict[str, Any], usable_ips: int) -> list[str]:
    tags: list[str] = []
    if pool.get("environment") == "prod":
        tags.append("prod_protected")
    else:
        tags.append("nonprod_scoped")
    if res.get("dhcp_enabled") is True:
        tags.append("dhcp_managed")
    else:
        tags.append("static_ip_only")
    if res.get("dns_reverse_zone") is True:
        tags.append("ptr_zone_enabled")
    if usable_ips >= 500:
        tags.append("high_density_block")
    return tags


def _compute_reverse_zone(net: ipaddress.IPv4Network) -> str:
    octets = str(net.network_address).split(".")
    if net.prefixlen >= 24:
        return f"{octets[2]}.{octets[1]}.{octets[0]}.in-addr.arpa"
    return f"{octets[1]}.{octets[0]}.in-addr.arpa"


def allocate_vlsm_subnets(
    pools: list[dict[str, Any]],
    reservations: list[dict[str, Any]],
) -> tuple[list[AllocatedSubnet], list[dict[str, Any]]]:
    """
    Deterministic Variable-Length Subnet Masking (VLSM) allocator.
    Sorts reservations within each pool from largest block (smallest prefix length)
    to smallest block (largest prefix length) to eliminate alignment fragmentation.
    """
    pool_map: dict[str, dict[str, Any]] = {str(p["pool_id"]): p for p in pools}
    by_pool: dict[str, list[dict[str, Any]]] = {str(p["pool_id"]): [] for p in pools}

    for res in reservations:
        pid = str(res["pool_id"])
        if pid not in pool_map:
            raise ValueError(f"reservation '{res['reservation_id']}' references unknown pool_id '{pid}'")
        by_pool[pid].append(res)

    allocated_all: list[AllocatedSubnet] = []
    pool_utilization: list[dict[str, Any]] = []

    for pool in sorted(pools, key=lambda x: str(x["pool_id"])):
        pid = str(pool["pool_id"])
        supernet = ipaddress.IPv4Network(str(pool["supernet_cidr"]), strict=True)
        provider = str(pool["provider"])
        reserved_overhead = PROVIDER_RESERVED_HOST_COUNTS.get(provider, 5)

        pool_reqs = sorted(
            by_pool[pid],
            key=lambda r: (int(r["requested_prefix_len"]), str(r["reservation_id"])),
        )

        cursor = int(supernet.network_address)
        supernet_end = int(supernet.broadcast_address)
        allocated_ips_in_pool = 0

        for req in pool_reqs:
            target_prefix = int(req["requested_prefix_len"])
            if target_prefix < supernet.prefixlen:
                raise ValueError(
                    f"reservation '{req['reservation_id']}' requests /{target_prefix}, larger than pool '{pid}' ({supernet})"
                )

            block_size = 1 << (32 - target_prefix)
            remainder = cursor % block_size
            if remainder != 0:
                cursor += block_size - remainder

            if cursor + block_size - 1 > supernet_end:
                raise ValueError(
                    f"pool '{pid}' ({supernet}) exhausted while allocating '{req['reservation_id']}' (/{target_prefix})"
                )

            candidate = ipaddress.IPv4Network((cursor, target_prefix))
            cursor += block_size
            allocated_ips_in_pool += block_size

            gw_ip = str(ipaddress.IPv4Address(int(candidate.network_address) + 1))
            dhcp_start_int = int(candidate.network_address) + max(reserved_overhead, 4)
            dhcp_end_int = int(candidate.broadcast_address) - 2
            if dhcp_start_int > dhcp_end_int:
                dhcp_start_str = gw_ip
                dhcp_end_str = gw_ip
            else:
                dhcp_start_str = str(ipaddress.IPv4Address(dhcp_start_int))
                dhcp_end_str = str(ipaddress.IPv4Address(dhcp_end_int))

            usable_hosts = max(0, block_size - reserved_overhead)
            posture = evaluate_subnet_posture(pool, req, usable_hosts)

            allocated_all.append(
                AllocatedSubnet(
                    reservation_id=str(req["reservation_id"]),
                    pool_id=pid,
                    provider=provider,
                    region=str(pool["region"]),
                    environment=str(pool["environment"]),
                    vrf_domain=str(pool["vrf_domain"]),
                    workload_name=str(req["workload_name"]),
                    tier=str(req["tier"]),
                    allocated_cidr=str(candidate),
                    network_address=str(candidate.network_address),
                    broadcast_address=str(candidate.broadcast_address),
                    netmask=str(candidate.netmask),
                    prefix_len=target_prefix,
                    gateway_ip=gw_ip,
                    dhcp_range_start=dhcp_start_str,
                    dhcp_range_end=dhcp_end_str,
                    total_addresses=block_size,
                    usable_host_ips=usable_hosts,
                    vlan_id=int(req["vlan_id"]),
                    dhcp_enabled=bool(req["dhcp_enabled"]),
                    dns_reverse_zone=bool(req["dns_reverse_zone"]),
                    reverse_dns_zone_name=_compute_reverse_zone(candidate),
                    owner_team=str(req["owner_team"]),
                    posture_tags=posture,
                )
            )

        total_pool_ips = supernet.num_addresses
        free_ips = total_pool_ips - allocated_ips_in_pool
        util_pct = round((allocated_ips_in_pool / total_pool_ips) * 100.0, 2)
        pool_utilization.append({
            "pool_id": pid,
            "provider": provider,
            "region": str(pool["region"]),
            "environment": str(pool["environment"]),
            "vrf_domain": str(pool["vrf_domain"]),
            "supernet_cidr": str(supernet),
            "total_ips": total_pool_ips,
            "allocated_ips": allocated_ips_in_pool,
            "free_ips": free_ips,
            "utilization_percent": util_pct,
            "subnet_count": len(pool_reqs),
        })

    allocated_all.sort(key=lambda s: s.reservation_id)
    return allocated_all, pool_utilization
