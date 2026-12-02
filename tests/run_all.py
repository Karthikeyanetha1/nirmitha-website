"""Runs every automated check. Usage:  python tests/run_all.py
Each test uses a temporary database, so your real data is never touched.
(a11y.py and perf.py also need Playwright with Chromium, so they are optional.)"""
import pathlib, subprocess, sys
here = pathlib.Path(__file__).resolve().parent
failed = []
for name in ("test_owner", "test_auth2", "test_fb", "test_name", "test_prod", "test_site"):
    r = subprocess.run([sys.executable, str(here / f"{name}.py")], capture_output=True, text=True)
    last = [l for l in r.stdout.strip().splitlines() if l][-1:] or ["(no output)"]
    print(f"{name:12} {'OK  ' if r.returncode == 0 else 'FAIL'} {last[0]}")
    if r.returncode: failed.append(name)
sys.exit(1 if failed else 0)
