# Contributing

1. Add or update supernet pools under `ipam-pools/*.yaml` or workload reservations under `ipam-reservations/*.yaml`.
2. Verify all required keys and constraints against `schema/ipam_pool.schema.json` and `schema/ipam_reservation.schema.json`.
3. Run `PYTHONPATH=src python3 -m ipamctl.cli validate`, `PYTHONPATH=src python3 -m ipamctl.cli compile`, and `python3 -m unittest discover -s tests -p "test_*.py" -v` before opening a pull request.
