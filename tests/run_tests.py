"""Run every test_* function in tests/test_*.py. Usage: python -I tests/run_tests.py [name-filter]"""
import sys, pathlib, importlib.util, traceback
here = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import helpers
from playwright.sync_api import sync_playwright
flt = sys.argv[1] if len(sys.argv) > 1 else ""
with sync_playwright() as pw:
    for f in sorted(here.glob("test_*.py")):
        spec = importlib.util.spec_from_file_location(f.stem, f); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        for name in [n for n in dir(mod) if n.startswith("test_") and (flt in n or flt in f.stem)]:
            try: getattr(mod, name)(pw)
            except Exception as e: helpers.check(f"{f.stem}.{name}", False, "exception: " + "".join(traceback.format_exception_only(type(e), e)).strip()[:400])
fails = [r for r in helpers.RESULTS if not r[1]]
print(f"\n{len(helpers.RESULTS) - len(fails)}/{len(helpers.RESULTS)} passed")
sys.exit(1 if fails else 0)
