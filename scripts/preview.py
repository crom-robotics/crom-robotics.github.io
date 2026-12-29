#!/usr/bin/env python3
# Copyright 2026 Intelligent Robotics Lab
"""Build the working tree as the latest version and serve it at http://localhost:PORT.

The first run makes venv/ with requirements.txt; later runs update it when that file changes.
Without doxygen or gnatdoc the generated API reference is skipped (CROM_DOCS_API=off):
its pages show a note in place of the signatures. Ctrl+C stops the server.
"""
import argparse
import functools
import http.server
import os
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / '_build/preview'
API_TOOLS = ('cargo', 'doxygen', 'gnatdoc')
VENV = ROOT / 'venv'
REQUIREMENTS = ROOT / 'requirements.txt'


def enter_venv():
    """Re-run this script with venv/'s Python, made or updated from requirements.txt."""
    python = VENV / 'bin/python'
    if pathlib.Path(sys.prefix).resolve() == VENV.resolve():
        return
    stamp = VENV / 'requirements.txt'
    if not python.is_file():
        print(f'Making {VENV}', flush=True)
        subprocess.run([sys.executable, '-m', 'venv', str(VENV)], check=True)
    if not stamp.is_file() or stamp.read_bytes() != REQUIREMENTS.read_bytes():
        subprocess.run([str(python), '-m', 'pip', 'install', '-q', '-r', str(REQUIREMENTS)],
                       check=True)
        shutil.copyfile(REQUIREMENTS, stamp)
    os.execv(python, [str(python), __file__, *sys.argv[1:]])


def main():
    enter_venv()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--no-api', action='store_true',
                        help='skip the generated API reference even if its tools exist')
    parser.add_argument('--no-build', action='store_true', help='serve the last preview')
    args = parser.parse_args()

    env = os.environ.copy()
    env.setdefault('CROM_API_NODE_MODULES', str(ROOT / 'node_modules'))
    missing = [tool for tool in API_TOOLS if not shutil.which(tool)]
    if args.no_api or missing:
        env['CROM_DOCS_API'] = 'off'
        print('API reference skipped' + (f" ({', '.join(missing)} missing)" if missing else ''))

    if not args.no_build:
        shutil.rmtree(OUT, ignore_errors=True)
        subprocess.run([sys.executable, '-m', 'sphinx', '-q', '-W', '--keep-going',
                        '-t', 'latest', '-b', 'html', str(ROOT), str(OUT)],
                       cwd=ROOT, env=env, check=True)
    if not (OUT / 'index.html').is_file():
        sys.exit(f'No preview in {OUT}: run without --no-build')

    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(OUT))
    with http.server.ThreadingHTTPServer(('127.0.0.1', args.port), handler) as server:
        print(f'Serving {OUT} at http://localhost:{args.port} (Ctrl+C stops)', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
