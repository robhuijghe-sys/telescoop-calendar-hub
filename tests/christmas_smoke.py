"""December themes switch at Brussels midnight and leave calendar records intact."""
import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.christmas_theme import christmas_active, christmas_document
from app.sinterklaas_theme import decorate_names

fragment = BeautifulSoup('''<div class="calendar-day">
  <div class="item-text">Rob, <b>Fatima</b>&nbsp;Zahra en Güler <a href="/example">Kathy</a>.</div>
  <div class="item-text"><span>instappers:</span> <b>No</b>ra Voorbeeld, Jan Voorbeeld</div>
  <div class="stage-name">Tasnim K0K1</div>
  <div class="stage-name">Odisee stagiaires:</div>
</div>''', 'html.parser')
decorate_names(fragment)
assert [node.get_text() for node in fragment.select('.item-text:first-child .sinterklaas-adjective')] == [
    'speculaaskeurende', 'stoombootwuivende', 'mijterpassende', 'schoentjesvullende',
]
assert fragment.a['href'] == '/example'
assert len(fragment.select('.item-text:nth-child(2) .sinterklaas-adjective')) == 2
assert fragment.select_one('.stage-name .sinterklaas-adjective').get_text() == 'mandarijnrollende'
assert fragment.select('.stage-name')[-1].get_text() == 'Odisee stagiaires:'

original = '<html lang="nl"><head></head><body><div class="links"></div>Original calendar</body></html>'
for instant, active in [
    ('2026-12-05T22:59:59+00:00', False),
    ('2026-12-05T23:00:00+00:00', True),
    ('2026-12-01T12:00:00+00:00', False),
    ('2026-12-25T22:59:59+00:00', True),
    ('2026-12-25T23:00:00+00:00', False),
    ('2027-12-10T12:00:00+01:00', False),
]:
    clock = datetime.fromisoformat(instant)
    assert christmas_active(clock) is active, instant
    document = christmas_document(original, clock)
    assert ('id="christmas-hero"' in document) is active, instant
    if clock.year == 2027 or clock.day == 25 and not active:
        assert document == original

temp = tempfile.TemporaryDirectory()
os.environ.update(DB_PATH=temp.name + '/calendar.db',
    CALENDAR_SNAPSHOT_PATH=temp.name + '/snapshot.json', APP_SECRET='test-only',
    ADMIN_RESET_PASSWORD='', ENABLE_ADMIN_RECOVERY_LOG='false',
    CALENDAR_SOURCE_GZ_B64='', CALENDAR_LINKS_GZ_B64='', CALENDAR_SNAPSHOT_GZ_B64='')
Path(os.environ['CALENDAR_SNAPSHOT_PATH']).write_text(json.dumps({'focus': {}, 'entries': []}))

from fastapi.testclient import TestClient
import app.simple_calendar as editor

class Clock(datetime):
    instant = datetime.fromisoformat('2026-12-03T00:04:59+01:00')

    @classmethod
    def now(cls, tz=None):
        return cls.instant.astimezone(tz) if tz else cls.instant.replace(tzinfo=None)

editor.datetime = Clock
with TestClient(editor.app) as client:
    response = client.post('/kalender-toevoegen', data={
        'date': '2026-12-28', 'lines': '10u30: overleg met Rob, Kathy en Rudi'}, follow_redirects=False)
    assert response.status_code == 303
    stored = editor.rows_all()
    before = client.get('/smartschool-calendar')
    assert 'id="sinterklaas-hero"' not in before.text
    assert 'data-change-at="2026-12-03T00:05:00+01:00"' in before.text
    assert 'id="christmas-start-watch"' in before.text
    assert 'id="christmas-hero"' not in before.text
    assert 'data-start="2026-12-06T00:00:00+01:00"' in before.text

    Clock.instant = datetime.fromisoformat('2026-12-02T23:05:00+00:00')
    sint = client.get('/smartschool-calendar', headers={'If-None-Match': before.headers['etag']})
    assert sint.status_code == 200
    assert 'id="sinterklaas-hero"' in sint.text and 'id="christmas-hero"' not in sint.text
    assert 'class="sint-star"' in sint.text and 'class="sint-pepernoot"' in sint.text
    assert 'data-change-at="2026-12-03T16:00:00+01:00"' in sint.text
    assert '<span class="sinterklaas-adjective">speculaaskeurende</span> Rob' in sint.text
    for route in ('/', '/kalender-wijzigen', '/kalender-dag/2026-12-28'):
        assert 'sinterklaas-' not in client.get(route).text
    artwork = client.get('/calendar-editor/sinterklaas-watercolour-2026.webp')
    assert artwork.status_code == 200
    assert artwork.headers['content-type'] == 'image/webp'
    assert artwork.content[:4] == b'RIFF' and artwork.content[8:12] == b'WEBP'
    Clock.instant = datetime.fromisoformat('2026-12-03T14:59:59+00:00')
    assert 'id="sinterklaas-hero"' in client.get('/smartschool-calendar').text

    Clock.instant = datetime.fromisoformat('2026-12-03T15:00:00+00:00')
    regular = client.get('/smartschool-calendar', headers={'If-None-Match': sint.headers['etag']})
    assert regular.status_code == 200
    assert 'sinterklaas-' not in regular.text
    assert 'id="christmas-hero"' not in regular.text and 'id="christmas-start-watch"' in regular.text
    assert 'overleg met Rob, Kathy en Rudi' in regular.text
    for instant in ('2026-12-04T12:00:00+01:00', '2026-12-05T23:59:59+01:00'):
        Clock.instant = datetime.fromisoformat(instant)
        regular = client.get('/smartschool-calendar')
        assert 'id="christmas-hero"' not in regular.text and 'sinterklaas-' not in regular.text

    Clock.instant = datetime.fromisoformat('2026-12-06T00:00:00+01:00')
    festive = client.get('/smartschool-calendar', headers={'If-None-Match': regular.headers['etag']})
    assert festive.status_code == 200
    assert 'sinterklaas-' not in festive.text
    assert 'id="christmas-hero"' in festive.text
    assert 'class="christmas-rudolph"' in festive.text
    assert 'class="christmas-light"' in festive.text
    assert 'class="christmas-flake"' in festive.text
    assert 'src="/calendar-editor/christmas-watercolour-2026.webp"' in festive.text
    assert 'class="christmas-fire-glow"' in festive.text
    assert "christophe: 'kerstballenpoetsende'" in festive.text
    assert 'id="christmas-script"' in festive.text
    assert 'halloween-' not in festive.text
    assert client.get('/smartschool-calendar', headers={'If-None-Match': festive.headers['etag']}).status_code == 304
    for route in ('/', '/kalender-wijzigen', '/kalender-dag/2026-12-28'):
        assert 'christmas-' not in client.get(route).text
    artwork = client.get('/calendar-editor/christmas-watercolour-2026.webp')
    assert artwork.status_code == 200
    assert artwork.headers['content-type'] == 'image/webp'
    assert artwork.content[:4] == b'RIFF' and artwork.content[8:12] == b'WEBP'
    Clock.instant = datetime.fromisoformat('2026-12-26T00:00:00+01:00')
    after = client.get('/smartschool-calendar', headers={'If-None-Match': festive.headers['etag']})
    assert after.status_code == 200
    assert 'christmas-' not in after.text
    assert 'overleg met Rob, Kathy en Rudi' in after.text
    assert editor.rows_all() == stored
print('DECEMBER_THEMES_SMOKE=PASS (Brussels transitions, names, cache, editor isolation and stored records)')
