import json
from pathlib import Path
import sys


def run_doctor(root: Path) -> int:
    failures: list[str] = []
    cfg_path = root / "config" / "ipam_defaults.json"
    pool_schema = root / "schema" / "ipam_pool.schema.json"
    res_schema = root / "schema" / "ipam_reservation.schema.json"
    pools_dir = root / "ipam-pools"
    res_dir = root / "ipam-reservations"

    if not cfg_path.exists():
        failures.append("x missing config/ipam_defaults.json")
    else:
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            if cfg.get("allowed_providers") != ["aws-ipam", "azure-ipam", "gcp-ipam", "onprem-infoblox"]:
                failures.append("x allowed_providers mismatch in config/ipam_defaults.json")
        except Exception as exc:
            failures.append(f"x invalid json in config/ipam_defaults.json: {exc}")

    for sp in (pool_schema, res_schema):
        if not sp.exists():
            failures.append(f"x missing {sp.relative_to(root)}")
        else:
            try:
                json.loads(sp.read_text(encoding="utf-8"))
            except Exception as exc:
                failures.append(f"x invalid json in {sp.relative_to(root)}: {exc}")

    pools = sorted(pools_dir.glob("*.yaml")) if pools_dir.exists() else []
    reservations = sorted(res_dir.glob("*.yaml")) if res_dir.exists() else []
    if not pools:
        failures.append("x no YAML files found in ipam-pools/")
    if not reservations:
        failures.append("x no YAML files found in ipam-reservations/")

    if failures:
        for f in failures:
            print(f)
        return 1

    print(f"ok ipam config, 2 schemas, {len(pools)} pools, and {len(reservations)} reservations verified")
    return 0


if __name__ == "__main__":
    repo_root = Path(__file__).resolve().parents[1]
    sys.exit(run_doctor(repo_root))
