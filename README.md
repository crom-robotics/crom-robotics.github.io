# crom-robotics.github.io

The website of [CROM](https://github.com/crom-robotics/CROM): https://crom-robotics.github.io

Sphinx with the Shibuya theme. The API pages include the documentation of CROM, and the
listings of the Book come from [crom_examples](https://github.com/crom-robotics/crom_examples):
both are cloned into `_external/` when the site is built (or taken from local checkouts with
`CROM_DIR` and `CROM_EXAMPLES_DIR`).

```bash
pip install -r requirements.txt
python3 scripts/build_site.py        # every version of versions.json, in _site/
python3 -m http.server -d _site      # http://localhost:8000
```

Pushing to `main` publishes the site (`.github/workflows/publish.yml`).
