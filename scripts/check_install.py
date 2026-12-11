#!/usr/bin/env python
"""Is this installation in a state to run? Says so plainly when it is not.

    .venv\\Scripts\\python -S scripts\\check_install.py            # exit 0: fine
    .venv\\Scripts\\python -S scripts\\check_install.py --quiet    # print only the old folder

Exit 3: the folder was moved (or copied) after install.bat ran, so the .venv still points at
the old one. install.bat in the new place fixes that, keeping the settings and the data.

start.bat, the other launchers, install.ps1 and the service script run this first. With -S,
Python skips the .venv's site-packages, and with them the warning a moved .venv prints about
the old folder: the message below says what to do about it instead. Standard library only.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from hvactrend.paths import installed_from, moved_message  # noqa: E402

MOVED = 3


def main(argv: "list | None" = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    old = installed_from(ROOT)
    if old is None:
        return 0
    print(old if "--quiet" in argv else moved_message(ROOT, old))
    return MOVED


if __name__ == "__main__":
    from hvactrend.paths import run_from_root
    run_from_root(ROOT)
    raise SystemExit(main())
