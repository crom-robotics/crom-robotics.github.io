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

"""The links between the documents of CROM, as links between pages of this site.

The pages of ``api/``, ``critical/``, ``developer/``... include the documents of
``CROM/docs``, written for GitHub: ``[deploy](deploy.md#modes-of-the-system-modes)`` names
a file of the repository. When a document is included, each such link is rewritten to the
page of this site that includes that document, with the same anchor (the anchors are those
of GitHub, as ``myst_heading_anchors`` makes them). A document the site does not publish
(``design.md``) or a folder of the repository is linked on GitHub.
"""

import posixpath
import re

# docs/<file> -> the page of this site that includes it.
PAGES = {
    'api-ada.md': 'api/ada',
    'api-c.md': 'api/c',
    'api-cpp.md': 'api/cpp',
    'api-python.md': 'api/python',
    'api-rust.md': 'api/rust',
    'api-typescript.md': 'api/typescript',
    'cli.md': 'api/cli',
    'features.md': 'api/features',
    'manager.md': 'api/manager',
    'memory.md': 'api/memory',
    'deploy.md': 'book/deploying',
    'extending.md': 'developer/extending',
    'formats.md': 'developer/formats',
    'ros2-to-crom.md': 'ros2/vocabulary',
    'safety-analysis.md': 'critical/safety-analysis',
    'safety-manual.md': 'critical/safety-manual',
    'threat-model.md': 'critical/threat-model',
}
GITHUB = 'https://github.com/crom-robotics/CROM/blob/main/'
GITHUB_TREE = 'https://github.com/crom-robotics/CROM/tree/main/'
# An inline link whose target is relative: ](target) or ](target "title").
LINK = re.compile(r'\]\((?![a-z][a-z0-9+.-]*:|#|/)([^)\s]+)(\s+"[^"]*")?\)')
CODE_FENCE = re.compile(r'^(\s*)(```|~~~)')


def _target(path, anchor, included, parent):
    """The new target of a link to ``path`` (relative to docs/), or None to keep it."""
    name = posixpath.normpath(posixpath.join('docs', path))
    fragment = f'#{anchor}' if anchor else ''
    if name.startswith('docs/') and name.endswith('.md'):
        file = name[len('docs/'):]
        page = PAGES.get(file)
        if page is None:
            return GITHUB + name + fragment
        # The document this page includes: a link inside the same page.
        if file == included and anchor:
            return '#' + anchor
        rel = posixpath.relpath(page, posixpath.dirname(parent))
        return rel + '.md' + fragment
    if not path.endswith('.md') and '(' not in path:
        # A folder or file of the repository, outside docs/.
        return GITHUB_TREE + name + fragment
    return None


def rewrite(text, included, parent):
    """Rewrite the relative links of an included document, outside code blocks."""
    out = []
    fence = None
    for line in text.splitlines(keepends=True):
        m = CODE_FENCE.match(line)
        if m:
            mark = m.group(2)
            if fence is None:
                fence = mark
            elif fence == mark:
                fence = None
            out.append(line)
            continue
        if fence is not None:
            out.append(line)
            continue

        def sub(match):
            target, title = match.group(1), match.group(2) or ''
            path, _, anchor = target.partition('#')
            # C++ lambdas and signatures in prose look like links: only paths are links.
            if not re.fullmatch(r'[A-Za-z0-9_./-]+', path):
                return match.group(0)
            new = _target(path, anchor, included, parent)
            return match.group(0) if new is None else f']({new}{title})'

        out.append(LINK.sub(sub, line))
    return ''.join(out)


def on_include_read(app, relative_path, parent_docname, content):
    # _external/CROM may be a link to a local checkout: compare the real paths.
    docs = (app.srcdir / '_external' / 'CROM' / 'docs').resolve()
    path = (app.srcdir / relative_path).resolve()
    if path.parent != docs:
        return
    # MyST gives only the stem of the including page: its full name is that of the
    # document being read.
    content[0] = rewrite(content[0], path.name, app.env.docname)


def setup(app):
    app.connect('include-read', on_include_read)
    return {'parallel_read_safe': True, 'parallel_write_safe': True}
