# crom-robotics.github.io

The website of [CROM](https://github.com/crom-robotics/CROM): https://crom-robotics.github.io

Sphinx with the Shibuya theme. The Book is the teaching path. Its complete
example listings come from [crom_examples](https://github.com/crom-robotics/crom_examples).
The API uses the public declarations of the CROM checkout. Both source repositories are
cloned into `_external/` by the build, or selected with `CROM_DIR` and `CROM_EXAMPLES_DIR`.

| Directory | Contents |
|---|---|
| `getting_started/` | Workspace setup and first run |
| `book/` | Progressive lessons with examples, advanced options and a command index |
| `api/` | Reference by concept, generated language indexes and the Manager HTTP API |
| `developer/` | Design and contribution guides |
| `critical/` | Conditions of use, safety evidence and limits |
| `_ext/` | Sphinx extensions for generated signatures, examples and document links |
| `scripts/` | Versioned site build and internal link checks |

Give each concept one home in the Book. Put its introductory example, advanced
cases and command options together. Link to that chapter from other lessons and
from the command index. Use `crom-section` to include relevant sections from
CROM's source documentation without duplicating them elsewhere on the site.
The API reference provides signatures and generated symbol documentation.

The build treats Sphinx warnings as errors (`-W`), and CI checks every internal link
and anchor of the built site, including the generated symbol references. Install
Doxygen, Rust 1.100, Node 22, and a matching GNAT and GNATdoc toolchain before building.
The Linux x86-64 toolchain used by CI can be installed with
`bash scripts/install_ada_docs.sh <directory>`. Add the two paths it prints to `PATH`.

```bash
pip install -r requirements.txt
npm ci --ignore-scripts
python3 scripts/build_site.py        # every version of versions.json, in _site/
python3 scripts/check_links.py _site # internal links and anchors
python3 -m http.server -d _site      # http://localhost:8000
```

### Local preview

To look at your changes, build the working tree as the latest version and serve it:

```bash
python3 scripts/preview.py           # http://localhost:8000, Ctrl+C stops
```

The first run makes `venv/` and installs `requirements.txt` into it. Later runs update it
when that file changes. Debian and Ubuntu may need `sudo apt install python3-venv`.
The preview only needs Sphinx. When Doxygen or GNATdoc is missing, it skips the generated
API reference, and its pages show a note in place of the signatures. With all the tools
installed it builds the API too, unless you pass `--no-api`. Other options are `--port N`
and `--no-build`, which serves the last preview again. It builds into `_build/preview`.
Set `CROM_DIR` and `CROM_EXAMPLES_DIR` to preview with your local checkouts.

The API begins at `/<version>/api/reference.html`. The build reads the selected CROM
checkout, runs rustdoc, Doxygen, pdoc, GNATdoc and TypeDoc, and publishes their HTML under
`/<version>/api/symbols/`. The operation map holds the symbols to look up in each
language. Add the common description in the concept page and change the map when a
public symbol moves or is renamed.

Pushing to `main` publishes the site (`.github/workflows/publish.yml`).
In the repository's Pages settings, use **GitHub Actions** as the publishing source.
For a CROM release, register the release tag as the version `name` in `versions.json`,
the website's git tag as `ref`, the CROM commit as `crom_ref`, and the matching
examples commit as `examples_ref`. The release workflow in CROM sends a build request
after publication using the `CROM_DOCS_DISPATCH_TOKEN` Actions secret. The token must
be authorized to dispatch events to this repository.
