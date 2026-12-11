"""Where an installation's files are, whichever folder a script is started from, and whether
the installation is in a state to run.

Standard library only. The scripts import this before anything else, so that started with the
wrong Python, which has none of HVACTrend's packages, they can still say so plainly.

Three things, each from a user's first week (December 2026):
- Started from another folder, a script missed config/config.yaml. And a config found by
  name alone would still have pointed storage.path at a new, empty database in that folder,
  because the database layer makes its own folder. `run_from_root`.
- Double-clicked, a .py file runs with whatever Python Windows has for .py files, not the
  installation's own .venv: its imports fail and the window closes before the error can be
  read. `wrong_python`, `explain_wrong_python`.
- Moved after install.bat ran, an installation still points its .venv at the old folder:
  `.venv\\Scripts\\pip.exe` and anything that imports HVACTrend through the .venv break, and
  Python prints a warning on every start. `installed_from`, `moved_message`.
"""

from __future__ import annotations

import ast
import os
import re
import sys
from pathlib import Path
from typing import Callable, MutableMapping, Optional, Sequence

#: The environment variable serve.py reads its config path from.
CONFIG_ENV = "HVACTREND_CONFIG"
WINDOWS = os.name == "nt"


def _same(a: "str | os.PathLike[str]", b: "str | os.PathLike[str]") -> bool:
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def _absolute(value: str, here: Path) -> str:
    if not value:
        return value
    return os.path.abspath(os.path.join(here, os.path.expanduser(value)))


def _names_option(token: str, options: Sequence[str]) -> bool:
    """`token` is one of `options`, or a prefix argparse would accept for one (--conf)."""
    return len(token) > 2 and token.startswith("--") and any(o.startswith(token) for o in options)


def run_from_root(root: "str | os.PathLike[str]", *, argv: Optional[list] = None,
                  path_options: Sequence[str] = ("--config",),
                  env: Optional[MutableMapping[str, str]] = None) -> None:
    """Make a script do the same thing whichever folder it is started from.

    A path the user typed keeps meaning a file relative to the folder they typed it in: the
    value of each of `path_options` in `argv`, and HVACTREND_CONFIG. Then the working folder
    becomes the installation, so the default config/config.yaml, every relative path inside it
    (storage.path, the backup and log folders) and every default in the code mean the same
    files they do when started there. serve.py has always done this last part, for Task
    Scheduler, which starts a task in System32.

    Call it once, in a script's `if __name__ == "__main__":` block, before main(). Never in
    main() itself: the tests call main() and must keep their own working folder.
    """
    argv = sys.argv if argv is None else argv
    env = os.environ if env is None else env
    here = Path.cwd()
    i = 1
    while i < len(argv):
        token = str(argv[i])
        if token == "--":
            break
        name, eq, value = token.partition("=")
        if _names_option(name, path_options):
            if eq:
                argv[i] = f"{name}={_absolute(value, here)}"
            elif i + 1 < len(argv):
                argv[i + 1] = _absolute(str(argv[i + 1]), here)
                i += 1
        i += 1
    if env.get(CONFIG_ENV):
        env[CONFIG_ENV] = _absolute(env[CONFIG_ENV], here)
    os.chdir(root)


# ── the installation's own Python ──────────────────────────────────────────────────────────
def venv_python(root: "str | os.PathLike[str]") -> Path:
    return Path(root) / ".venv" / ("Scripts/python.exe" if WINDOWS else "bin/python")


def _module_missing(name: str) -> bool:
    import importlib.util
    try:
        return importlib.util.find_spec(name) is None
    except (ImportError, ValueError):
        return True


def wrong_python(root: "str | os.PathLike[str]", *, prefix: Optional[str] = None,
                 missing: Callable[[str], bool] = _module_missing) -> Optional[str]:
    """Why this is not the Python to run HVACTrend at `root` with, or None when it is.

    "other": the installation has its own .venv and this is not it.
    "not-installed": there is no .venv, and this Python lacks HVACTrend's packages.
    A developer's own environment, with the packages and no .venv here, is fine.
    """
    venv = Path(root) / ".venv"
    here = sys.prefix if prefix is None else prefix
    if (venv / "pyvenv.cfg").exists():
        return None if _same(here, venv) else "other"
    if any(missing(m) for m in ("yaml", "bacpypes3")):
        return "not-installed"
    return None


def _wait_for_enter() -> None:
    """Keep a double-clicked window open until its message has been read."""
    try:
        if sys.stdin is not None and sys.stdin.isatty():
            input("\nPress Enter to close this window.")
    except (EOFError, KeyboardInterrupt, OSError):
        pass


