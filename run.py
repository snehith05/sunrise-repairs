"""One command to run the API, one command to run the tests.

    python run.py          start the API on http://127.0.0.1:8000
    python run.py test     run the tests

The first run creates a private environment in .venv and installs the exact
versions listed in requirements.txt. Later runs skip that step.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
REQUIREMENTS = ROOT / "requirements.txt"
INSTALLED = VENV / "installed.txt"  # a copy of requirements.txt, saved after a good install


def prepare():
    wanted = REQUIREMENTS.read_text()
    if INSTALLED.exists() and INSTALLED.read_text() == wanted:
        return
    print("First run: installing packages into .venv, about a minute...", flush=True)
    create = [sys.executable, "-m", "venv", "--clear", VENV]
    install = [PYTHON, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "-r", REQUIREMENTS]
    for step in (create, install):
        if subprocess.run(step).returncode != 0:
            sys.exit("Setup failed. The message above says why.")
    INSTALLED.write_text(wanted)


def main():
    if sys.version_info < (3, 10):
        sys.exit("This project needs Python 3.10 or newer. This is Python " + sys.version.split()[0] + ".")
    prepare()
    args = sys.argv[1:]
    if args[:1] == ["test"]:
        command = ["pytest", *args[1:]]
    else:
        command = ["uvicorn", "app.main:create_app", "--factory", *args]
    try:
        return subprocess.run([PYTHON, "-m", *command], cwd=ROOT).returncode
    except KeyboardInterrupt:  # Ctrl+C is the normal way to stop the API
        return 0


if __name__ == "__main__":
    sys.exit(main())
