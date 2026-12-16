"""Build and run the four-process demo. No third-party Python packages."""
import os, subprocess, sys
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
subprocess.run(['make','demo'],check=True)
os.execv(sys.executable,[sys.executable,'portal.py','--demo',*sys.argv[1:]])
