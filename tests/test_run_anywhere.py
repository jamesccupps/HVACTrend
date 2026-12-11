"""Running HVACTrend's scripts the way a first-time user does (a user's first week, 2026-12):
from another folder, by double-click with the wrong Python, and after moving the folder.

- Started from scripts\\, discover.py missed config/config.yaml; and a config found by name
  alone would have pointed storage.path at a new, empty database there.
- Double-clicked, a .py file ran with Windows' own Python and closed before its error could be
  read.
- Moved after install.bat ran, the .venv still pointed at the old folder.
"""

import importlib.util
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from hvactrend import paths

REPO = Path(__file__).resolve().parents[1]
WIN = os.name == "nt"


def _install(tmp_path: Path) -> Path:
    """A copy of this installation's code and config, as a user's folder holds it."""
    inst = tmp_path / "HVACTrend"
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    for d in ("src", "scripts", "db"):
        shutil.copytree(REPO / d, inst / d, ignore=ignore)
    (inst / "config").mkdir()
    shutil.copy(REPO / "config" / "config.example.yaml", inst / "config" / "config.yaml")
    return inst


def _run(script: Path, *args: str, cwd: Path, python=(sys.executable,), env=None):
    return subprocess.run([*python, str(script), *args], cwd=cwd, capture_output=True,
                          text=True, timeout=180, stdin=subprocess.DEVNULL, env=env)


# ── from any folder ────────────────────────────────────────────────────────────────────────
def test_a_script_started_from_another_folder_uses_its_own_config_and_database(tmp_path):
    inst = _install(tmp_path)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    r = _run(inst / "scripts" / "select_trend_points.py", cwd=elsewhere)
    assert r.returncode == 0, r.stdout + r.stderr
    assert (inst / "data" / "hvactrend.db").exists()      # storage.path, from the install
    assert not (elsewhere / "data").exists()               # not a second, empty database


def test_a_typed_config_means_the_folder_it_was_typed_in(tmp_path):
    inst = _install(tmp_path)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    text = (inst / "config" / "config.yaml").read_text(encoding="utf-8")
    mine = text.replace('path: "data/hvactrend.db"', 'path: "data/mine.db"')
    assert mine != text
    (elsewhere / "mine.yaml").write_text(mine, encoding="utf-8")
    r = _run(inst / "scripts" / "select_trend_points.py", "--config", "mine.yaml", cwd=elsewhere)
    assert r.returncode == 0, r.stdout + r.stderr
    # the file they named was read; the relative paths inside it still mean the installation
    assert (inst / "data" / "mine.db").exists()
    assert not (elsewhere / "data").exists()


def test_run_from_root_keeps_typed_paths_and_moves_to_the_install(tmp_path, monkeypatch):
    root, here = tmp_path / "install", tmp_path / "here"
    root.mkdir()
    here.mkdir()
    monkeypatch.chdir(here)
    argv = ["x", "--config", "a.yaml", "--timeout", "3", "--config=sub/b.yaml", "--conf", "c.yaml",
            "--", "--config", "untouched"]
    env = {paths.CONFIG_ENV: "cfg/d.yaml"}
    paths.run_from_root(root, argv=argv, env=env)
    assert Path.cwd() == root.resolve() or os.path.samefile(Path.cwd(), root)
    assert argv[2] == str(here / "a.yaml")
    assert argv[4] == "3"                                   # not a path option: as typed
    assert argv[5] == "--config=" + str(here / "sub" / "b.yaml")
    assert argv[7] == str(here / "c.yaml")                  # an abbreviation argparse accepts
    assert argv[-1] == "untouched"                          # after "--", nothing is an option
    assert env[paths.CONFIG_ENV] == str(here / "cfg" / "d.yaml")


def test_run_from_root_leaves_absolute_paths_and_takes_other_path_options(tmp_path, monkeypatch):
    root = tmp_path / "install"
    root.mkdir()
    monkeypatch.chdir(tmp_path)
    absolute = str(tmp_path / "x.db")
    argv = ["init_db", "--db", absolute, "--schema", "s.sql", "--config", "c.yaml"]
    paths.run_from_root(root, argv=argv, path_options=("--db", "--schema"), env={})
    assert argv[2] == absolute
    assert argv[4] == str(tmp_path / "s.sql")
    assert argv[6] == "c.yaml"                              # not one of this script's paths


def test_every_script_runs_from_its_install():
    """One rule, one helper (CONTRIBUTING, lesson 4): a script added later without it would
    miss config/config.yaml, or make a new database, when started from another folder."""
    missing = [f.name for f in sorted((REPO / "scripts").glob("*.py"))
               if '__name__ == "__main__"' in f.read_text(encoding="utf-8")
               and "run_from_root(" not in f.read_text(encoding="utf-8")]
    assert not missing, f"scripts without run_from_root: {missing}"


