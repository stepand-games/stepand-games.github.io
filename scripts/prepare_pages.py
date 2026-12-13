"""Build and validate the GitHub Pages directory using only the standard library."""

import re
import shutil
import stat
import sys
import xml.etree.ElementTree as ET
from datetime import date
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit


ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / '_site'
SITE_URL = 'https://stepand-games.github.io'
GAME = 'games/emilias-little-kitchen/'
LEGAL_ROUTES = ('privacy/', f'{GAME}privacy/', f'{GAME}terms/')
LEGAL_PAGES = {f'{lang}{route}index.html' for lang in ('', 'ru/') for route in LEGAL_ROUTES}
PAGES = LEGAL_PAGES | {'index.html', 'ru/index.html', f'{GAME}index.html', f'ru/{GAME}index.html'}
GAME_ASSETS = f'assets/{GAME}'
PUBLISH_FILES = PAGES | {
    '404.html',
    'favicon.ico',
    'robots.txt',
    'sitemap.xml',
    'assets/brand/favicon-64.png',
    'assets/brand/social-preview.png',
    'assets/brand/studio-logo-horizontal-512.png',
    'assets/brand/studio-logo-horizontal.png',
    'assets/css/site.css',
    'assets/fonts/manrope-cyrillic.woff2',
    'assets/fonts/manrope-latin.woff2',
    'assets/fonts/manrope-ofl.txt',
    'assets/icons/parent-principles.svg',
    'assets/js/game-screenshots.js',
    f'{GAME_ASSETS}social-preview.jpg',
    f'{GAME_ASSETS}splash-screen-768.webp',
    f'{GAME_ASSETS}splash-screen.png',  # HTML fallback for the WebP sources.
    f'{GAME_ASSETS}splash-screen.webp',
} | {
    f'{GAME_ASSETS}screenshots/{scene}-{width}.webp'
    for scene in ('cafe', 'cooking', 'creativity', 'photo-album')
    for width in (768, 1280, 1920)
}
PUBLISH_DIRS = {parent.as_posix() for name in PUBLISH_FILES for parent in Path(name).parents}
WINDOWS_PATH = re.compile(r'\b[A-Z]:[\\/]|\\\\[^\\/\s]+\\|\bfile:/', re.I)
CSS_URL = re.compile(r'''url\(\s*["']?([^"')]+?)["']?\s*\)''', re.I)
SOCIAL_URLS = {'og:image', 'og:image:url', 'og:image:secure_url', 'og:url', 'twitter:image', 'twitter:image:src'}
EN_MONTHS = 'January February March April May June July August September October November December'.split()
RU_MONTHS = 'января февраля марта апреля мая июня июля августа сентября октября ноября декабря'.split()


class Page(HTMLParser):
    def __init__(self, markup):
        super().__init__()
        self.references = []
        self.ids = set()
        self.feed(markup)
        self.close()

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if attrs.get('id'):
            self.ids.add(attrs['id'])
        self.references.extend(attrs[key] for key in ('src', 'href', 'poster', 'xlink:href') if key in attrs)
        # The site uses comma-separated file URLs with optional width descriptors.
        for candidate in (attrs.get('srcset') or '').split(','):
            if candidate.strip():
                self.references.append(candidate.split()[0])
        if tag == 'meta' and (attrs.get('property') or attrs.get('name')) in SOCIAL_URLS:
            self.references.append(attrs.get('content'))


def checked_mode(path):
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f'Links and reparse points are forbidden: {path}')
    if stat.S_ISREG(info.st_mode) and info.st_nlink > 1:
        raise ValueError(f'Hard links are forbidden: {path}')
    return info.st_mode


def source_file(relative):
    path = ROOT
    parts = Path(relative).parts
    for part in parts[:-1]:
        path /= part
        if not stat.S_ISDIR(checked_mode(path)):
            raise ValueError(f'Expected a source directory: {path}')
    path /= parts[-1]
    if not stat.S_ISREG(checked_mode(path)) or not path.resolve(strict=True).is_relative_to(ROOT):
        raise ValueError(f'Expected a regular file inside the repository: {path}')
    return path


def artifact_files(directory):
    for path in directory.iterdir():
        mode = checked_mode(path)
        if stat.S_ISDIR(mode):
            if path.relative_to(OUTPUT).as_posix() not in PUBLISH_DIRS:
                raise ValueError(f'Unexpected artifact directory: {path}')
            yield from artifact_files(path)
        elif stat.S_ISREG(mode):
            yield path.relative_to(OUTPUT).as_posix()
        else:
            raise ValueError(f'Unexpected file type: {path}')


