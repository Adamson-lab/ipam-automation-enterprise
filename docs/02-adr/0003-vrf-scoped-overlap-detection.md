# ADR 0003: VRF-Scoped Overlap Detection

Enforces strict non-overlapping CIDR blocks within any shared `vrf_domain` (`vrf-prod-global`, `vrf-shared-transit`, `vrf-nonprod`) before Transit Gateway or Cloud Router peering.

## Operational Reference

- Regional supernet pools are defined in `ipam-pools/*.yaml` and validated against `schema/ipam_pool.schema.json`.
- Workload subnet reservations are defined in `ipam-reservations/*.yaml` and validated against `schema/ipam_reservation.schema.json`.
- System defaults and RFC1918 guardrails are stored in `config/ipam_defaults.json`.
- Execute `PYTHONPATH=src python3 -m ipamctl.cli validate`, `PYTHONPATH=src python3 -m ipamctl.cli compile`, and `python3 -m unittest discover -s tests -p "test_*.py" -v` to verify changes.