# ── the wrong Python ───────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("script", ["discover.py", "commission.py", "configure.py"])
def test_the_launched_scripts_check_their_python_before_any_package_import(script):
    """Before every import that needs a package, inside a function or not (configure.py
    imports its database layer late)."""
    text = (REPO / "scripts" / script).read_text(encoding="utf-8")
    guard = text.index("explain_wrong_python(")
    heavy = [m.start() for m in re.finditer(r"^[ \t]*(from hvactrend\.(?!paths)\S+ import|"
                                            r"from hvactrend import|import (yaml|bacpypes3))",
                                            text, re.M)]
    assert heavy and guard < min(heavy)


def test_wrong_python_knows_its_own_venv_from_another(tmp_path):
    venv = tmp_path / ".venv"
    venv.mkdir()
    (venv / "pyvenv.cfg").write_text("home = x\n", encoding="utf-8")
    assert paths.wrong_python(tmp_path, prefix=str(venv)) is None
    assert paths.wrong_python(tmp_path, prefix=str(tmp_path / "elsewhere")) == "other"


def test_wrong_python_without_a_venv_asks_for_the_packages(tmp_path):
    assert paths.wrong_python(tmp_path, missing=lambda m: True) == "not-installed"
    assert paths.wrong_python(tmp_path, missing=lambda m: False) is None   # a developer's setup


def test_a_double_clicked_discover_says_what_to_run_instead(tmp_path):
    inst = _install(tmp_path)
    (inst / ".venv").mkdir()
    (inst / ".venv" / "pyvenv.cfg").write_text("home = x\n", encoding="utf-8")
    r = _run(inst / "scripts" / "discover.py", cwd=inst / "scripts")   # this Python, not .venv
    assert r.returncode == 2, r.stdout + r.stderr
    assert "not HVACTrend's own" in r.stdout
    want = (r".venv\Scripts\python scripts\discover.py --identify" if WIN
            else ".venv/bin/python scripts/discover.py --identify")
    assert want in r.stdout
    if WIN:
        assert "discover.bat" in r.stdout
    assert "Traceback" not in r.stderr


# ── a moved installation ───────────────────────────────────────────────────────────────────
def _venv(root: Path, *, posix: bool = False) -> Path:
    venv = root / ".venv"
    site = venv / ("lib/python3.13/site-packages" if posix else "Lib/site-packages")
    site.mkdir(parents=True)
    (venv / "pyvenv.cfg").write_text("home = x\n", encoding="utf-8")
    return site


@pytest.mark.parametrize("posix", [False, True])
def test_a_moved_install_is_found_from_its_editable_pointer(tmp_path, posix):
    root, old = tmp_path / "now", tmp_path / "was" / "HVACTrend"
    site = _venv(root, posix=posix)
    pth = site / "__editable__.hvactrend-0.3.0.pth"
    pth.write_text(f"{old / 'src'}\n", encoding="utf-8")
    assert paths.installed_from(root) == old
    pth.write_text(f"{root / 'src'}\n", encoding="utf-8")      # what install.bat writes
    assert paths.installed_from(root) is None


def test_a_moved_install_is_found_from_a_strict_editable_finder(tmp_path):
    root, old = tmp_path / "now", tmp_path / "was"
    site = _venv(root)
    pkg = str(old / "src" / "hvactrend")
    (site / "__editable___hvactrend_0_3_0_finder.py").write_text(
        f"import sys\nMAPPING: dict[str, str] = {{'hvactrend': {pkg!r}}}\nNAMESPACES = {{}}\n",
        encoding="utf-8")
    assert paths.installed_from(root) == old


def test_pyvenv_cfg_is_asked_only_without_an_editable_install(tmp_path):
    root, old = tmp_path / "now", tmp_path / "was"
    site = _venv(root)
    (root / ".venv" / "pyvenv.cfg").write_text(
        f"home = x\ncommand = C:\\py\\python.exe -m venv --upgrade-deps {old / '.venv'}\n",
        encoding="utf-8")
    assert paths.installed_from(root) == old
    # install.bat in the new place rewrites the pointer and leaves pyvenv.cfg as it was
    (site / "__editable__.hvactrend-0.3.0.pth").write_text(f"{root / 'src'}\n", encoding="utf-8")
    assert paths.installed_from(root) is None


def test_no_venv_is_nothing_to_report(tmp_path):
    assert paths.installed_from(tmp_path) is None


def test_check_install_says_what_to_do_using_only_the_standard_library(tmp_path):
    inst = _install(tmp_path)
    old = tmp_path / "Desktop" / "HVACTrend"
    site = _venv(inst)
    (site / "__editable__.hvactrend-0.3.0.pth").write_text(f"{old / 'src'}\n", encoding="utf-8")
    check = inst / "scripts" / "check_install.py"
    # -S: no site-packages, as the launchers run it, so it cannot lean on a package
    r = _run(check, cwd=tmp_path, python=(sys.executable, "-S"))
    assert r.returncode == 3, r.stdout + r.stderr
    assert str(old) in r.stdout and str(inst) in r.stdout
    assert ("install.bat" if WIN else "./install.sh") in r.stdout
    assert ("install-service.ps1" if WIN else "unit files") in r.stdout
    q = _run(check, "--quiet", cwd=tmp_path, python=(sys.executable, "-S"))
    assert q.returncode == 3 and q.stdout.strip() == str(old)
    (site / "__editable__.hvactrend-0.3.0.pth").write_text(f"{inst / 'src'}\n", encoding="utf-8")
    ok = _run(check, cwd=tmp_path, python=(sys.executable, "-S"))
    assert ok.returncode == 0 and ok.stdout == ""


