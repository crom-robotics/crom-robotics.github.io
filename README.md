# crom-robotics.github.io

The website of [CROM](https://github.com/crom-robotics/CROM): https://crom-robotics.github.io

Sphinx with the Shibuya theme. The API pages (`api/*.md`) include the documentation of CROM
(`CROM/docs`), and the complete programs of the Book (the `.. example:: <name>` directive,
one tab per language) come from [crom_examples](https://github.com/crom-robotics/crom_examples):
both are cloned into `_external/` when the site is built (or taken from local checkouts with
`CROM_DIR` and `CROM_EXAMPLES_DIR`).

| Directory | What it has |
|---|---|
| `getting_started/`, `critical/`, `ros2/` | The first pages: trying CROM, what it guarantees, how it lives with ROS 2 |
| `book/` | The Book of CROM: a tutorial, from a ROS 2 node to a checked system |
| `api/` | The reference of each language and of the `crom` command |
| `api/reference.rst`, `api/operations.toml` | Common API concepts and their public symbols in each language |
| `developer/` | How CROM is built, and how to contribute |
| `_ext/` | The Sphinx extensions: the examples, and the links between the included documents of CROM |
| `scripts/check_links.py` | Checks every internal link and anchor of the built site (no network) |
| `scripts/build_site.py` | Builds every version of `versions.json` |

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
