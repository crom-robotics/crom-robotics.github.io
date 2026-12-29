# Copyright 2026 Intelligent Robotics Lab
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Sphinx configuration of the CROM website."""

import os
import pathlib
import subprocess
import sys
import time

project = 'CROM'
author = 'Intelligent Robotics Lab and contributors'
copyright = f'2026-{time.strftime("%Y")}, {author}'
version = release = 'latest'  # scripts/build_site.py sets the real one

# What the site shows of the code comes from the code itself: the reference of each API
# from the documentation of CROM, and every listing of the book from crom_examples. They
# are taken from local checkouts (CROM_DIR, CROM_EXAMPLES_DIR) or cloned into _external/.
HERE = pathlib.Path(__file__).resolve().parent
EXTERNAL = HERE / '_external'
SOURCES = {
    'CROM': ('CROM', 'https://github.com/crom-robotics/CROM.git'),
    'crom_examples': ('CROM_EXAMPLES', 'https://github.com/crom-robotics/crom_examples.git'),
}


def git_output(path, *args):
    return subprocess.check_output(['git', '-C', str(path), *args], text=True,
                                   stderr=subprocess.DEVNULL).strip()


EXTERNAL.mkdir(exist_ok=True)
for name, (prefix, url) in SOURCES.items():
    target = EXTERNAL / name
    local = os.environ.get(f'{prefix}_DIR')
    revision = os.environ.get(f'{prefix}_REF')
    if local:
        checkout = pathlib.Path(local).resolve(strict=True)
        if target.is_symlink() and target.resolve() != checkout:
            target.unlink()
        if not target.exists():
            target.symlink_to(checkout, target_is_directory=True)
        elif target.resolve() != checkout:
            raise RuntimeError(f'{target} already exists. Move it before setting {prefix}_DIR.')
    elif not target.exists() and revision:
        subprocess.run(['git', 'init', '-q', str(target)], check=True)
        subprocess.run(['git', '-C', str(target), 'fetch', '-q', '--depth', '1',
                        '--', url, f'{revision}:refs/crom-docs/source'], check=True)
        subprocess.run(['git', '-C', str(target), 'checkout', '-q', '--detach',
                        'refs/crom-docs/source'], check=True)
        subprocess.run(['git', '-C', str(target), 'config', 'crom-docs.revision', revision],
                       check=True)
    elif not target.exists():
        subprocess.run(['git', 'clone', '--depth', '1', '-q', url, str(target)], check=True)
    if revision:
        try:
            expected = git_output(target, 'rev-parse', '--verify', f'{revision}^{{commit}}')
        except subprocess.CalledProcessError:
            # A shallow fetch may only have the ref stored under refs/crom-docs.
            if git_output(target, 'config', '--get', 'crom-docs.revision') != revision:
                raise RuntimeError(f'{target} must be a checkout of {revision}.') from None
            expected = git_output(target, 'rev-parse', '--verify', 'refs/crom-docs/source^{commit}')
        if expected != git_output(target, 'rev-parse', 'HEAD') or git_output(target,
                'status', '--porcelain', '--untracked-files=no'):
            raise RuntimeError(f'{target} must be a clean checkout of {revision}.')

sys.path.insert(0, str(HERE / '_ext'))

extensions = [
    'crom_api',
    'crom_doc_links',
    'crom_example',
    'myst_parser',
    'sphinx.ext.extlinks',
    'sphinx_copybutton',
    'sphinx_design',
]

templates_path = ['_templates']
exclude_patterns = ['_build', '_site', '_external', '_ext', 'scripts', 'README.md', 'venv',
                    'node_modules', 'developer/formats.md']
source_suffix = {'.rst': 'restructuredtext', '.md': 'markdown'}
master_doc = 'index'
language = 'en'

# The links between the included documents of CROM become links between pages of the site
# (_ext/crom_doc_links.py), so a missing target is an error.
# Pygments does not lex some regular expressions of TypeScript (/^\d+$/): it shows them plainly.
suppress_warnings = ['myst.header', 'misc.highlighting_failure']
myst_heading_anchors = 3
# '- [ ]' lists (the checklists of the safety manual) as check boxes.
myst_enable_extensions = ['tasklist']

html_theme = 'shibuya'
html_title = 'CROM'
html_favicon = 'images/crom_icon.png'
html_static_path = ['_static', 'images/crom_icon.png', 'images/crom_icon_dark.png',
                    'images/crom_dark_book.webp']
html_css_files = ['crom.css']
html_js_files = ['version_switcher.js', 'repo_cards.js', 'otter.js']
html_baseurl = 'https://crom-robotics.github.io/'
html_theme_options = {
    'accent_color': 'orange',
    # The otter likes the light: dark is one click away.
    'color_mode': 'light',
    'light_logo': '_static/crom_icon.png',
    'dark_logo': '_static/crom_icon_dark.png',
    'github_url': 'https://github.com/crom-robotics',
    'nav_links': [
        {'title': 'Get started', 'url': 'getting_started/index'},
        {'title': 'The Book', 'url': 'book/index'},
        {'title': 'API', 'url': 'api/reference'},
        {'title': 'Developers', 'url': 'developer/index'},
        {'title': 'Critical systems', 'url': 'critical/index'},
        {'title': 'About', 'url': 'about/index'},
    ],
    'globaltoc_expand_depth': 1,
    'show_ai_links': False,
}
html_context = {
    'source_type': 'github',
    'source_user': 'crom-robotics',
    'source_repo': 'crom-robotics.github.io',
    'source_version': 'main',
    'source_docs_path': '/',
}
html_show_sourcelink = False
html_last_updated_fmt = None

extlinks = {
    'repo': ('https://github.com/crom-robotics/%s', '%s'),
    'example': ('https://github.com/crom-robotics/crom_examples/blob/main/%s', '%s'),
}
copybutton_prompt_text = r'(\[(pc|robot)[^\]]*\] |\(crom@[^)]*\) )?\$ '  # [pc ~/ws]: where it runs; (crom@robot): crom shell
copybutton_prompt_is_regexp = True
