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
of GitHub, as ``myst_heading_anchors`` makes them), or with the matching section of the
Book. A document the site does not publish
(``design.md``) or a folder of the repository is linked on GitHub.
"""

import posixpath
import re
from pathlib import Path

from docutils.parsers.rst import directives
from myst_parser.parsers.sphinx_ import MystParser
from sphinx.directives.other import Include

# CROM's Markdown documents may have a different canonical home on the website.
PAGES = {
    'api-ada.md': 'api/reference.rst#api-native-references',
    'api-c.md': 'api/reference.rst#api-native-references',
    'api-cpp.md': 'api/reference.rst#api-native-references',
    'api-python.md': 'api/reference.rst#api-native-references',
    'api-rust.md': 'api/reference.rst#api-native-references',
    'api-typescript.md': 'api/reference.rst#api-native-references',
    'cli.md': 'book/cli.md',
    'getting-started.md': 'getting_started/index.rst',
    'manager.md': 'book/manager.rst',
    'memory.md': 'book/topics.rst',
    'deploy.md': 'book/deploying.rst',
    'extending.md': 'developer/extending.md',
    'ros2-to-crom.md': 'book/topics.rst#ros2-interoperability',
    'safety-analysis.md': 'critical/safety-analysis.md',
    'safety-manual.md': 'critical/safety-manual.md',
    'threat-model.md': 'critical/threat-model.md',
}

# These headings used to reach a second copy of the material in api/features.
FEATURES = {
    'a-sealed-system': 'book/ch14_system.rst#system-seal',
    'built-the-same-everywhere-and-signed': 'book/deploying.rst#what-runs-is-what-was-built-signed-releases',
    'changing-connections-at-run-time': 'book/topics.rst#topic-remapping',
    'checked-before-it-runs': 'book/ch14_system.rst',
    'cycles-with-a-contract': 'book/ch04_deadlines.rst',
    'messages-that-expire': 'book/topics.rst#topic-freshness',
    'when-the-daemon-is-gone': 'book/ch04_deadlines.rst#deadline-reactions',
}
DEPLOY_TOPICS = {
    'the-description-crom-system-yaml': 'ch14_system',
    'the-order-of-a-machine-schedule': 'ch12_sequences',
    'modes-of-the-system-modes': 'modes',
    'a-black-box-blackbox': 'ch08_watching',
    'what-falls-is-put-back-restart': 'modes',
    'checked-messages-integrity': 'topics',
    'messages-that-expire-valid-for': 'topics',
    'hardware-that-speaks-only-dds-crom-dds-bridge': 'topics',
}
CLI_TOPICS = {
    'ch08_watching': ('ps', 'top', 'usage', 'graph', 'why-topic', 'fault', 'audit', 'blackbox', 'trace'),
    'ch09_life_cycle': ('lifecycle',),
    'ch10_time': ('bag', 'clock'),
    'ch12_sequences': ('schedule',),
    'ch13_without_callbacks': ('service-list-crom-action-list',),
    'ch14_system': ('seal', 'check'),
    'deploying': ('sbom', 'doctor-and-crom-deploy', 'shell-crom-run-crom-env'),
    'manager': ('manager',),
    'modes': ('mode', 'restart'),
    'parameters': ('param',),
    'topics': ('generate-cpp-crom-generate-rust-crom-generate-ada-crom-generate-ts',
               'remap', 'node-list-crom-topic-list-crom-topic-info', 'topic-echo-and-crom-topic-hz', 'daemon'),
    'transforms': ('tf',),
}
CLI_PAGES = {f'crom-{command}': chapter for chapter, commands in CLI_TOPICS.items()
             for command in commands}

# Included upstream sections should lead to the chapter in the same book.
SECURITY_SECTIONS = {
    ('cli.md', 'crom-security'): 'commands',
    ('deploy.md', 'a-secured-network-security-on'): 'deploy',
    ('deploy.md', 'who-may-do-what-access'): 'access',
}
DARK_TARGETS = {
    ('cli.md', ''): 'darkbook/cli.rst',
    ('cli.md', 'crom-audit'): 'darkbook/ch12_watching.rst#crom-audit',
    ('cli.md', 'crom-mode'): 'darkbook/modes.rst#crom-mode',
    ('cli.md', 'crom-restart'): 'darkbook/modes.rst#crom-restart',
    ('cli.md', 'crom-shell-crom-run-crom-env'): 'darkbook/ch16_deploying.rst#crom-shell-crom-run-crom-env',
    ('deploy.md', 'modes-of-the-system-modes'): 'darkbook/modes.rst#modes-of-the-system-modes',
    ('deploy.md', 'what-falls-is-put-back-restart'): 'darkbook/modes.rst#what-falls-is-put-back-restart',
    ('features.md', 'a-sealed-system'): 'darkbook/systems.rst#dark-system-seal',
    ('features.md', 'changing-connections-at-run-time'): 'darkbook/subscribing.rst#crom-remap',
    ('features.md', 'checked-before-it-runs'): 'darkbook/systems.rst',
    ('features.md', 'when-the-daemon-is-gone'): 'darkbook/ch13_real_time.rst#dark-deadline-reactions',
    ('manager.md', ''): 'darkbook/manager.rst',
    ('memory.md', ''): 'darkbook/ch02_topics.rst#dark-topic-storage',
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
        security = SECURITY_SECTIONS.get((file, anchor))
        if security:
            book, label = ('darkbook', 'dark') if parent.startswith('darkbook/') else ('book', 'book')
            target = posixpath.relpath(f'{book}/security.rst', posixpath.dirname(parent))
            return f'{target}#{label}-security-{security}'
        if parent.startswith('darkbook/') and (file, anchor) in DARK_TARGETS:
            target, separator, mapped = DARK_TARGETS[file, anchor].partition('#')
            return posixpath.relpath(target, posixpath.dirname(parent)) + separator + mapped
        page = PAGES.get(file)
        destination = None
        if file == 'cli.md':
            destination = CLI_PAGES.get(anchor)
        elif file == 'deploy.md':
            destination = DEPLOY_TOPICS.get(anchor)
        if destination:
            page = f'book/{destination}.rst'
        if file == 'features.md':
            page = FEATURES.get(anchor, 'book/index.rst')
        elif file == 'memory.md' and not anchor:
            page += '#topic-storage'
        elif file == 'manager.md' and anchor in ('api', 'packaging'):
            page = 'api/manager.md'
            anchor = 'packaging' if anchor == 'packaging' else ''
        if page is None:
            return GITHUB + name + fragment
        target, separator, mapped_anchor = page.partition('#')
        if separator or file == 'features.md':
            fragment = f'#{mapped_anchor}' if mapped_anchor else ''
        if file == included and target.rsplit('.', 1)[0] == parent and fragment:
            return fragment
        return posixpath.relpath(target, posixpath.dirname(parent)) + fragment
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


class Parser(MystParser):
    """Parse a range of upstream Markdown as part of a Book chapter."""

    def parse(self, inputstring, document):
        env = document.settings.env
        metadata = env.metadata[env.docname]
        previous = metadata.get('myst_slugs', {})
        source = Path(document['source'])
        super().parse(rewrite(inputstring, source.name, env.docname), document)
        metadata['myst_slugs'] = previous | metadata.get('myst_slugs', {})


class CROMSection(Include):
    """Select an upstream section by heading, independent of its line number."""

    option_spec = Include.option_spec | {
        'from-section': directives.unchanged_required,
        'until-section': directives.unchanged_required,
    }

    def run(self):
        self.options['parser'] = 'crom_doc_links'
        return super().run()

    def read_file(self, path):
        text = super().read_file(path)
        lines = text.splitlines(keepends=True)

        def find(heading):
            for index, line in enumerate(lines):
                if line.rstrip() == heading:
                    return index
            raise self.error(f'{path}: cannot find heading {heading!r}')

        first = self.options.get('from-section')
        last = self.options.get('until-section')
        start = find(first) if first else 0
        if last:
            end = find(last)
        elif first:
            level = first.index(' ')
            heading = re.compile(rf'^#{{1,{level}}} ')
            end = next((i for i in range(start + 1, len(lines)) if heading.match(lines[i])),
                       len(lines))
        else:
            end = len(lines)
        return ''.join(lines[start:end])


def setup(app):
    app.add_directive('crom-section', CROMSection)
    app.connect('include-read', on_include_read)
    return {'parallel_read_safe': True, 'parallel_write_safe': True}
