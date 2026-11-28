$ErrorActionPreference = "Stop"
$env:PYTHONPATH = "$PWD\src"
python -m ipamctl.cli validate
python -m ipamctl.cli plan
python -m ipamctl.cli compile
python scripts\doctor.py
python -m unittest discover -s tests -p "test_*.py" -v
