import argparse
import csv
import ipaddress
import json
from pathlib import Path
import sys
from typing import Any

from ipamctl.planner import allocate_vlsm_subnets, detect_pool_overlaps
from ledger.ipam_chain import IpamAuditLedger

ALLOWED_PROVIDERS = {"aws-ipam", "azure-ipam", "gcp-ipam", "onprem-infoblox"}
ALLOWED_ENVIRONMENTS = {"prod", "staging", "dev", "shared-services", "dmz"}
ALLOWED_TIERS = {"core-transit", "workload-compute", "data-tier", "edge-ingress", "management"}
RFC1918_NETWORKS = [
    ipaddress.IPv4Network("10.0.0.0/8"),
    ipaddress.IPv4Network("172.16.0.0/12"),
    ipaddress.IPv4Network("192.168.0.0/16"),
]

POOL_REQUIRED_KEYS = {
    "pool_id",
    "provider",
    "region",
    "environment",
    "supernet_cidr",
    "default_netmask_len",
    "vrf_domain",
    "allow_public_routable",
    "auto_reclaim_orphans",
    "owner_team",
}

RESERVATION_REQUIRED_KEYS = {
    "reservation_id",
    "pool_id",
    "workload_name",
    "tier",
    "requested_prefix_len",
    "vlan_id",
    "dhcp_enabled",
    "dns_reverse_zone",
    "owner_team",
}


def parse_flat_yaml(text: str) -> dict[str, Any]:
    parsed: dict[str, Any] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        k, v = line.split(":", 1)
        key = k.strip()
        val = v.strip().strip('"').strip("'")
        if val.lower() == "true":
            parsed[key] = True
        elif val.lower() == "false":
            parsed[key] = False
        else:
            try:
                parsed[key] = int(val)
            except ValueError:
                parsed[key] = val
    return parsed


def is_rfc1918(net: ipaddress.IPv4Network) -> bool:
    return any(net.subnet_of(priv) for priv in RFC1918_NETWORKS)


def validate_ipam_pool(pool: dict[str, Any]) -> tuple[bool, list[str]]:
    errors: list[str] = []
    missing = sorted(POOL_REQUIRED_KEYS - set(pool.keys()))
    if missing:
        errors.append(f"missing required keys: {', '.join(missing)}")
        return False, errors

    extra = sorted(set(pool.keys()) - POOL_REQUIRED_KEYS)
    if extra:
        errors.append(f"unexpected keys: {', '.join(extra)}")

    if len(str(pool["pool_id"])) < 4:
        errors.append("pool_id must be at least 4 characters")

    provider = str(pool["provider"])
    if provider not in ALLOWED_PROVIDERS:
        errors.append(f"unsupported provider: {provider}")

    if len(str(pool["region"])) < 2:
        errors.append("region must be at least 2 characters")

    env = str(pool["environment"])
    if env not in ALLOWED_ENVIRONMENTS:
        errors.append(f"unsupported environment: {env}")

    allow_pub = pool["allow_public_routable"]
    if type(allow_pub) is not bool:
        errors.append("allow_public_routable must be a boolean")

    if type(pool["auto_reclaim_orphans"]) is not bool:
        errors.append("auto_reclaim_orphans must be a boolean")

    try:
        net = ipaddress.ip_network(str(pool["supernet_cidr"]), strict=True)
        if not isinstance(net, ipaddress.IPv4Network):
            errors.append("supernet_cidr must be IPv4")
        else:
            if net.prefixlen < 8 or net.prefixlen > 24:
                errors.append("supernet_cidr prefix length must be between /8 and /24")
            if allow_pub is False and not is_rfc1918(net):
                errors.append(f"supernet_cidr {net} is not RFC1918 private space while allow_public_routable=false")
    except ValueError as exc:
        errors.append(f"invalid supernet_cidr: {exc}")

    dmask = pool["default_netmask_len"]
    if type(dmask) is not int or dmask < 16 or dmask > 28:
        errors.append("default_netmask_len must be an integer between 16 and 28")

    if len(str(pool["vrf_domain"])) < 2:
        errors.append("vrf_domain must be at least 2 characters")

    if len(str(pool["owner_team"])) < 2:
        errors.append("owner_team must be at least 2 characters")

    return (len(errors) == 0), errors


