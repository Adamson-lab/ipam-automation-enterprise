# Deterministic Serialization Guarantees

Explains sorted dictionary keys, canonical JSON separators in hash computation, and deterministic sorting by `pool_id` and `reservation_id`.

## Operational Reference

- Regional supernet pools are defined in `ipam-pools/*.yaml` and validated against `schema/ipam_pool.schema.json`.
- Workload subnet reservations are defined in `ipam-reservations/*.yaml` and validated against `schema/ipam_reservation.schema.json`.
- System defaults and RFC1918 guardrails are stored in `config/ipam_defaults.json`.
- Execute `PYTHONPATH=src python3 -m ipamctl.cli validate`, `PYTHONPATH=src python3 -m ipamctl.cli compile`, and `python3 -m unittest discover -s tests -p "test_*.py" -v` to verify changes.
