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

"""``.. example:: <name>``: the code of an example of crom_examples, one tab per language.

Only the languages the example exists in, in the order Rust, C++, Python, Ada, TypeScript,
from their
first line of code: the license and the comment that describes the example (which the
page around it explains) are left out. ``:languages: rust cpp`` keeps some of them.
"""

import pathlib

from docutils import nodes
from docutils.parsers.rst import directives
from docutils.statemachine import StringList
from sphinx.util.docutils import SphinxDirective

LANGUAGES = [
    ('rust', 'Rust', 'src/bin/{}.rs', 'rust'),
    ('cpp', 'C++', 'cpp/{}.cpp', 'cpp'),
    ('python', 'Python', 'py/{}.py', 'python'),
    ('ada', 'Ada', 'ada/{}.adb', 'ada'),
    ('ts', 'TypeScript', 'ts/{}.ts', 'typescript'),
]
ROOT = pathlib.Path(__file__).resolve().parent.parent / '_external' / 'crom_examples'
# In TypeScript, the line that says how to run the file (#!) is left out too.
COMMENTS = {'rust': ('//',), 'cpp': ('//',), 'python': ('#',), 'ada': ('--',), 'ts': ('//', '#!')}


def first_line_of_code(file, key):
    """Return the number (from 1) of the first line that is not license, comment or blank."""
    lines = file.read_text().splitlines()
    i = 0
    while i < len(lines):
        text = lines[i].strip()
        if not text or text.startswith(COMMENTS[key]):
            i += 1
        elif key == 'python' and text[:3] in ('"""', "\'\'\'"):
            # A docstring: up to where it closes.
            quote = text[:3]
            if text.count(quote) >= 2 and len(text) > 3:
                i += 1
                continue
            i += 1
            while i < len(lines) and quote not in lines[i]:
                i += 1
            i += 1
        else:
            return i + 1
    return 1


class Example(SphinxDirective):
    required_arguments = 1
    option_spec = {'languages': directives.unchanged}

    def run(self):
        name = self.arguments[0]
        wanted = self.options.get('languages', '').split() or [key for key, *_ in LANGUAGES]
        lines = ['.. tab-set::', '   :sync-group: language', '']
        found = 0
        for key, title, path, lexer in LANGUAGES:
            file = ROOT / path.format(name)
            if key not in wanted or not file.exists():
                continue
            found += 1
            source = '/_external/crom_examples/' + path.format(name)
            lines += [
                f'   .. tab-item:: {title}',
                f'      :sync: {key}',
                '',
                f'      .. literalinclude:: {source}',
                f'         :language: {lexer}',
                f'         :lines: {first_line_of_code(file, key)}-',
                f'         :caption: :example:`{path.format(name)}`',
                '',
            ]
            self.env.note_dependency(str(file))
        if not found:
            return [self.state.document.reporter.warning(
                f'example {name!r} not found in {ROOT}', line=self.lineno)]
        container = nodes.container()
        self.state.nested_parse(StringList(lines, source=''), self.content_offset, container)
        return container.children


def setup(app):
    app.add_directive('example', Example)
    return {'parallel_read_safe': True, 'parallel_write_safe': True}