def validate_ipam_reservation(res: dict[str, Any], known_pools: set[str] | None = None) -> tuple[bool, list[str]]:
    errors: list[str] = []
    missing = sorted(RESERVATION_REQUIRED_KEYS - set(res.keys()))
    if missing:
        errors.append(f"missing required keys: {', '.join(missing)}")
        return False, errors

    extra = sorted(set(res.keys()) - RESERVATION_REQUIRED_KEYS)
    if extra:
        errors.append(f"unexpected keys: {', '.join(extra)}")

    if len(str(res["reservation_id"])) < 4:
        errors.append("reservation_id must be at least 4 characters")

    pid = str(res["pool_id"])
    if len(pid) < 4:
        errors.append("pool_id must be at least 4 characters")
    elif known_pools is not None and pid not in known_pools:
        errors.append(f"unknown pool_id: {pid}")

    if len(str(res["workload_name"])) < 2:
        errors.append("workload_name must be at least 2 characters")

    tier = str(res["tier"])
    if tier not in ALLOWED_TIERS:
        errors.append(f"unsupported tier: {tier}")

    plen = res["requested_prefix_len"]
    if type(plen) is not int or plen < 16 or plen > 28:
        errors.append("requested_prefix_len must be an integer between 16 and 28")

    vlan = res["vlan_id"]
    if type(vlan) is not int or vlan < 1 or vlan > 4094:
        errors.append("vlan_id must be an integer between 1 and 4094")

    for flag_key in ("dhcp_enabled", "dns_reverse_zone"):
        if type(res[flag_key]) is not bool:
            errors.append(f"{flag_key} must be a boolean")

    if len(str(res["owner_team"])) < 2:
        errors.append("owner_team must be at least 2 characters")

    return (len(errors) == 0), errors


def load_yaml_dir(folder: Path) -> list[tuple[str, dict[str, Any]]]:
    if not folder.exists():
        return []
    return [(p.stem, parse_flat_yaml(p.read_text(encoding="utf-8"))) for p in sorted(folder.glob("*.yaml"))]


