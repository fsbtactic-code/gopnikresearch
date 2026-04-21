#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
install.py — Banana Intelligence Suite Cross-Platform Installer
-----------------------------------------------------------------
Supports: Windows, macOS, Linux
Python: 3.8+

Usage:
    python install.py              # clone from GitHub + install skills
    python install.py --local      # install from current directory (no clone)
    python install.py --update     # git pull + reinstall skills
"""

import sys
import io
import os
import platform
import subprocess
import shutil
import argparse
from pathlib import Path

# ── UTF-8 output ───────────────────────────────────────────────────────────────
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# ── Config ─────────────────────────────────────────────────────────────────────
REPO_URL      = 'https://github.com/fsbtactic-code/gopnikresearch'
DEFAULT_DIR   = Path.home() / 'gopnikresearch'
MIN_PYTHON    = (3, 8)
OS            = platform.system()   # 'Windows', 'Darwin', 'Linux'

# Claude Code skill directories per OS
CLAUDE_DIRS = {
    'Windows': Path.home() / '.claude' / 'commands',
    'Darwin':  Path.home() / '.claude' / 'commands',
    'Linux':   Path.home() / '.claude' / 'commands',
}
CLAUDE_DIR = CLAUDE_DIRS.get(OS, Path.home() / '.claude' / 'commands')

# Python executable per OS
PYTHON = sys.executable


# ── Terminal colors ─────────────────────────────────────────────────────────────
def c(text, code):
    if OS == 'Windows':
        return text   # color codes unreliable in some Windows terminals
    return f'\033[{code}m{text}\033[0m'

OK   = lambda t: print(f'  [OK]  {t}')
FAIL = lambda t: print(f'  [ERR] {t}')
INFO = lambda t: print(f'  [..] {t}')
HEAD = lambda t: print(f'\n{"="*55}\n  {t}\n{"="*55}')


# ── Step runners ────────────────────────────────────────────────────────────────

def check_python():
    HEAD('Step 1/6  Python version check')
    v = sys.version_info[:2]
    if v >= MIN_PYTHON:
        OK(f'Python {v[0]}.{v[1]} — OK (requires 3.8+)')
        return True
    else:
        FAIL(f'Python {v[0]}.{v[1]} is too old! Need 3.8+')
        if OS == 'Windows':
            print('\n  Download: https://www.python.org/downloads/')
        else:
            print('\n  Run: brew install python3   OR   sudo apt install python3')
        return False


def check_git():
    HEAD('Step 2/6  Git availability')
    if shutil.which('git'):
        OK('git found')
        return True
    FAIL('git not found')
    if OS == 'Windows':
        print('  Download: https://git-scm.com/download/win')
    elif OS == 'Darwin':
        print('  Run: xcode-select --install')
    else:
        print('  Run: sudo apt install git')
    return False


def clone_or_update(target_dir: Path, update: bool = False):
    HEAD('Step 3/6  Repository')
    if update and target_dir.exists() and (target_dir / '.git').exists():
        INFO(f'Updating {target_dir}...')
        r = subprocess.run(['git', 'pull'], cwd=str(target_dir), capture_output=True, text=True)
        if r.returncode == 0:
            OK('git pull successful')
        else:
            FAIL(f'git pull failed: {r.stderr[:100]}')
        return target_dir

    if target_dir.exists() and (target_dir / 'persona_digest.py').exists():
        OK(f'Already cloned: {target_dir}')
        return target_dir

    INFO(f'Cloning {REPO_URL} → {target_dir}')
    r = subprocess.run(['git', 'clone', REPO_URL, str(target_dir)],
                       capture_output=True, text=True)
    if r.returncode == 0:
        OK(f'Cloned to {target_dir}')
    else:
        FAIL(f'Clone failed: {r.stderr[:200]}')
        print('\n  Make sure the repo is public or you have access.')
        sys.exit(1)
    return target_dir


def run_setup(install_dir: Path):
    HEAD('Step 4/6  Running setup.py')
    r = subprocess.run([PYTHON, str(install_dir / 'setup.py')],
                       capture_output=False,   # show output live
                       cwd=str(install_dir))
    if r.returncode == 0:
        OK('setup.py completed')
    else:
        FAIL(f'setup.py exited {r.returncode}')


def verify_skills():
    HEAD('Step 5/6  Verifying Claude Code skills')
    skills = ['banana-persona.md', 'banana-audience.md', 'banana-mass.md']
    all_ok = True
    for s in skills:
        p = CLAUDE_DIR / s
        if p.exists():
            OK(f'/{s.replace(".md","")} — {p}')
        else:
            FAIL(f'Not found: {p}')
            all_ok = False
    return all_ok


def print_final_guide(install_dir: Path):
    HEAD('Step 6/6  Done! Quick start')
    sd = install_dir.as_posix()
    print(f"""
  SKILLS IN CLAUDE CODE
  ─────────────────────────────────────
  /banana-persona <path/to/user-*.json>
      Full HTML report + AI marketing analysis

  /banana-audience <f1.json> <f2.json> ...
      Audience report for multiple users

  /banana-mass
      GUI launcher for 10+ files

  DIRECT RUN (without Claude Code)
  ─────────────────────────────────────
  {PYTHON} "{sd}/persona_report.py" <file.json> --open
  {PYTHON} "{sd}/audience_report.py" <f1.json> <f2.json> --out report.html
  {PYTHON} "{sd}/banana_launcher.py"

  TOKEN-EFFICIENT PRE-ANALYSIS
  ─────────────────────────────────────
  {PYTHON} "{sd}/persona_interpreter.py" <file.json>

  Install dir: {install_dir}
  Skills dir:  {CLAUDE_DIR}
""")


# ── Main ────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description='Banana Intelligence Suite Installer')
    parser.add_argument('--local', action='store_true',
                        help='Install from current directory (skip git clone)')
    parser.add_argument('--update', action='store_true',
                        help='git pull + reinstall skills')
    parser.add_argument('--dir', default=str(DEFAULT_DIR),
                        help=f'Install directory (default: {DEFAULT_DIR})')
    args = parser.parse_args()

    print('\n  Banana Intelligence Suite — INSTALLER')
    print(f'  OS: {OS}  |  Python: {sys.version.split()[0]}')

    if not check_python():
        sys.exit(1)

    if args.local:
        install_dir = Path(__file__).parent.resolve()
        HEAD('Step 3/6  Using local directory')
        OK(f'Local install: {install_dir}')
    else:
        if not check_git():
            print('\n  TIP: You can also use --local to install from current directory')
            sys.exit(1)
        install_dir = clone_or_update(Path(args.dir), update=args.update)

    run_setup(install_dir)
    skills_ok = verify_skills()
    print_final_guide(install_dir)

    if skills_ok:
        print('  Installation complete!\n')
    else:
        print('  Installation done (with warnings). Check skill paths above.\n')


if __name__ == '__main__':
    main()
