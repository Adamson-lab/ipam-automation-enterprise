# Posture Tags and Tier Classification

Documents `prod_protected`, `nonprod_scoped`, `dhcp_managed`, `static_ip_only`, `ptr_zone_enabled`, and `high_density_block`.

## Operational Reference

- Regional supernet pools are defined in `ipam-pools/*.yaml` and validated against `schema/ipam_pool.schema.json`.
- Workload subnet reservations are defined in `ipam-reservations/*.yaml` and validated against `schema/ipam_reservation.schema.json`.
- System defaults and RFC1918 guardrails are stored in `config/ipam_defaults.json`.
- Execute `PYTHONPATH=src python3 -m ipamctl.cli validate`, `PYTHONPATH=src python3 -m ipamctl.cli compile`, and `python3 -m unittest discover -s tests -p "test_*.py" -v` to verify changes.
