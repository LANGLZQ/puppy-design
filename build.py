#!/usr/bin/env python3
import subprocess, sys
cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile", "--windowed",
       "--name", "puppy-design", "--collect-all", "designcore", "puppy_design.py"]
print("Running:", " ".join(cmd)); raise SystemExit(subprocess.call(cmd))
