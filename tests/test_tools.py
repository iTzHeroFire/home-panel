"""Tests for tools/ha_config_fix.py (runs with plain Python, no browser)."""
import subprocess, sys, pathlib, tempfile
from helpers import check
TOOL = pathlib.Path(__file__).resolve().parent.parent / "tools" / "ha_config_fix.py"

def _run(text, *args):
    d = pathlib.Path(tempfile.mkdtemp()); f = d / "configuration.yaml"; f.write_text(text, encoding="utf-8")
    r = subprocess.run([sys.executable, "-I", str(TOOL), str(f), *args], capture_output=True, text=True)
    return r, f.read_text(encoding="utf-8")

SAMPLE = """default_config:

shell_command:
  speedtest: /config/speedtest.sh

http:
  use_x_forwarded_for: true

shell_command:
  ookla: speedtest --format=json > /config/www/speed.json
"""

def test_merge_duplicate_shell_command(pw):
    r, out = _run(SAMPLE)
    check("tools: exit code 0", r.returncode == 0, r.stderr)
    check("tools: one shell_command block left", out.count("shell_command:") == 1, out)
    check("tools: both commands kept", "speedtest: /config/speedtest.sh" in out and "ookla: speedtest" in out, out)
    check("tools: other keys untouched", "http:\n  use_x_forwarded_for: true" in out, out)

def test_adds_recorder_once(pw):
    r, out = _run(SAMPLE)
    check("tools: recorder added with 5 days", "recorder:\n  purge_keep_days: 5" in out, out)
    check("tools: noisy entities excluded", all(x in out for x in ("- sun", "- update", "- device_tracker", "sensor.*_signal_level", "number.*_smooth_*")), out)
    r2, out2 = _run(out)
    check("tools: running twice changes nothing", out2 == out and "nothing to change" in r2.stdout, r2.stdout)

def test_keeps_existing_recorder(pw):
    src = "recorder:\n  purge_keep_days: 30\n"
    r, out = _run(src)
    check("tools: existing recorder left alone", out == src and "recorder: already set" in r.stdout, (out, r.stdout))

def test_refuses_non_mapping_duplicate(pw):
    src = "homeassistant:\n  name: Home\nhomeassistant: !include extra.yaml\n"
    r, out = _run(src)
    check("tools: refuses to merge a duplicate that isn't a block", r.returncode != 0 and out == src, (r.returncode, r.stdout, r.stderr))

def test_dry_run_writes_nothing(pw):
    r, out = _run(SAMPLE, "--dry-run")
    check("tools: dry run leaves the file unchanged", out == SAMPLE and "would" in r.stdout.lower(), r.stdout)

def test_identical_duplicate_dropped(pw):
    src = 'default_config:\n\nshell_command:\n  speedtest: "/config/bin/speedtest -f json > /config/www/speed.json"\n\nshell_command:\n  speedtest: "/config/bin/speedtest -f json > /config/www/speed.json"\n\nhttp:\n  use_x_forwarded_for: true\n'
    r, out = _run(src)
    check("tools: identical duplicate blocks merge to one", r.returncode == 0 and out.count("shell_command:") == 1 and out.count("speedtest:") == 1, (r.stdout, out))
    check("tools: http block kept", "http:\n  use_x_forwarded_for: true" in out, out)

def test_conflicting_duplicate_still_refused(pw):
    src = "shell_command:\n  speedtest: a\n\nshell_command:\n  speedtest: b\n"
    r, out = _run(src)
    check("tools: different values under the same name are still refused", r.returncode != 0 and out == src, r.stdout)
