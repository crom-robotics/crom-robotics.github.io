#!/usr/bin/env python3
# Copyright 2026 Intelligent Robotics Lab
"""Check the internal links of the built site: every page and anchor they name exists.

    python3 scripts/check_links.py _site

Links to other sites are not followed (no network): only links inside the site, to a page
(``../api/cli.html``) or to an anchor (``cli.html#crom-check``, ``#top``). Exits with 1 and
lists them if any is broken.
"""
import html.parser
import pathlib
import re
import sys
import urllib.parse


class Page(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.links = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        for key in ('id', 'name'):
            if attrs.get(key):
                self.ids.add(attrs[key])
        if tag == 'a' and attrs.get('href'):
            self.links.append((attrs['href'], self.getpos()[0]))


def parse(file):
    page = Page()
    page.feed(file.read_text(encoding='utf-8', errors='replace'))
    return page


def has_anchor(page, target, fragment):
    decoded = urllib.parse.unquote(fragment)
    if fragment in page.ids or decoded in page.ids:
        return True
    # rustdoc source links can select a range of line anchors with a single fragment.
    if target.name.endswith('.rs.html') and re.fullmatch(r'\d+-\d+', decoded):
        return all(line in page.ids for line in decoded.split('-'))
    return False


def main(root):
    root = pathlib.Path(root).resolve()
    pages = {f: parse(f) for f in root.rglob('*.html')}
    broken = []
    for file, page in pages.items():
        for href, line in page.links:
            url = urllib.parse.urlsplit(href)
            if url.scheme or url.netloc or href.startswith(('mailto:', 'javascript:')):
                continue
            if url.path.startswith('/'):
                # Absolute paths are the redirects between versions: outside one build.
                continue
            target = (file.parent / urllib.parse.unquote(url.path)).resolve() if url.path \
                else file
            if target.is_dir():
                target = target / 'index.html'
            if not target.exists():
                if target.suffix in ('.html', ''):
                    broken.append((file, line, href, 'no such page'))
                elif not target.exists():
                    broken.append((file, line, href, 'no such file'))
                continue
            if url.fragment and target.suffix == '.html' and not has_anchor(
                    pages[target], target, url.fragment):
                broken.append((file, line, href, 'no such anchor'))
    for file, line, href, why in sorted(broken):
        print(f'{file.relative_to(root)}:{line}: {href} ({why})')
    print(f'{len(pages)} pages, {sum(len(p.links) for p in pages.values())} links, '
          f'{len(broken)} broken')
    return 1 if broken else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else '_site'))