# ── the launchers and the installers ───────────────────────────────────────────────────────
LAUNCHERS = ["start.bat", "discover.bat", "commission.bat", "configure.bat"]


@pytest.mark.parametrize("name", LAUNCHERS)
def test_each_launcher_runs_from_its_folder_with_its_own_python_and_stays_open(name):
    raw = (REPO / name).read_bytes()
    assert raw.count(b"\r\n") == raw.count(b"\n"), "a .bat file is CRLF throughout"
    text = raw.decode("ascii")
    assert 'cd /d "%~dp0"' in text
    assert 'if not exist ".venv\\Scripts\\python.exe"' in text
    assert '".venv\\Scripts\\python.exe" -S scripts\\check_install.py' in text
    assert text.rstrip().splitlines()[-1].strip() == "pause"


def test_discover_bat_identifies_by_default_and_passes_anything_else_on():
    text = (REPO / "discover.bat").read_text(encoding="ascii")
    assert 'if "%~1"=="" (' in text
    assert "scripts\\discover.py --identify" in text
    assert "scripts\\discover.py %*" in text
    assert "scripts\\commission.py %*" in (REPO / "commission.bat").read_text(encoding="ascii")


def test_the_installers_mend_a_moved_folder_and_keep_the_settings():
    ps1 = (REPO / "install.ps1").read_text(encoding="utf-8")
    assert "check_install.py --quiet" in ps1 and "check_install.py }" in ps1
    # an existing config is kept: the wizard runs only when there is none
    assert (ps1.index('Test-Path (Join-Path $PSScriptRoot "config\\config.yaml")')
            < ps1.index("& $venvPy scripts\\configure.py"))
    sh = (REPO / "install.sh").read_text(encoding="utf-8")
    assert "check_install.py --quiet" in sh and "[ -f config/config.yaml ]" in sh
    assert (sh.index("[ -f config/config.yaml ]")
            < sh.index("exec .venv/bin/python scripts/configure.py"))
    svc = (REPO / "scripts" / "windows" / "install-service.ps1").read_text(encoding="utf-8")
    assert "check_install.py" in svc and "was running HVACTrend from" in svc


# ── the wizard ─────────────────────────────────────────────────────────────────────────────
def _load_configure(name: str):
    spec = importlib.util.spec_from_file_location(name, REPO / "scripts" / "configure.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _configure(monkeypatch, tmp_path):
    mod = _load_configure("configure_anywhere")
    target = tmp_path / "config.yaml"
    target.write_text("site: {name: Kept}\n", encoding="utf-8")
    monkeypatch.setattr(mod, "TARGET", target)
    monkeypatch.setattr(mod, "create_db", lambda: None)    # never the real data folder
    monkeypatch.setattr(sys, "argv", ["configure.py"])
    return mod, target


def test_the_wizard_asks_about_an_existing_config_before_its_questions(monkeypatch, tmp_path):
    mod, target = _configure(monkeypatch, tmp_path)
    asked = []
    monkeypatch.setattr("builtins.input", lambda prompt="": asked.append(prompt) or "n")
    monkeypatch.setattr(mod, "interview", lambda: pytest.fail("asked the questions anyway"))
    assert mod.main() == 1
    assert len(asked) == 1 and "already exists" in asked[0]
    assert target.read_text(encoding="utf-8") == "site: {name: Kept}\n"


def test_the_wizard_replaces_it_once_asked_keeping_a_bak(monkeypatch, tmp_path):
    mod, target = _configure(monkeypatch, tmp_path)
    answers = iter(["y"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    monkeypatch.setattr(mod, "interview", lambda: {
        "name": "New", "code": "NEW", "location": "", "ip": "192.0.2.10", "prefix": 24,
        "instance": 3999001, "lan": False, "port": 8000, "lat": "", "lon": ""})
    assert mod.main() == 0
    assert "New" in target.read_text(encoding="utf-8")
    assert (tmp_path / "config.yaml.bak").read_text(encoding="utf-8") == "site: {name: Kept}\n"


def test_the_wizard_names_the_launchers_on_windows():
    mod = _load_configure("configure_next")
    text = mod.windows_paths(mod.NEXT.format(port=8000, **mod.NEXT_WINDOWS))
    for bat in ("discover.bat", "commission.bat", "start.bat"):
        assert f"double-click {bat}" in text
    assert "http://localhost:8000" in text