def explain_wrong_python(root: "str | os.PathLike[str]", script: str, launcher: str,
                         args: str = "", *, why: Optional[str] = None) -> None:
    """Stop, with what to do instead, when this is not the installation's own Python. Call it
    before importing anything outside the standard library."""
    why = wrong_python(root) if why is None else why
    if why is None:
        return
    py = r".venv\Scripts\python" if WINDOWS else ".venv/bin/python"
    path = f"scripts{os.sep}{script}"
    command = f"{py} {path}" + (f" {args}" if args else "")
    if why == "not-installed":
        lines = ["HVACTrend is not installed in this folder yet.",
                 "Double-click install.bat first." if WINDOWS else "Run ./install.sh first."]
    else:
        lines = [f"This was started with a Python that is not HVACTrend's own ({sys.executable}),",
                 "so it cannot find the packages HVACTrend installed for itself.", ""]
        if WINDOWS:
            lines += [f"Double-click {launcher} in the HVACTrend folder instead. Or open a Command",
                      "Prompt in that folder and type:"]
        else:
            lines += ["In the HVACTrend folder, run:"]
        lines += ["", f"    {command}"]
    print("\n".join(lines))
    _wait_for_enter()
    raise SystemExit(2)


# ── a moved installation ───────────────────────────────────────────────────────────────────
def _site_packages(venv: Path) -> list[Path]:
    found = [venv / "Lib" / "site-packages"] + sorted(venv.glob("lib/python*/site-packages"))
    return [p for p in found if p.is_dir()]


def _editable_src(site: Path) -> Optional[Path]:
    """The src folder an editable install of hvactrend in `site` points at.

    setuptools writes either a .pth file holding the path (what HVACTrend's src layout gets)
    or, in its strict mode, a finder module holding a mapping to the package folder."""
    for pth in sorted(site.glob("__editable__*hvactrend*.pth")):
        for line in pth.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if line and not line.startswith(("#", "import ", "import\t")):
                return Path(line)
    for finder in sorted(site.glob("__editable___hvactrend*finder.py")):
        m = re.search(r"^MAPPING\s*(?::[^=\n]*)?=\s*(\{.*?\})\s*$",
                      finder.read_text(encoding="utf-8", errors="replace"), re.M | re.S)
        try:
            mapping = ast.literal_eval(m.group(1)) if m else {}
        except (ValueError, SyntaxError):
            mapping = {}
        if isinstance(mapping, dict) and mapping.get("hvactrend"):
            return Path(mapping["hvactrend"]).parent
    return None


def _venv_made_in(venv: Path) -> Optional[Path]:
    """The folder pyvenv.cfg says the .venv was made in, from its `command` line (Python 3.11+
    writes one: `<python> -m venv <folder>`)."""
    try:
        text = (venv / "pyvenv.cfg").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    m = re.search(r"^command\s*=.*?\s-m\s+venv\s+(.+?)\s*$", text, re.M)
    if not m:
        return None
    made = m.group(1).strip()
    while made.startswith("-"):                  # options (--upgrade-deps) come before it
        made = made.split(None, 1)[1] if len(made.split(None, 1)) > 1 else ""
    made = made.strip('"')
    return Path(made) if made and os.path.isabs(made) else None


def installed_from(root: "str | os.PathLike[str]") -> Optional[Path]:
    """The folder this installation was installed in, when that is not `root`: it was moved
    (or copied) after install.bat ran. None when it is `root`, or when there is nothing to go
    on (no .venv yet).

    The editable install's pointer to src decides. pyvenv.cfg is only asked when there is no
    editable install: install.bat rewrites the pointer in a moved folder but leaves
    pyvenv.cfg as it was."""
    root = Path(root)
    venv = root / ".venv"
    if not (venv / "pyvenv.cfg").exists():
        return None
    for site in _site_packages(venv):
        src = _editable_src(site)
        if src is not None:
            return None if _same(src, root / "src") else src.parent
    made = _venv_made_in(venv)
    if made is not None and not _same(made, venv):
        return made.parent
    return None


def moved_message(root: "str | os.PathLike[str]", old: "str | os.PathLike[str]") -> str:
    if WINDOWS:
        fix = ["Double-click install.bat in this folder once, to update the install for its new",
               "place. It keeps your settings and your data, and it needs the internet.",
               "",
               "If HVACTrend runs as a service, run scripts\\windows\\install-service.ps1 again",
               "afterwards, as administrator: its tasks still start the copy in the old folder."]
    else:
        fix = ["Run ./install.sh once in this folder, to update the install for its new place.",
               "It keeps your settings and your data, and it needs the internet.",
               "",
               "If HVACTrend runs as a service, point its unit files at the new folder too."]
    return "\n".join(["This HVACTrend folder was moved after it was installed.",
                      f"  Installed in: {old}",
                      f"  Now in:       {Path(root)}",
                      ""] + fix)
