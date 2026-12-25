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

"""The examples of crom_examples in the pages.

``.. example:: <name>``: the code of an example of crom_examples, one tab per language.

Only the languages the example exists in, in the order Rust, C++, Python, Ada, TypeScript,
from their
first line of code: the license and the comment that describes the example (which the
page around it explains) are left out. ``:languages: rust cpp`` keeps some of them.

``:ex:`<executable>```: the name of an example in the text, as a link to its file on GitHub.
``relay`` is the Rust file if there is one (as ``ros2 run crom_examples relay``), else the
C++ one; ``relay_cpp``, ``relay_py``, ``relay_ada`` and ``relay_ts`` (or ``relay.py``...),
that language.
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


URL = 'https://github.com/crom-robotics/crom_examples/blob/main/'
SUFFIXES = {
    '_cpp': ['cpp'], '_py': ['python'], '_ada': ['ada'], '_ts': ['ts'],
    '.rs': ['rust'], '.cpp': ['cpp'], '.py': ['python'], '.adb': ['ada'], '.ts': ['ts'],
}


def example_file(executable):
    """Return the path in crom_examples of the file of an executable, or None."""
    name, keys = executable, ['rust', 'cpp']
    for suffix, languages in SUFFIXES.items():
        if executable.endswith(suffix):
            name, keys = executable[:-len(suffix)], languages
    paths = {key: path for key, _, path, _ in LANGUAGES}
    for key in keys:
        path = paths[key].format(name)
        if (ROOT / path).exists():
            return path
    return None


def ex_role(name, rawtext, text, lineno, inliner, options=None, content=None):
    """``:ex:`relay```: the name of an example, as a link to its file."""
    path = example_file(text)
    if path is None:
        message = inliner.reporter.warning(
            f'example {text!r} not found in {ROOT}', line=lineno)
        return [inliner.problematic(rawtext, rawtext, message)], [message]
    reference = nodes.reference(rawtext, '', refuri=URL + path)
    reference += nodes.literal(text, text)
    return [reference], []


def setup(app):
    app.add_directive('example', Example)
    app.add_role('ex', ex_role)
    return {'parallel_read_safe': True, 'parallel_write_safe': True}
