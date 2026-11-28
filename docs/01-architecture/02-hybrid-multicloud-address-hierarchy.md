# Hybrid and Multi-Cloud Address Hierarchy

Details regional `/16` supernet delegation across AWS (`10.10.0.0/16`), Azure (`10.20.0.0/16`), GCP (`10.30.0.0/16`), and on-premises Infoblox (`172.24.0.0/16`) within `vrf-prod-global`, `vrf-shared-transit`, and `vrf-nonprod`.

## Operational Reference

- Regional supernet pools are defined in `ipam-pools/*.yaml` and validated against `schema/ipam_pool.schema.json`.
- Workload subnet reservations are defined in `ipam-reservations/*.yaml` and validated against `schema/ipam_reservation.schema.json`.
- System defaults and RFC1918 guardrails are stored in `config/ipam_defaults.json`.
- Execute `PYTHONPATH=src python3 -m ipamctl.cli validate`, `PYTHONPATH=src python3 -m ipamctl.cli compile`, and `python3 -m unittest discover -s tests -p "test_*.py" -v` to verify changes.
