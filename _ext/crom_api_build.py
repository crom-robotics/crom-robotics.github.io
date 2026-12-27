# Copyright 2026 Intelligent Robotics Lab
"""Build the public API references from the CROM checkout used by Sphinx."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from bs4 import BeautifulSoup


INDEXES = {
    'rust': 'rust/crom/index.html',
    'cpp': 'cpp/index.html',
    'python': 'python/index.html',
    'ada': 'ada/index.html',
    'ts': 'ts/index.html',
    'ts-types': 'ts-types/index.html',
    'c': 'c/index.html',
}


def build_rust_and_python(crom, output, work):
    target = work / 'cargo'
    cargo = ['cargo', '--locked', '--manifest-path', crom / 'crom/Cargo.toml',
             '--target-dir', target]
    subprocess.run([cargo[0], 'doc', *cargo[1:], '--no-deps', '-p', 'crom'], check=True)
    shutil.move(target / 'doc', output / 'rust')
    (output / 'rust/index.html').write_text(
        '<!doctype html><meta charset="utf-8"><title>CROM Rust API</title>'
        '<meta http-equiv="refresh" content="0; url=crom/index.html">'
        '<a href="crom/index.html">CROM Rust API</a>\n', encoding='utf-8')

    subprocess.run([cargo[0], 'build', *cargo[1:], '-p', 'crom-sys'], check=True)
    library = target / 'debug'
    (library / 'libcrom_c.so.0').symlink_to('libcrom_c.so')
    env = dict(os.environ, LD_LIBRARY_PATH=str(library), PYTHONPATH=str(crom / 'crom_py'))
    modules = [f'crom.{file.stem}' for file in sorted((crom / 'crom_py/crom').glob('*.py'))
               if not file.name.startswith('_')]
    subprocess.run([sys.executable, '-m', 'pdoc', '--no-show-source',
                    '-o', output / 'python', 'crom', *modules], env=env, check=True)

    # pdoc's inheritance list can link to private bases intentionally omitted from the API.
    for file in (output / 'python').rglob('*.html'):
        page = BeautifulSoup(file.read_text(encoding='utf-8'), 'html.parser')
        private_links = [link for link in page.select('a[href^="#_"]')
                         if not page.find(id=link['href'][1:])]
        if private_links:
            for link in private_links:
                link.unwrap()
            file.write_text(str(page), encoding='utf-8')


def build_doxygen(crom, output, work, language, title, source):
    destination = work / language
    destination.mkdir()
    settings = {
        'PROJECT_NAME': f'"CROM {title}"',
        'OUTPUT_DIRECTORY': f'"{destination}"',
        'INPUT': source,
        'RECURSIVE': 'YES',
        'EXTRACT_ALL': 'YES',
        'EXTRACT_STATIC': 'YES' if language == 'c' else 'NO',
        'EXCLUDE_SYMBOLS': ('crom::detail* crom::internal* crom::ros_detail* crom::remote::detail* '
                            'crom::Trigger::State* crom::Rate::Deleter* crom::Throttle::Deleter* '
                            'crom::Server::*_ crom::ActionServer::*_ crom::GoalsServer::*_'),
        'OPTIMIZE_OUTPUT_FOR_C': 'YES' if language == 'c' else 'NO',
        'HTML_COLORSTYLE': 'TOGGLE',
        'GENERATE_LATEX': 'NO',
        'GENERATE_XML': 'YES' if language == 'cpp' else 'NO',
        'QUIET': 'YES',
        'WARN_IF_UNDOCUMENTED': 'NO',
        'HAVE_DOT': 'NO',
    }
    config = destination / 'Doxyfile'
    config.write_text(''.join(f'{key} = {value}\n' for key, value in settings.items()),
                      encoding='utf-8')
    subprocess.run(['doxygen', config], cwd=crom, check=True)
    if language == 'cpp':
        # Doxygen 1.9 can leave the summary link when every nested type is excluded.
        for file in (destination / 'html').glob('class*.html'):
            text = file.read_text(encoding='utf-8')
            link = '<a href="#nested-classes">Classes</a> &#124;\n'
            if link in text and not re.search(r'(?:name|id)="nested-classes"', text):
                file.write_text(text.replace(link, ''), encoding='utf-8')
    shutil.move(destination / 'html', output / language)


def build_ada(crom, output, work):
    destination = output / 'ada'
    build = work / 'ada'
    for directory in ('obj', 'lib'):
        (build / directory).mkdir(parents=True)
    result = subprocess.run(
        ['gnatdoc', '--backend=html', '--generate=public', '--style=leading',
         f'-XCROM_ADA_OUT={build}', f'--output-dir={destination}',
         f'--project={crom / "crom_ada/crom_ada.gpr"}'],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=False)
    if result.stdout:
        print(result.stdout, end='', flush=True)
    if result.returncode or re.search(
            r'internal error:|no compiler driver|ignore file due to missing', result.stdout):
        raise RuntimeError('GNATdoc could not read the public API. Check the GNAT toolchain.')

    # GNATdoc 26 can link to a tagged type's page when its declaration is on a package page.
    index = destination / 'index.html'
    page = BeautifulSoup(index.read_text(encoding='utf-8'), 'html.parser')
    anchors = {}
    for file in destination.glob('*.html'):
        document = BeautifulSoup(file.read_text(encoding='utf-8'), 'html.parser')
        anchors.update({node['id']: file.name for node in document.select('h4[id]')})
    for link in page.select('a[target="document-content"]'):
        file = Path(link['href'].partition('#')[0])
        if (destination / file).is_file():
            continue
        if file.stem in anchors:
            link['href'] = f'{anchors[file.stem]}#{file.stem}'
        else:
            link.find_parent('li').unwrap()
            link.decompose()
    index.write_text(str(page), encoding='utf-8')


def build_typescript(crom, output, work, node_modules):
    source = work / 'typescript'
    source.mkdir()
    for package in ('node', 'types'):
        checkout = crom / 'crom_ts' / package
        shutil.copytree(checkout / 'src', source / package / 'src')
        for file in ('package.json', 'tsconfig.json'):
            shutil.copyfile(checkout / file, source / package / file)
    (source / 'node_modules').symlink_to(node_modules, target_is_directory=True)
    config = {
        'extends': './node/tsconfig.json',
        'compilerOptions': {
            'rootDir': '.', 'baseUrl': '.', 'skipLibCheck': True,
            'paths': {'@crom/types': ['types/src/index.ts']},
        },
        'include': ['node/src/**/*', 'types/src/**/*'],
    }
    (source / 'tsconfig.json').write_text(json.dumps(config), encoding='utf-8')
    for package, site in [('node', 'ts'), ('types', 'ts-types')]:
        subprocess.run(
            [node_modules / '.bin/typedoc', '--tsconfig', 'tsconfig.json',
             '--entryPoints', f'{package}/src/index.ts', '--name', f'@crom/{package}',
             '--out', output / site, '--excludePrivate', '--excludeProtected',
             '--excludeInternal', '--disableSources', '--logLevel', 'Warn'],
            cwd=source, check=True)


def build(crom, output, work, node_modules):
    """Write all references to a fresh directory, ready to copy to the website."""
    for executable in ('cargo', 'doxygen', 'gnatdoc'):
        if not shutil.which(executable):
            raise RuntimeError(f'{executable} is required to build the CROM API reference')
    if not (node_modules / '.bin/typedoc').is_file():
        raise RuntimeError(f'TypeDoc is missing in {node_modules}. Run npm ci in the website.')
    build_rust_and_python(crom, output, work)
    build_doxygen(crom, output, work, 'cpp', 'C++', 'crom_cpp/include')
    build_doxygen(crom, output, work, 'c', 'C', 'crom/crates/crom-sys/include/crom/crom.h')
    build_ada(crom, output, work)
    build_typescript(crom, output, work, node_modules)
    for index in INDEXES.values():
        if not (output / index).is_file():
            raise RuntimeError(f'API generator did not produce {index}')
