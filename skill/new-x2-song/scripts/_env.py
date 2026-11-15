"""Shared paths and the private venv for scripts that talk to ProPresenter.

`ensure_venv()` re-runs the calling script inside `<skill>/.venv`, creating it with
`loro` (reads the song database) and pyobjc ApplicationServices (drives the UI) on first use.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
VENV = os.path.join(SKILL, '.venv')
VPY = os.path.join(VENV, 'bin', 'python3')
PACKAGES = ['loro', 'pyobjc-framework-ApplicationServices']

LIB_DIR = os.path.dirname(os.path.dirname(os.path.dirname(SKILL)))
LIBRARY = os.path.basename(LIB_DIR)
DB = os.path.join(os.path.dirname(os.path.dirname(LIB_DIR)),
                  'DocumentStore', 'workspace-v1.sqlite3')


def ensure_venv(script):
    try:
        import loro  # noqa: F401
        import ApplicationServices  # noqa: F401
        return
    except ImportError:
        if sys.prefix == VENV and os.path.exists(VPY + '.ready'):
            raise
    if not os.path.exists(VPY):
        subprocess.run([sys.executable, '-m', 'venv', VENV], check=True)
    subprocess.run([VPY, '-m', 'pip', 'install', '-q', '--disable-pip-version-check']
                   + PACKAGES, check=True)
    open(VPY + '.ready', 'w').close()
    os.execv(VPY, [VPY, os.path.abspath(script)] + sys.argv[1:])
