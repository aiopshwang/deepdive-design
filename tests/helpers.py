# -*- coding: utf-8 -*-
"""Shared bits for the tests: import paths, running the command line, the bench server."""
import contextlib
import io
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "skills", "design")
SCRIPTS = os.path.join(SKILL, "scripts")
BENCH = os.path.join(ROOT, "bench")
for path in (SCRIPTS, BENCH):
    if path not in sys.path:
        sys.path.insert(0, path)


def run_cli(args, cwd):
    """Run design.py in-process. Returns (exit code, everything it printed)."""
    from designkit import cli
    buffer = io.StringIO()
    here = os.getcwd()
    os.chdir(cwd)
    try:
        with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(buffer):
            try:
                code = cli.main(args)
            except SystemExit as e:
                code = e.code
    finally:
        os.chdir(here)
    return code, buffer.getvalue()


class Bench(object):
    """The local gallery and live sites, built and served for one test class."""

    def __init__(self):
        import serve
        self.dir = tempfile.mkdtemp(prefix="design-bench-")
        self.gallery, self.live, self._stop = serve.start(os.path.join(self.dir, "site"), port=0, log=os.path.join(self.dir, "access.log"))

    def requests(self):
        try:
            with open(os.path.join(self.dir, "access.log"), encoding="utf-8") as f:
                return f.read().splitlines()
        except OSError:
            return []

    def stop(self):
        self._stop()
        shutil.rmtree(self.dir, ignore_errors=True)
