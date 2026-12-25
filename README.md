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
| `developer/` | How CROM is built, and how to contribute |
| `_ext/` | The Sphinx extensions: the examples, and the links between the included documents of CROM |
| `scripts/check_links.py` | Checks every internal link and anchor of the built site (no network) |
| `scripts/build_site.py` | Builds every version of `versions.json` |

The build treats warnings as errors (`-W`), and CI checks every internal link and anchor
of the built site.

```bash
pip install -r requirements.txt
python3 scripts/build_site.py        # every version of versions.json, in _site/
python3 scripts/check_links.py _site # internal links and anchors
python3 -m http.server -d _site      # http://localhost:8000
```

Pushing to `main` publishes the site (`.github/workflows/publish.yml`).