def validate_repository_state(root: Path) -> tuple[bool, list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    pool_items = load_yaml_dir(root / "ipam-pools")
    res_items = load_yaml_dir(root / "ipam-reservations")
    issues: list[str] = []

    if not pool_items:
        issues.append("no pool YAML files found in ipam-pools/")
        return False, [], [], issues
    if not res_items:
        issues.append("no reservation YAML files found in ipam-reservations/")
        return False, [], [], issues

    pools: list[dict[str, Any]] = []
    seen_pools: set[str] = set()
    for stem, pool in pool_items:
        ok, errs = validate_ipam_pool(pool)
        if not ok:
            issues.append(f"pool {stem}: {'; '.join(errs)}")
        else:
            pid = str(pool["pool_id"])
            if pid in seen_pools:
                issues.append(f"duplicate pool_id: {pid}")
            seen_pools.add(pid)
            pools.append(pool)

    if pools:
        issues.extend(detect_pool_overlaps(pools))

    reservations: list[dict[str, Any]] = []
    seen_res: set[str] = set()
    for stem, res in res_items:
        ok, errs = validate_ipam_reservation(res, known_pools=seen_pools if seen_pools else None)
        if not ok:
            issues.append(f"reservation {stem}: {'; '.join(errs)}")
        else:
            rid = str(res["reservation_id"])
            if rid in seen_res:
                issues.append(f"duplicate reservation_id: {rid}")
            seen_res.add(rid)
            reservations.append(res)

    return (len(issues) == 0), pools, reservations, issues


def compile_ipam_artifacts(root: Path) -> dict[str, Any]:
    ok, pools, reservations, issues = validate_repository_state(root)
    if not ok:
        raise ValueError("; ".join(issues))

    subnets, pool_util = allocate_vlsm_subnets(pools, reservations)
    gen_dir = root / "generated"
    unified_dir = gen_dir / "unified-reports"
    unified_dir.mkdir(parents=True, exist_ok=True)

    ledger = IpamAuditLedger()
    for pool in pools:
        ledger.append("validated_ipam_pool", str(pool["pool_id"]), pool)

    written_files: list[str] = []
    dhcp_scopes: list[dict[str, Any]] = []
    bind_ptr_records: list[str] = [
        "$TTL 3600",
        "; Auto-generated RFC 2317 PTR records from ipamctl",
    ]

    for sub in subnets:
        prov_dir = gen_dir / sub.provider
        prov_dir.mkdir(parents=True, exist_ok=True)
        out_path = prov_dir / f"{sub.reservation_id}.json"
        payload = sub.to_dict()
        out_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        rel_out = str(out_path.relative_to(root))
        written_files.append(rel_out)
        ledger.append("allocated_vlsm_subnet", sub.reservation_id, payload)

        if sub.dhcp_enabled:
            dhcp_scopes.append({
                "reservation_id": sub.reservation_id,
                "provider": sub.provider,
                "vlan_id": sub.vlan_id,
                "subnet": sub.network_address,
                "netmask": sub.netmask,
                "router_option_3": sub.gateway_ip,
                "pool_start": sub.dhcp_range_start,
                "pool_end": sub.dhcp_range_end,
                "domain_name": "corp.internal",
            })

        if sub.dns_reverse_zone:
            gw_last_octet = sub.gateway_ip.split(".")[-1]
            bind_ptr_records.append(
                f"; Zone: {sub.reverse_dns_zone_name} ({sub.allocated_cidr})"
            )
            bind_ptr_records.append(
                f"{gw_last_octet}.{sub.reverse_dns_zone_name}. IN PTR gw-{sub.workload_name}.corp.internal."
            )

    csv_path = unified_dir / "ipam-allocation-matrix.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "reservation_id",
            "pool_id",
            "provider",
            "region",
            "environment",
            "vrf_domain",
            "workload_name",
            "tier",
            "allocated_cidr",
            "gateway_ip",
            "dhcp_range_start",
            "dhcp_range_end",
            "usable_host_ips",
            "vlan_id",
            "dhcp_enabled",
            "dns_reverse_zone",
            "owner_team",
            "posture_tags",
        ])
        for sub in subnets:
            writer.writerow([
                sub.reservation_id,
                sub.pool_id,
                sub.provider,
                sub.region,
                sub.environment,
                sub.vrf_domain,
                sub.workload_name,
                sub.tier,
                sub.allocated_cidr,
                sub.gateway_ip,
                sub.dhcp_range_start,
                sub.dhcp_range_end,
                sub.usable_host_ips,
                sub.vlan_id,
                sub.dhcp_enabled,
                sub.dns_reverse_zone,
                sub.owner_team,
                "|".join(sub.posture_tags),
            ])

    util_path = unified_dir / "pool-utilization-report.json"
    util_path.write_text(json.dumps(pool_util, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    dhcp_path = unified_dir / "dhcp-scopes.json"
    dhcp_path.write_text(json.dumps(dhcp_scopes, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    bind_path = unified_dir / "reverse-dns-zones.txt"
    bind_path.write_text("\n".join(bind_ptr_records) + "\n", encoding="utf-8")

    ledger_report = ledger.to_report()
    ledger_path = unified_dir / "ipam-audit-ledger.json"
    ledger_path.write_text(json.dumps(ledger_report, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    return {
        "pool_count": len(pools),
        "allocated_subnet_count": len(subnets),
        "dhcp_scope_count": len(dhcp_scopes),
        "chain_valid": ledger_report["chain_valid"],
        "head_hash": ledger_report["head_hash"],
        "matrix_csv": str(csv_path.relative_to(root)),
        "utilization_json": str(util_path.relative_to(root)),
        "dhcp_scopes_json": str(dhcp_path.relative_to(root)),
        "reverse_dns_txt": str(bind_path.relative_to(root)),
        "ledger_json": str(ledger_path.relative_to(root)),
        "pool_utilization": pool_util,
    }


def run_validate(root: Path) -> int:
    ok, pools, reservations, issues = validate_repository_state(root)
    if not ok:
        for err in issues:
            print(f"x {err}")
        return 1
    for p in pools:
        print(
            f"ok pool {p['pool_id']}: provider={p['provider']} region={p['region']} "
            f"env={p['environment']} cidr={p['supernet_cidr']} vrf={p['vrf_domain']}"
        )
    for r in reservations:
        print(
            f"ok reservation {r['reservation_id']}: pool={r['pool_id']} workload={r['workload_name']} "
            f"tier={r['tier']} prefix=/{r['requested_prefix_len']} vlan={r['vlan_id']}"
        )
    return 0


def run_plan(root: Path) -> int:
    ok, pools, reservations, issues = validate_repository_state(root)
    if not ok:
        for err in issues:
            print(f"x {err}")
        return 1
    subnets, pool_util = allocate_vlsm_subnets(pools, reservations)
    print(json.dumps({"subnets": [s.to_dict() for s in subnets], "pool_utilization": pool_util}, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ipamctl")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("validate")
    sub.add_parser("plan")
    sub.add_parser("compile")
    args = parser.parse_args(argv)

    root = Path(__file__).resolve().parents[2]
    if args.cmd == "validate":
        return run_validate(root)
    if args.cmd == "plan":
        return run_plan(root)
    if args.cmd == "compile":
        try:
            summary = compile_ipam_artifacts(root)
        except ValueError as exc:
            print(f"x {exc}")
            return 1
        print(json.dumps(summary, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
