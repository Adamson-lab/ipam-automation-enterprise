# RFC1918 Enforcement Guardrail

Explains how `validate_ipam_pool` verifies that supernets fall strictly inside `10.0.0.0/8`, `172.16.0.0/12`, or `192.168.0.0/16` unless `allow_public_routable: true` is explicitly set.

## Operational Reference

- Regional supernet pools are defined in `ipam-pools/*.yaml` and validated against `schema/ipam_pool.schema.json`.
- Workload subnet reservations are defined in `ipam-reservations/*.yaml` and validated against `schema/ipam_reservation.schema.json`.
- System defaults and RFC1918 guardrails are stored in `config/ipam_defaults.json`.
- Execute `PYTHONPATH=src python3 -m ipamctl.cli validate`, `PYTHONPATH=src python3 -m ipamctl.cli compile`, and `python3 -m unittest discover -s tests -p "test_*.py" -v` to verify changes.
