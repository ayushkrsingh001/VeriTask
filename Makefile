.PHONY: install test demo dashboard clean

PYTHON ?= python

install:
	$(PYTHON) -m pip install -r requirements.txt
	$(PYTHON) -m pip install -e . --no-deps --no-build-isolation

test:
	$(PYTHON) -m pytest -q

demo:
	$(PYTHON) -m pip install -r requirements.txt
	$(PYTHON) -m pip install -e . --no-deps --no-build-isolation
	$(PYTHON) -m veritask run-all --count 12 --seed 42

dashboard:
	$(PYTHON) -m streamlit run dashboard/app.py

clean:
	$(PYTHON) -c "import shutil, pathlib; [shutil.rmtree(p, ignore_errors=True) for p in [pathlib.Path('output'), pathlib.Path('.pytest_cache')]]"
