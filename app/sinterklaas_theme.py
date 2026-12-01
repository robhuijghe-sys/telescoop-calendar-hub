"""One-day Sinterklaas edition of the calendar display."""
import re
from datetime import datetime
from pathlib import Path
from unicodedata import normalize
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup, NavigableString

TZ = ZoneInfo('Europe/Brussels')
START = datetime(2026, 12, 3, 0, 5, tzinfo=TZ)
END = datetime(2026, 12, 3, 16, tzinfo=TZ)
STATIC = Path(__file__).parent / 'static'
CSS = (STATIC / 'sinterklaas-2026.css').read_text(encoding='utf-8')
SCRIPT = (STATIC / 'sinterklaas-2026.js').read_text(encoding='utf-8')

ADJECTIVES = {
    'ananda': 'chocoladelettersproevende',
    'annamarie': 'briefjeslezende',
    'ariane': 'pakjeslintkrullende',
    'axelle': 'stafzwaaiende',
    'chantal': 'marsepeinsmullende',
    'charlotte': 'speculaasknibbelende',
    'christophe': 'pepernotenjonglerende',
    'eline': 'stoomboottoeterende',
    'fanny': 'pakjespuzzelende',
    'fatima zahra': 'stoombootwuivende',
    'guler': 'mijterpassende',
    'güler': 'mijterpassende',
    'hanne': 'wortelraspende',
    'hans': 'dakgootdansende',
    'helena': 'strooigoedsorterende',
    'imane': 'sintversjesfluisterende',
    'jorge': 'schoorsteenzoekende',
    'kathy': 'schoentjesvullende',
    'katrien': 'mandarijnpellende',
    'kim': 'pakjesschuddende',
    'kristal': 'goudenstafpoetsende',
    'lara': 'pakjesstapelende',
    'lien': 'speculaasbrekende',
    'liese': 'pepernotentellende',
    'magda': 'paardenmanenkammende',
    'mailis': 'chocoladeletterzoekende',
    'maïlis': 'chocoladeletterzoekende',
    'marinela': 'marsepeinknabbelende',
    'mila': 'wortelsverzamelende',
    'milla': 'wortelsverzamelende',
    'noemi': 'sintliedjesneuriënde',
    'noëmi': 'sintliedjesneuriënde',
    'rob': 'speculaaskeurende',
    'rudi': 'schoorsteenmetende',
    'safia': 'pakpapierkrakende',
    'silke': 'chocoladeletterknabbelende',
    'sinterklaas': 'pakjesbrengende',
    'sofie': 'pepernotenbakkende',
    'steven': 'dakpannentellende',
    'sylke': 'chocoladeletterknabbelende',
    'tasnim': 'mandarijnrollende',
    'veronica': 'chocoladekrakende',
    'wout': 'wortelknagende',
}
NAME_VARIANTS = {normalize(form, name) for name in ADJECTIVES for form in ('NFC', 'NFD')}
NAME_PATTERNS = [re.escape(name).replace(r'\ ', r'\s+') for name in sorted(NAME_VARIANTS, key=lambda name: (-len(name), name))]
NAME_PATTERN = re.compile(
    r'(?<![\w\u0300-\u036f])(?:anna[\s\-‐‑–—]?marie|' + '|'.join(NAME_PATTERNS) + r')(?![\w\u0300-\u036f])',
    re.IGNORECASE,
)
INSTAPPERS = re.compile(r'^\s*instappers?\s*:', re.IGNORECASE)
PUPIL_ADJECTIVES = ('sintliedjeszingende', 'pepernotenproevende', 'schoentjeszettende', 'wortelverzamelende')
NAME_PANELS = '.calendar-day .item-text, .calendar-day .stage-name, .calendar-day .stage-detail, .calendar-day .stage-note, .focus'


def sinterklaas_change_at(now):
    if now < START:
        return START
    if now < END:
        return END
    return None