def read_text(relative):
    markup = (OUTPUT / relative).read_text(encoding='utf-8')
    if WINDOWS_PATH.search(unquote(unescape(markup))):
        raise ValueError(f'Local absolute path: {relative}')
    return markup


def check_legal_date(relative, markup):
    if relative.startswith('ru/'):
        pattern = r'Дата вступления в силу:\s*</strong>\s*(\d{1,2}) ([а-я]+) (\d{4}) года\s*</p>'
        months, day_group, month_group = RU_MONTHS, 1, 2
    else:
        pattern = r'Effective date:\s*</strong>\s*([A-Za-z]+) (\d{1,2}), (\d{4})\s*</p>'
        months, day_group, month_group = EN_MONTHS, 2, 1
    match = re.search(pattern, markup)
    try:
        if match:
            date(int(match[3]), months.index(match[month_group]) + 1, int(match[day_group]))
            return
    except ValueError:
        pass
    raise ValueError(f'Missing or invalid effective date: {relative}')


def check_references(relative, references, fragment_ids):
    for reference in filter(None, references):
        target = urlsplit(urljoin(f'{SITE_URL}/{relative}', reference))
        if target.hostname != urlsplit(SITE_URL).hostname or target.scheme not in ('http', 'https'):
            continue
        path = unquote(target.path).lstrip('/')
        if not path or path.endswith('/'):
            path += 'index.html'
        elif f'{path}/index.html' in PAGES:
            path += '/index.html'
        if path not in PUBLISH_FILES:
            raise ValueError(f'Unpublished local target in {relative}: {reference}')
        if target.fragment and path in fragment_ids and unquote(target.fragment) not in fragment_ids[path]:
            raise ValueError(f'Missing anchor in {relative}: {reference}')


def validate_artifact():
    files = set(artifact_files(OUTPUT))
    if files != PUBLISH_FILES:
        raise ValueError(f'Artifact contents differ: missing {sorted(PUBLISH_FILES - files)}, '
                         f'unexpected {sorted(files - PUBLISH_FILES)}')

    sitemap = ET.fromstring(read_text('sitemap.xml'))
    namespace = '{http://www.sitemaps.org/schemas/sitemap/0.9}'
    urls = [entry.findtext(f'{namespace}loc') for entry in sitemap]
    expected_urls = {f'{SITE_URL}/{page.removesuffix("index.html")}' for page in PAGES}
    if (sitemap.tag != f'{namespace}urlset' or any(entry.tag != f'{namespace}url' for entry in sitemap)
            or len(urls) != len(expected_urls) or set(urls) != expected_urls):
        raise ValueError('sitemap.xml must list each public page exactly once')
    if f'Sitemap: {SITE_URL}/sitemap.xml' not in read_text('robots.txt').splitlines():
        raise ValueError('robots.txt does not point to the public sitemap')

    pages = {}
    fragment_ids = {}
    for relative in sorted(PAGES | {'404.html'}):
        markup = read_text(relative)
        pages[relative] = Page(markup)
        fragment_ids[relative] = pages[relative].ids
        if relative in LEGAL_PAGES:
            check_legal_date(relative, markup)
    for relative in sorted(files):
        suffix = Path(relative).suffix
        if suffix == '.svg':
            fragment_ids[relative] = {element.get('id') for element in ET.fromstring(read_text(relative)).iter()}
        elif suffix == '.js':
            # The screenshot viewer derives its URLs from the checked href and srcset in HTML.
            read_text(relative)
        elif suffix == '.css':
            check_references(relative, CSS_URL.findall(read_text(relative)), fragment_ids)
    for relative, page in pages.items():
        check_references(relative, page.references, fragment_ids)


def main():
    sources = {relative: source_file(relative) for relative in sorted(PUBLISH_FILES)}
    # lstat also detects dangling links at the output path.
    try:
        mode = checked_mode(OUTPUT)
    except FileNotFoundError:
        pass
    else:
        if not stat.S_ISDIR(mode):
            raise ValueError(f'Expected a publication directory: {OUTPUT}')
        shutil.rmtree(OUTPUT)
    OUTPUT.mkdir()
    for relative, source in sources.items():
        target = OUTPUT / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)

    validate_artifact()
    total = 0
    for relative in sources:
        size = (OUTPUT / relative).stat().st_size
        total += size
        print(f'{size:>10}  {relative}')
    print(f'Validated: {len(sources)} files, {total} bytes in {OUTPUT}')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ET.ParseError) as error:
        sys.exit(f'Pages artifact error: {error}')
