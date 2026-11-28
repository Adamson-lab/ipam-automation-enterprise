import json
from pathlib import Path
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ipamctl.cli import (
    compile_ipam_artifacts,
    parse_flat_yaml,
    run_validate,
    validate_ipam_pool,
    validate_ipam_reservation,
)
from ipamctl.planner import allocate_vlsm_subnets, detect_pool_overlaps
from ledger.ipam_chain import IpamAuditLedger
from scripts.doctor import run_doctor


class TestEnterpriseIpamAutomation(unittest.TestCase):
    def test_pool_and_reservation_validation_and_negative_cases(self) -> None:
        valid_pool = {
            "pool_id": "pool-test-01",
            "provider": "aws-ipam",
            "region": "us-east-1",
            "environment": "prod",
            "supernet_cidr": "10.50.0.0/16",
            "default_netmask_len": 24,
            "vrf_domain": "vrf-prod",
            "allow_public_routable": False,
            "auto_reclaim_orphans": True,
            "owner_team": "net-arch",
        }
        ok, errs = validate_ipam_pool(valid_pool)
        self.assertTrue(ok, errs)

        bad_pool = {
            "pool_id": "x",
            "provider": "digitalocean",
            "region": "",
            "environment": "sandbox",
            "supernet_cidr": "8.8.8.0/24",
            "default_netmask_len": 31,
            "vrf_domain": "a",
            "allow_public_routable": False,
            "auto_reclaim_orphans": "yes",
            "owner_team": "x",
        }
        bad_ok, bad_errs = validate_ipam_pool(bad_pool)
        self.assertFalse(bad_ok)
        self.assertGreaterEqual(len(bad_errs), 7)

        valid_res = {
            "reservation_id": "res-test-01",
            "pool_id": "pool-test-01",
            "workload_name": "app-workers",
            "tier": "workload-compute",
            "requested_prefix_len": 24,
            "vlan_id": 150,
            "dhcp_enabled": True,
            "dns_reverse_zone": True,
            "owner_team": "platform",
        }
        r_ok, r_errs = validate_ipam_reservation(valid_res, known_pools={"pool-test-01"})
        self.assertTrue(r_ok, r_errs)

        bad_res = {
            "reservation_id": "no",
            "pool_id": "missing-pool",
            "workload_name": "a",
            "tier": "bad-tier",
            "requested_prefix_len": 12,
            "vlan_id": 5000,
            "dhcp_enabled": 1,
            "dns_reverse_zone": "false",
            "owner_team": "a",
        }
        br_ok, br_errs = validate_ipam_reservation(bad_res, known_pools={"pool-test-01"})
        self.assertFalse(br_ok)
        self.assertGreaterEqual(len(br_errs), 7)

    def test_vrf_overlap_detection_and_vlsm_carving(self) -> None:
        pool_a = {
            "pool_id": "pool-a",
            "provider": "aws-ipam",
            "region": "us-east-1",
            "environment": "prod",
            "supernet_cidr": "10.10.0.0/16",
            "default_netmask_len": 24,
            "vrf_domain": "vrf-global",
            "allow_public_routable": False,
            "auto_reclaim_orphans": True,
            "owner_team": "net",
        }
        pool_overlap = dict(pool_a, pool_id="pool-b", supernet_cidr="10.10.128.0/17")
        overlaps = detect_pool_overlaps([pool_a, pool_overlap])
        self.assertEqual(len(overlaps), 1)
        self.assertIn("overlaps", overlaps[0])

        pool_other_vrf = dict(pool_overlap, vrf_domain="vrf-isolated")
        self.assertEqual(detect_pool_overlaps([pool_a, pool_other_vrf]), [])

        reservations = [
            {
                "reservation_id": "res-small-tgw",
                "pool_id": "pool-a",
                "workload_name": "tgw",
                "tier": "core-transit",
                "requested_prefix_len": 27,
                "vlan_id": 10,
                "dhcp_enabled": False,
                "dns_reverse_zone": False,
                "owner_team": "net",
            },
            {
                "reservation_id": "res-large-eks",
                "pool_id": "pool-a",
                "workload_name": "eks",
                "tier": "workload-compute",
                "requested_prefix_len": 22,
                "vlan_id": 20,
                "dhcp_enabled": True,
                "dns_reverse_zone": True,
                "owner_team": "net",
            },
        ]
        subnets, util = allocate_vlsm_subnets([pool_a], reservations)
        by_id = {s.reservation_id: s for s in subnets}
        self.assertEqual(by_id["res-large-eks"].allocated_cidr, "10.10.0.0/22")
        self.assertEqual(by_id["res-large-eks"].usable_host_ips, 1019)
        self.assertEqual(by_id["res-small-tgw"].allocated_cidr, "10.10.4.0/27")
        self.assertEqual(by_id["res-small-tgw"].usable_host_ips, 27)
        self.assertEqual(util[0]["allocated_ips"], 1056)

    def test_compile_artifacts_and_ledger_tamper(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ipam-pools").mkdir()
            (root / "ipam-reservations").mkdir()
            (root / "ipam-pools" / "p1.yaml").write_text(
                "pool_id: pool-tmp-01\n"
                "provider: gcp-ipam\n"
                "region: us-central1\n"
                "environment: prod\n"
                "supernet_cidr: 10.88.0.0/16\n"
                "default_netmask_len: 24\n"
                "vrf_domain: vrf-prod\n"
                "allow_public_routable: false\n"
                "auto_reclaim_orphans: true\n"
                "owner_team: net-core\n",
                encoding="utf-8",
            )
            (root / "ipam-reservations" / "r1.yaml").write_text(
                "reservation_id: res-tmp-01\n"
                "pool_id: pool-tmp-01\n"
                "workload_name: gke-prod\n"
                "tier: workload-compute\n"
                "requested_prefix_len: 24\n"
                "vlan_id: 300\n"
                "dhcp_enabled: true\n"
                "dns_reverse_zone: true\n"
                "owner_team: net-core\n",
                encoding="utf-8",
            )
            summary = compile_ipam_artifacts(root)
            self.assertEqual(summary["allocated_subnet_count"], 1)
            self.assertTrue(summary["chain_valid"])
            self.assertTrue((root / summary["matrix_csv"]).exists())
            self.assertTrue((root / summary["dhcp_scopes_json"]).exists())
            self.assertTrue((root / summary["reverse_dns_txt"]).exists())
            scopes = json.loads((root / summary["dhcp_scopes_json"]).read_text(encoding="utf-8"))
            self.assertEqual(scopes[0]["router_option_3"], "10.88.0.1")

        ledger = IpamAuditLedger()
        ledger.append("validated_ipam_pool", "p1", {"cidr": "10.88.0.0/16"})
        ledger.append("allocated_vlsm_subnet", "r1", {"cidr": "10.88.0.0/24"})
        self.assertTrue(ledger.verify()[0])

        ledger._entries[0] = ledger._entries[0].__class__(
            seq=1,
            prev_hash="0" * 64,
            operation="validated_ipam_pool",
            entity_id="p1",
            payload_json='{"cidr":"10.99.0.0/16"}',
            entry_hash=ledger._entries[0].entry_hash,
        )
        ok, _ = ledger.verify()
        self.assertFalse(ok)

    def test_repo_doctor_and_validate(self) -> None:
        root = Path(__file__).resolve().parents[1]
        self.assertEqual(run_doctor(root), 0)
        self.assertEqual(run_validate(root), 0)
        parsed = parse_flat_yaml("dhcp_enabled: true\nvlan_id: 110\n")
        self.assertEqual(parsed, {"dhcp_enabled": True, "vlan_id": 110})

    def test_bench_vlsm_allocation(self) -> None:
        pool = {
            "pool_id": "pool-bench",
            "provider": "aws-ipam",
            "region": "us-east-1",
            "environment": "prod",
            "supernet_cidr": "10.0.0.0/16",
            "default_netmask_len": 24,
            "vrf_domain": "vrf-bench",
            "allow_public_routable": False,
            "auto_reclaim_orphans": True,
            "owner_team": "bench",
        }
        reqs = [
            {
                "reservation_id": f"res-{i:03d}",
                "pool_id": "pool-bench",
                "workload_name": f"wl-{i}",
                "tier": "workload-compute",
                "requested_prefix_len": 24,
                "vlan_id": 100 + i,
                "dhcp_enabled": True,
                "dns_reverse_zone": True,
                "owner_team": "bench",
            }
            for i in range(16)
        ]
        iters = 500
        t0 = time.perf_counter()
        for _ in range(iters):
            subs, _ = allocate_vlsm_subnets([pool], reqs)
            self.assertEqual(len(subs), 16)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        print(f"BENCH allocate_vlsm_subnets ({iters} x 16 subnets): {elapsed_ms:.2f} ms ({(elapsed_ms / iters) * 1000:.2f} us/plan)")


if __name__ == "__main__":
    unittest.main()
