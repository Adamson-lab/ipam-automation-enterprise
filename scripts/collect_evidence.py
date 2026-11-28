import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ipamctl.cli import compile_ipam_artifacts, run_validate


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    ev_dir = root / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)

    rc_val = run_validate(root)
    compiled = compile_ipam_artifacts(root)
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py", "-v"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    out = {
        "validate_exit_code": rc_val,
        "compile_summary": compiled,
        "unittest_exit_code": proc.returncode,
    }
    (ev_dir / "latest-ipam-automation-run.json").write_text(json.dumps(out, indent=2) + "
", encoding="utf-8")
    print(json.dumps(out, indent=2))
    return 0 if (rc_val == 0 and proc.returncode == 0) else 1


if __name__ == "__main__":
    sys.exit(main())