def name_adjectives(text):
    pupils = INSTAPPERS.match(text)
    if pupils:
        for entry in re.finditer(r'[^,;\n]+', text[pupils.end():]):
            name = entry[0].strip()
            if name and name[0].isupper() and all(char.isalpha() or char in " -’'" for char in name):
                start = pupils.end() + entry.start() + len(entry[0]) - len(entry[0].lstrip())
                choice = sum(map(ord, normalize('NFC', name).casefold())) % len(PUPIL_ADJECTIVES)
                yield start, PUPIL_ADJECTIVES[choice]
        return

    for match in NAME_PATTERN.finditer(text):
        name = ' '.join(normalize('NFC', match[0]).casefold().split())
        if name.startswith('anna') and name.endswith('marie'):
            name = 'annamarie'
        if name in ADJECTIVES:
            yield match.start(), ADJECTIVES[name]


def decorate_names(soup):
    for panel in soup.select(NAME_PANELS):
        text = []
        locations = []
        offset = 0
        for node in panel.descendants:
            if node.name == 'br':
                text.append('\n')
                offset += 1
            elif isinstance(node, NavigableString):
                text.append(str(node))
                locations.append((offset, node))
                offset += len(node)

        adjectives = iter(name_adjectives(''.join(text)))
        match = next(adjectives, None)
        for offset, node in locations:
            if match is None:
                break
            position = 0
            while match is not None and match[0] < offset + len(node):
                start, adjective = match
                index = start - offset
                if index > position:
                    node.insert_before(node[position:index])
                prefix = soup.new_tag('span', attrs={'class': 'sinterklaas-adjective'})
                prefix.string = adjective
                node.insert_before(prefix)
                node.insert_before(' ')
                position = index
                match = next(adjectives, None)
            if position:
                node.replace_with(node[position:])


def decorations():
    lights = ((51, 24), (58, 60), (64, 34), (69, 13), (83, 55), (89, 29), (94, 65), (97, 16))
    stars = ''.join(
        f'<i class="sint-star" style="--x:{x}%;--y:{y}%;--delay:{index * -.73:.2f}s"></i>'
        for index, (x, y) in enumerate(lights)
    )
    cookies = ''.join(
        f'<i class="sint-pepernoot" style="--x:{x}%;--y:{y}%;--delay:{index * -1.03:.2f}s"></i>'
        for index, (x, y) in enumerate(((45, 80), (54, 72), (60, 90), (85, 82), (93, 88)))
    )
    return stars + cookies


def sinterklaas_document(document, change_at):
    if change_at is None:
        return document
    watch_until = f' data-ignore-from="{END.isoformat()}"' if change_at == START else ''
    script = f'<script id="sinterklaas-script" data-change-at="{change_at.isoformat()}"{watch_until}>{SCRIPT}</script>'
    if change_at == START:
        return document.replace('</body>', script + '</body>', 1)

    soup = BeautifulSoup(document, 'html.parser')
    decorate_names(soup)
    document = str(soup)
    hero = f'''<section id="sinterklaas-hero" aria-labelledby="sinterklaas-title">
      <img class="sint-art" src="/calendar-editor/sinterklaas-watercolour-2026.webp" alt="" width="1680" height="600" fetchpriority="high">
      <div class="sint-decorations" aria-hidden="true">{decorations()}</div>
      <div class="sint-copy">
        <p>Donderdag 3 december</p>
        <h1 id="sinterklaas-title">Dag,<br><em>Sinterklaas!</em></h1>
      </div>
      <button type="button" id="sinterklaas-motion" aria-pressed="false" hidden>Animaties pauzeren</button>
    </section>'''
    document = document.replace('<html lang="nl">', '<html class="sinterklaas-2026" lang="nl">', 1)
    document = document.replace('</head>', '<style id="sinterklaas-style">' + CSS + '</style></head>', 1)
    document = document.replace('<div class="links">', hero + '<div class="links">', 1)
    return document.replace('</body>', script + '</body>', 1)
