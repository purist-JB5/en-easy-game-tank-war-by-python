# -*- coding: utf-8 -*-
"""依次运行 tests 目录下所有 test_*.py，返回退出码。"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
env = dict(os.environ)
env.setdefault("SDL_VIDEODRIVER", "dummy")
env.setdefault("SDL_AUDIODRIVER", "dummy")
env.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
env.setdefault("PYTHONIOENCODING", "utf-8")

files = sorted(f for f in os.listdir(HERE) if f.startswith("test_") and f.endswith(".py"))
failed = []
for f in files:
    r = subprocess.run([sys.executable, os.path.join(HERE, f)], env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    ok = r.returncode == 0
    print(("PASS" if ok else "FAIL"), f)
    if not ok:
        failed.append(f)
        print((r.stdout or "")[-800:])
        print((r.stderr or "")[-800:])
print("\n%d tests, %d failed" % (len(files), len(failed)))
sys.exit(1 if failed else 0)
