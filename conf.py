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
    'CROM': ('CROM_DIR', 'https://github.com/crom-robotics/CROM.git'),
    'crom_examples': ('CROM_EXAMPLES_DIR', 'https://github.com/crom-robotics/crom_examples.git'),
}
EXTERNAL.mkdir(exist_ok=True)
for name, (variable, url) in SOURCES.items():
    target = EXTERNAL / name
    if target.exists():
        continue
    local = os.environ.get(variable)
    if local:
        target.symlink_to(pathlib.Path(local).resolve())
    else:
        subprocess.run(['git', 'clone', '--depth', '1', '-q', url, str(target)], check=True)

sys.path.insert(0, str(HERE / '_ext'))

extensions = [
    'crom_doc_links',
    'crom_example',
    'myst_parser',
    'sphinx.ext.extlinks',
    'sphinx_copybutton',
    'sphinx_design',
]

templates_path = ['_templates']
exclude_patterns = ['_build', '_site', '_external', '_ext', 'scripts', 'README.md', 'venv']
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
        {'title': 'Critical systems', 'url': 'critical/index'},
        {'title': 'CROM and ROS 2', 'url': 'ros2/index'},
        {'title': 'The Book', 'url': 'book/index'},
        {'title': 'API', 'url': 'api/index'},
        {'title': 'Developers', 'url': 'developer/index'},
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
copybutton_prompt_text = r'\$ '
copybutton_prompt_is_regexp = True
