# Copyright 2026 Intelligent Robotics Lab
"""Use the generators' public signatures in Sphinx's synchronized language tabs."""

from functools import cache
import os
from pathlib import Path
import re
import shutil
import tempfile
import tomllib
import xml.etree.ElementTree as ET

from bs4 import BeautifulSoup
from docutils import nodes
from docutils.statemachine import StringList
from sphinx.errors import ExtensionError
from sphinx.util.docutils import SphinxDirective

from crom_api_build import INDEXES, build


LANGUAGES = {
    'rust': ('Rust', 'rust'),
    'cpp': ('C++', 'cpp'),
    'python': ('Python', 'python'),
    'ada': ('Ada', 'ada'),
    'ts': ('TypeScript', 'typescript'),
    'ts-types': ('TypeScript types', 'typescript'),
    'c': ('C', 'c'),
}


@cache
def html(path):
    return BeautifulSoup(path.read_text(encoding='utf-8'), 'html.parser')


def compact(text):
    return ' '.join(text.split())


def cpp_signature(work, compound, name):
    source = ET.parse(work / 'cpp/xml' / f'{compound}.xml')
    matches = []
    for member in source.iter('memberdef'):
        if (member.get('kind'), member.get('prot'), member.findtext('name')) != (
                'function', 'public', name):
            continue
        params = [' '.join(p.findtext(key, '') for key in ('type', 'declname')
                           if p.find(key) is not None)
                  for p in member.findall('templateparamlist/param')]
        template = f'template <{", ".join(params)}>\n' if params else ''
        definition = compact(member.findtext('definition'))
        args = compact(member.findtext('argsstring'))
        fragment = member.get('id').removeprefix(compound + '_1')
        matches.append((template + definition + args, f'cpp/{compound}.html#{fragment}'))
    return matches


def ada_signature(output, package, name, first_param):
    index = html(output / INDEXES['ada'])
    package_link = next(a for a in index.select('a[href]') if a.get_text() == package)
    page = html(output / 'ada' / package_link['href'])
    matches = []
    for header in page.find_all('h4', string=name):
        code = header.find_next_sibling('pre')
        if code is None:
            continue
        text = code.get_text().strip()
        if first_param and not re.search(rf'\(\s*{re.escape(first_param)}\s*:', text):
            continue
        matches.append((text, f"ada/{package_link['href']}#{header['id']}"))
    return matches


def html_signature(output, language, file, member):
    relative = f'{language}/{file}'
    link = relative + (f'#{member}' if member else '')
    page = html(output / relative)
    anchor = page.find(id=member) if member else page
    if anchor is None:
        return []
    if language == 'rust':
        signatures = anchor.select('.code-header' if member else '.item-decl')
    elif language == 'python':
        signature = anchor.select_one('.attr.function, .attr.variable')
        signatures = [signature] if signature is not None else []
    else:
        parent = anchor.parent if member else anchor
        signatures = parent.select('.tsd-signature')
        for signature in signatures:
            for icon in signature.select('.tsd-anchor-icon'):
                icon.decompose()
    return [(compact(signature.get_text()), link) for signature in signatures]


def signatures(output, work, language, entry):
    owner, _, member = entry.partition('#')
    if language == 'cpp':
        matches = cpp_signature(work, owner, member)
    elif language == 'ada':
        symbol, _, first_param = member.partition('/')
        matches = ada_signature(output, owner, symbol, first_param)
    else:
        matches = html_signature(output, language, owner, member)
    if not matches or any(not signature for signature, _ in matches):
        raise ValueError(f'No public signature for {language} {entry}')
    return matches


def skipped():
    """A local preview (scripts/preview.py) may skip the generated reference."""
    return os.environ.get('CROM_DOCS_API') == 'off'


SKIPPED_NOTE = 'Signatures are generated in the full build (scripts/build_site.py).'


def prepare(app):
    if skipped():
        return
    build_dir = tempfile.TemporaryDirectory(prefix='crom-api-')
    app.crom_api_work = build_dir
    work = Path(build_dir.name)
    output = work / 'html'
    output.mkdir()
    root = Path(app.srcdir)
    node_modules = Path(os.environ.get('CROM_API_NODE_MODULES', root / 'node_modules')).resolve()
    try:
        build((root / '_external/CROM').resolve(), output, work, node_modules)
        config = tomllib.loads((root / 'api/operations.toml').read_text(encoding='utf-8'))
        app.crom_api_operations = {
            operation: {
                language: signatures(output, work, language, entry)
                for language, entry in bindings.items()
            }
            for operation, bindings in config.items()
        }
    except Exception as error:
        build_dir.cleanup()
        raise ExtensionError(f'CROM API reference generation failed: {error}') from error


def publish(app, error):
    build_dir = getattr(app, 'crom_api_work', None)
    if build_dir is None:
        return
    try:
        if error is None:
            destination = Path(app.outdir) / 'api/symbols'
            if destination.exists():
                shutil.rmtree(destination)
            shutil.copytree(Path(build_dir.name) / 'html', destination)
    finally:
        build_dir.cleanup()
        html.cache_clear()


def rebuild_reference(app, env, added, changed, removed):
    # Native signatures can change without a change to the Sphinx source.
    return ['api/reference']


class Operation(SphinxDirective):
    required_arguments = 1

    def run(self):
        operation = self.arguments[0]
        if skipped():
            return [nodes.note('', nodes.paragraph(text=f'{operation}: {SKIPPED_NOTE}'))]
        bindings = self.env.app.crom_api_operations.get(operation)
        if bindings is None:
            raise self.error(f'Unknown API operation {operation!r}')
        lines = ['.. tab-set::', '   :sync-group: language', '']
        for language, (title, lexer) in LANGUAGES.items():
            if language not in bindings:
                continue
            lines += [f'   .. tab-item:: {title}', f'      :sync: {language}', '']
            for signature, link in bindings[language]:
                lines += [f'      .. code-block:: {lexer}', '']
                lines += [f'         {line}' for line in signature.splitlines()]
                # In reST a trailing underscore changes a URI into a named reference.
                target = link[:-1] + r'\_' if link.endswith('_') else link
                lines += ['', f'      `Symbol reference <symbols/{target}>`__', '']
        container = nodes.container()
        self.state.nested_parse(StringList(lines, source=self.get_source_info()[0]),
                                self.content_offset, container)
        return container.children


def api_reference(name, rawtext, text, lineno, inliner, options=None, content=None):
    """Link to the generated index for a language from inside the API section."""
    title = LANGUAGES[text][0]
    if skipped():
        return [nodes.Text(f'{title} symbol reference (full build only)')], []
    link = nodes.reference(rawtext, f'{title} symbol reference', refuri=f'symbols/{INDEXES[text]}')
    return [link], []


def setup(app):
    app.add_directive('api-operation', Operation)
    app.add_role('api-reference', api_reference)
    app.connect('builder-inited', prepare)
    app.connect('env-get-outdated', rebuild_reference)
    app.connect('build-finished', publish)
    return {'parallel_read_safe': True, 'parallel_write_safe': True}
