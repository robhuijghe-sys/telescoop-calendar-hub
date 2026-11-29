"""Responsive day cards reading the existing calendar without changing its text."""
import html
import json
import re
from difflib import SequenceMatcher

from bs4 import BeautifulSoup, NavigableString

from app.calendar_dynamic import MONTH_NAMES, MONTH_PALETTES, SEASONS, _event_line, category_for_row
from app.day_order import ABSENCE, AGENDA, REPLACEMENT, is_meeting, is_replacement, meeting_time_key, ordered_fragments
from app.display_format import MOMENT as TIME_MENTION, normalize_text
from app.rich_editor import reshape_html, bullet_body, bullet_lists


TYPE_PANELS = {'waarschuwing':'absence', 'vervanging':'absence', 'stage':'stage',
               'secretariaat':'practical', 'praktisch':'practical', 'personeel':'meeting',
               'overleg':'meeting', 'ouders':'activities', 'uitstap':'activities', 'algemeen':'activities'}
PANEL_LABELS = {'absence':'Afwezigheden en vervangingen','activities':'Dagprogramma','practical':'Praktische afspraken','meeting':'Overleg en agenda','stage':'Stages'}
PANEL_TYPES = {'absence':'waarschuwing','activities':'algemeen','practical':'secretariaat','meeting':'personeel','stage':'stage'}
PRACTICAL = re.compile(r'^(?:Secretariaat\b|[^\w]*Check maximumfactuur|[^\w]*Evaluaties in Skore|[^\w]*IJskast\b|[^\w]*Banken\b)', re.I)
MOMENT = re.compile(r'^((?:\d{1,2}u\d{2})(?:\s*[-–]\s*\d{1,2}u\d{2})?|VM|NM|hele dag|DAG|\d+(?:ste|de)(?:\s+en\s+\d+(?:ste|de))?\s+lesuur)\s*:\s*', re.I)
WEEKDAYS = ['maandag','dinsdag','woensdag','donderdag','vrijdag','zaterdag','zondag']
CLASS_LABEL = re.compile(r'(?<!\w)(?:GR[1-3]|(?:L[1-6])+|(?:K[O0-3])+|[1-6](?:ste|de|e)\s+leerjaar)(?!\w)', re.I)
SWIM_SWAP = re.compile(
    r'(GR3|L3)\s*[-–—:]\s*zwe?mmen\s+\(?\s*(?:i\.?\s*p\.?\s*v\.?|in plaats van)\s+'
    r'(L1|L2)\s*\)?(?:\s+\(zwembad[^()]*\))?\s*\.?', re.I)
SWIM_LESSONS = {
    ('GR3', 'L1'): ('2de lesuur: L1 - LIST LG2', '3de lesuur: L1 - MUVO'),
    ('L3', 'L2'): ('2de lesuur: L2 - MUVO', '3de lesuur: L2 - NED'),
}


CSS = '''
*{box-sizing:border-box}html,body{margin:0;padding:0;background:#fff;color:#000000;font-size:14px;line-height:1.5;-webkit-text-size-adjust:100%}.wrap{max-width:1100px;margin:auto;padding:20px 12px 28px}.logo{display:block;width:100%;max-width:210px;height:auto;margin:0 auto 10px}.links{margin-bottom:20px}.quick{margin:0;font-size:12px;line-height:1.6}.quick a{color:#232563;text-decoration:none;border-bottom:1px solid #d8e1c9}.month-card{margin:0 0 26px;background:#fff}.month-head{padding:10px 16px;color:white;border-radius:10px;display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:12px}.month-title{font-size:22px;line-height:1.3}.season{font-size:11px;letter-spacing:.08em}.focus{padding:8px 2px 13px;color:#000000;font-size:13px}.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:8px}.calendar-day{margin:0 0 23px}.day-header{color:white;border-radius:10px;padding:11px 16px;display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:12px}.day-header h2{font-size:14px;line-height:1.3;margin:0;font-weight:400}.day-header>span{font-size:12px;white-space:nowrap}.day-columns{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:14px;align-items:start}.day-main,.day-stages{min-width:0}.panel{color:#000000;line-height:1.15;border:1px solid #dce2ee;border-radius:12px;background:#fff;padding:14px 15px;margin-bottom:12px;min-width:0}.panel h3{font-size:15px;line-height:1.15;margin:0 0 8px;font-weight:700;color:#232563}.panel.activities{border-color:transparent;background:linear-gradient(#fff,#fff) padding-box,linear-gradient(115deg,#C5D91D 0%,#EEE926 42%,#DFB623 76%,#CBDB24 100%) border-box}.panel.activities>h3{color:#9C8200;background-image:linear-gradient(100deg,#9C8200 0,#A6A500 4em,#A87F00 9em);background-clip:text;-webkit-background-clip:text;-webkit-text-fill-color:transparent}.panel.absence{border-color:#FF2800}.absence h3{color:#FF2800}.panel.stage{border-color:transparent;background:linear-gradient(#fff,#fff) padding-box,linear-gradient(115deg,#067B9C 0%,#09ABE6 28%,#25E4DE 49%,#079FCB 72%,#075F7A 100%) border-box}.panel.stage>h3{color:#08749B;background-image:linear-gradient(100deg,#086B98 0,#007F89 1.5em,#075D85 3.5em);background-clip:text;-webkit-background-clip:text;-webkit-text-fill-color:transparent}.panel.practical{border-color:#68991C}.practical h3{color:#68991C}.panel.meeting{border-color:transparent;background:linear-gradient(#fff,#fff) padding-box,linear-gradient(115deg,#A50092 0%,#DE00C4 25%,#ED60E1 47%,#CA08BC 68%,#94008F 100%) border-box;background-size:100% 100%,240% 240%;background-position:0 0,0% 50%;animation:stage-border-flow 24s ease-in-out infinite alternate}.panel.meeting>h3{color:#B000A0;background-image:linear-gradient(100deg,#A30091 0,#CF00B8 3em,#B82FCC 7em,#99008E 11em);background-clip:text;-webkit-background-clip:text;-webkit-text-fill-color:transparent}.calendar-row{display:grid;grid-template-columns:128px minmax(0,1fr);gap:10px;padding:4px 0;align-items:baseline}.calendar-row:first-child{padding-top:0}.calendar-row:last-child{padding-bottom:1px}.item-text{min-width:0;overflow-wrap:anywhere;white-space:pre-wrap;font-size:14px;line-height:1.15}.moment{white-space:nowrap;font-size:12px;line-height:1.15;color:#000000}.absence-text,.training-text{color:#000000}.stage-item{margin:0 0 8px;color:#000000;font-size:14px;line-height:1.15;overflow-wrap:anywhere}.stage-item:last-child{margin-bottom:0}.stage-name{display:block;margin-bottom:0}.stage-detail{display:block;font-size:13px;line-height:1.15}.stage-note{font-size:13px;line-height:1.15;white-space:pre-wrap}.meeting-group,.meeting-group *{color:#000000!important;font-weight:400!important}.overleg-group,.overleg-group *{color:#000000!important;font-weight:400!important}.meeting-group+.meeting-group,.overleg-group+.meeting-group,.meeting-group+.overleg-group{margin-top:8px}.muted{color:#000000}.empty-day{padding:8px 15px}.wrap,.wrap *{font-weight:400!important}.wrap .month-title,.wrap .day-header h2,.wrap .panel h3,.wrap .activities .class-label,.wrap .activities .class-label *{font-weight:700!important}.panel,.panel *{line-height:1.15}.panel p,.panel div{margin-block-start:0}.item-text p,.item-text div{margin:0}.item-text,.item-text *,.stage-item,.stage-item *,.stage-note,.stage-note *{color:#000000!important}a:focus-visible{outline:3px solid #f7bf23;outline-offset:3px}
@media(max-width:720px){.wrap{padding:12px 8px 20px}.logo{max-width:170px}.day-columns{grid-template-columns:1fr;gap:0}.day-header{padding:10px 13px}.day-header h2{font-size:14px}.panel{padding:12px 13px}.calendar-row{grid-template-columns:112px minmax(0,1fr);gap:8px}.moment{font-size:12px}.month-title{font-size:20px}.season,.day-header>span{font-size:11px}}
@media print{.calendar-day{break-inside:avoid}.month-head,.day-header,.panel.activities,.panel.activities>h3,.panel.meeting,.panel.meeting>h3,.panel.stage,.panel.stage>h3{print-color-adjust:exact;-webkit-print-color-adjust:exact}.wrap{max-width:none;padding:0}}
'''

CSS += '.calendar-bullets{list-style:disc;margin:0;padding-left:20px;white-space:normal}.calendar-bullets li{margin:0;padding:2px 0;white-space:pre-wrap}'


# The painted artwork stays behind live date text. Preserve the standard header
# padding and line height so today takes exactly the same space as other dates.
CSS += """
.calendar-day.is-today>.day-header{position:relative;isolation:isolate;overflow:hidden;background:#08294e!important}
.calendar-day.is-today>.day-header::before{content:'';position:absolute;inset:0 0 0 auto;width:360px;max-width:100%;z-index:-1;background:linear-gradient(90deg,#08294e 0%,rgba(8,41,78,.92) 35%,rgba(8,41,78,0) 66%),url('/calendar-editor/today-sky-v2.webp') right 43%/auto 92px no-repeat;pointer-events:none}
.day-header .today-label{display:none}
.calendar-day.is-today>.day-header h2{display:flex;align-items:center;gap:12px;position:relative;color:#fff;max-width:calc(100% - 100px);text-shadow:0 1px 3px #08294e;white-space:nowrap}
.calendar-day.is-today>.day-header .today-label{display:inline-block;flex:none;color:#f4cb74;font-size:9px;line-height:1;letter-spacing:.13em;text-transform:uppercase}
@media(max-width:520px){.calendar-day.is-today>.day-header::before{background-image:linear-gradient(90deg,#08294e 0%,rgba(8,41,78,.94) 54%,rgba(8,41,78,0) 79%),url('/calendar-editor/today-sky-v2.webp');background-size:auto,auto 84px;background-position:left top,right 43%}.calendar-day.is-today>.day-header h2{max-width:calc(100% - 52px);gap:8px}.calendar-day.is-today>.day-header .today-label{font-size:8px;letter-spacing:.08em}}
@media(max-width:380px){.calendar-day.is-today>.day-header .today-label{display:none}}
@media print{.calendar-day.is-today>.day-header{print-color-adjust:exact;-webkit-print-color-adjust:exact}}
"""

# Month artwork has its own decorative layer; the existing padding and title
# line height keep every month header at its original desktop/mobile height.
CSS += """
.month-head{position:relative;isolation:isolate;overflow:hidden;justify-content:flex-start}
.month-art{position:absolute;inset:0 0 0 auto;width:360px;max-width:100%;z-index:-1;background-repeat:no-repeat;background-position:left top,right center;background-size:auto,auto 82px;pointer-events:none}
.month-title,.month-head .season{position:relative;flex:none;white-space:nowrap;color:#fff;text-shadow:0 1px 3px rgba(0,0,0,.35)}
.month-head .season{letter-spacing:.12em}
@media(max-width:520px){.month-art{width:250px;background-size:auto,auto 76px}.month-head{gap:10px}.month-head .season{font-size:9px;letter-spacing:.08em}}
@media(max-width:360px){.month-title{font-size:18px;line-height:26px}.month-head{gap:8px}}
"""


# Gold / oxygen-blue metallic outline for the Stages panel only.
# The content remains white (or keeps its seasonal background) and readable.
STAGE_FRAME_CSS = """
html .wrap .panel.stage{
  --stage-fill:#fff;
  border:1px solid transparent;
  background:
    linear-gradient(var(--stage-fill),var(--stage-fill)) padding-box,
    linear-gradient(120deg,
      #8A5F25 0%,#EAA930 12%,#F5BD42 20%,#FFF4C5 25%,
      #93E1F7 35%,#4894C9 45%,#D8F7FF 53%,
      #EAA930 65%,#FFE8A1 72%,#296D9A 85%,#93E1F7 94%,#EAA930 100%) border-box;
  background-size:100% 100%,240% 240%;
  background-position:0 0,0% 50%;
  box-shadow:0 0 0 .5px rgba(234,169,48,.10),
             0 0 6px rgba(72,148,201,.14),
             0 0 8px rgba(245,189,66,.10);
  animation:stage-border-flow 24s ease-in-out infinite alternate,
            stage-border-glow 6s ease-in-out infinite alternate;
}
"""

# Global keyframes must not be prefixed by scoped_css (used for the edit preview).
STAGE_FRAME_MOTION_CSS = """
@keyframes stage-border-flow{
  from{background-position:0 0,0% 50%}
  to{background-position:0 0,100% 50%}
}
@keyframes stage-border-glow{
  from{box-shadow:0 0 0 .5px rgba(234,169,48,.09),
                   0 0 5px rgba(72,148,201,.11),
                   0 0 7px rgba(245,189,66,.08)}
  to{box-shadow:0 0 0 .5px rgba(147,225,247,.22),
                 0 0 9px rgba(72,148,201,.22),
                 0 0 11px rgba(245,189,66,.16)}
}
@media(prefers-reduced-motion:reduce){
  html .wrap .panel.stage{animation:none;background-position:0 0,45% 50%}
  html .wrap .panel.meeting{animation:none;background-position:0 0,45% 50%}
}
@media print{
  html .wrap .panel.stage{animation:none;box-shadow:none;background-position:0 0,45% 50%}
  html .wrap .panel.meeting{animation:none;background-position:0 0,45% 50%}
}
"""
CSS += STAGE_FRAME_CSS + STAGE_FRAME_MOTION_CSS
# Highlight only the substitute's name; regular calendar text stays unbolded.
CSS += '.wrap .panel.absence .replacement-person{font-weight:700!important}'
CSS += '.calendar-row.all-day-absences{display:block}'


def month_header(month):
    """Use each month's established hue, darkened behind accessible live text."""
    color = MONTH_PALETTES[month][0]
    rgb = tuple(round(int(color[i:i+2], 16) * .58) for i in (1, 3, 5))
    ink = '#%02x%02x%02x' % rgb
    transparent = 'rgba(%d,%d,%d,0)' % rgb
    artwork = (f'linear-gradient(90deg,{ink} 0%,{ink} 35%,{transparent} 70%),'
               f'url(/calendar-editor/months/month-{month:02d}-v1.webp)')
    return (f'<div class="month-head" data-calendar-month="{month:02d}" style="background:{ink}">'
            f'<span class="month-art" aria-hidden="true" style="background-image:{artwork}"></span>'
            f'<span class="month-title">{MONTH_NAMES[month]}</span>'
            f'<span class="season">{SEASONS[month]}</span></div>')


TODAY_SCRIPT = """<script id="calendar-today">
(() => {
  const formatter = new Intl.DateTimeFormat('en-CA', {timeZone:'Europe/Brussels',year:'numeric',month:'2-digit',day:'2-digit'});
  function markToday() {
    const parts = Object.fromEntries(formatter.formatToParts(new Date()).map(p => [p.type,p.value]));
    const today = parts.year + '-' + parts.month + '-' + parts.day;
    document.querySelectorAll('.calendar-day[data-calendar-date]').forEach(day => {
      const current = day.dataset.calendarDate === today;
      day.classList.toggle('is-today', current);
      if (current) day.setAttribute('aria-current', 'date');
      else day.removeAttribute('aria-current');
    });
  }
  document.addEventListener('visibilitychange', markToday);
  setInterval(markToday, 60000);
  markToday();
})();
</script>"""


def scoped_css(scope):
    """Reuse the calendar styles in the management page without styling its forms."""
    def rule(match):
        selectors, declarations = match.groups()
        scoped = []
        for selector in selectors.split(','):
            selector = selector.strip()
            if selector in ('html','body'):
                scoped.append(scope)
            elif '.wrap' in selector:
                scoped.append(selector.replace('.wrap',scope))
            else:
                scoped.append(scope+' '+selector)
        return ','.join(scoped)+'{'+declarations+'}'
    scoped = re.sub(r'([^{}]+)\{([^{}]*)\}', rule, CSS.replace(STAGE_FRAME_MOTION_CSS, ''))
    return (scoped + STAGE_FRAME_MOTION_CSS.replace('html .wrap .panel.stage', scope + ' .panel.stage')
            .replace('html .wrap .panel.meeting', scope + ' .panel.meeting'))


def emphasize_classes(rich):
    """Emphasize class labels, including labels split across styled text or links."""
    soup = BeautifulSoup(rich, 'html.parser')
    nodes = list(soup.find_all(string=True))
    labels = [match.span() for match in CLASS_LABEL.finditer(''.join(str(node) for node in nodes))]
    position = 0
    for node in nodes:
        text = str(node)
        end = position + len(text)
        ranges = [(max(start,position)-position,min(stop,end)-position)
                  for start,stop in labels if start < end and stop > position]
        if ranges:
            offset = 0
            for start,stop in ranges:
                if start > offset:node.insert_before(NavigableString(text[offset:start]))
                label = soup.new_tag('span', attrs={'class':'class-label'})
                label.string = text[start:stop]
                node.insert_before(label)
                offset = stop
            if offset < len(text):node.insert_before(NavigableString(text[offset:]))
            node.extract()
        position = end
    return str(soup)


def retain_metadata(s, originals, fragments):
    """Keep explicit types through a full-day edit, including small text edits."""
    candidates = []
    for row in originals:
        for fragment in s.split_lines(row['body_html']):
            candidates.append((s.plain(fragment), row.get('activity_type','auto'), row.get('whole_day',0)))
    result = []
    for fragment in fragments:
        text = s.plain(fragment)
        exact = next((i for i,c in enumerate(candidates) if c[0] == text), None)
        if exact is None and candidates:
            ranked = [(SequenceMatcher(None, text, c[0], autojunk=False).ratio(), i) for i,c in enumerate(candidates)]
            score, index = max(ranked)
            exact = index if score >= .65 else None
        result.append(candidates.pop(exact)[1:] if exact is not None else ('auto',0))
    return result



# Recognition is intentionally limited to replacement lines, not absent colleagues.
PERSON_NAME = r"[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ]+(?:[’'-][A-ZÀ-ÖØ-Þ]?[a-zà-öø-ÿ]+)*(?:\s+[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ]+(?:[’'-][A-ZÀ-ÖØ-Þ]?[a-zà-öø-ÿ]+)*)?"
SCHOOL_GROUP = r"(?:GR[1-3]|KS|K0K1|K[0-3]|L[1-6])"
SUBSTITUTE_PATTERNS = (
    re.compile(rf"\b{SCHOOL_GROUP}\b\s*[-–]\s*(?P<person>{PERSON_NAME})(?=\s*(?:\(|vervangt\b|neemt\b|$))"),
    re.compile(rf"\b{SCHOOL_GROUP}\b\s*[-–]\s*[^:()\n]+:\s*(?P<person>{PERSON_NAME})(?=\s*(?:\(|$))"),
    re.compile(rf"\b(?P<person>{PERSON_NAME})\s+(?=vervangt\b|neemt\b.{0,80}\bover\b)"),
    re.compile(rf"\b(?:vervangen|overgenomen|overname)\s+door\s+(?P<person>{PERSON_NAME})(?=\s*(?:\(|$|voor\b))", re.I),
)


def emphasize_substitute(markup, source):
    """Wrap the replacing staff member's name in a presentation-only span."""
    if ABSENCE.search(source) and not REPLACEMENT.search(source):
        return markup
    if not (REPLACEMENT.search(source) or re.search(rf"\b{SCHOOL_GROUP}\b\s*[-–]", source, re.I)):
        return markup
    soup = BeautifulSoup(markup, 'html.parser')
    nodes = list(soup.find_all(string=True))
    value = ''.join(str(n) for n in nodes)
    person = next((m.span('person') for pattern in SUBSTITUTE_PATTERNS
                   if (m := pattern.search(value))), None)
    if person is None:
        return markup
    start, stop = person
    offset = 0
    for node in nodes:
        raw = str(node)
        lo, hi = max(0, start-offset), min(len(raw), stop-offset)
        if lo < hi:
            if lo:
                node.insert_before(NavigableString(raw[:lo]))
            emphasis = soup.new_tag('span', attrs={'class': 'replacement-person'})
            emphasis.string = raw[lo:hi]
            node.insert_before(emphasis)
            if hi < len(raw):
                node.insert_before(NavigableString(raw[hi:]))
            node.extract()
        offset += len(raw)
    return str(soup)


def sorted_absences(plain, items):
    """First all absences, then substitutions by period; keep event notes attached."""
    groups = []
    for item in items:
        if item.get('description') and groups and groups[-1][0]['record'] == item['record']:
            groups[-1].append(item)
        else:
            groups.append([item])

    def key(group):
        item = group[0]
        value = plain(item['rich'])
        if ABSENCE.search(value) and not REPLACEMENT.search(value):
            return (0, 0)
        if REPLACEMENT.search(value) or item['type'] in ('waarschuwing', 'vervanging'):
            return (1, meeting_time_key(value))
        return (2, meeting_time_key(value))

    return [item for group in sorted(groups, key=key) for item in group]



def add_swim_lessons(buckets):
    """Show the lessons directly below their current swap on this day."""
    swaps = []
    for key in ('absence', 'activities'):
        for index, item in enumerate(buckets[key]):
            if 'zw' not in item['text'].casefold():
                continue
            title = MOMENT.sub('', normalize_text(item['text']), count=1)
            match = SWIM_SWAP.fullmatch(title.upper())
            if match and match.groups() in SWIM_LESSONS:
                swaps.append((key, index, SWIM_LESSONS[match.groups()]))
    if not swaps:
        return

    def lesson_key(title):
        return re.sub(r'\W+', '', normalize_text(title)).casefold()

    present = {lesson_key(item['text']) for items in buckets.values() for item in items}
    inserts = []
    for key, index, lessons in swaps:
        additions = []
        for lesson in lessons:
            identity = lesson_key(lesson)
            if identity not in present:
                additions.append(dict(rich=lesson, text=lesson, custom=False, whole_day=False))
                present.add(identity)
        inserts.append((key, index + 1, additions))
    for key, index, additions in reversed(inserts):
        buckets[key][index:index] = additions


def render_calendar(s, hide_past=True, dates=None, cards_only=False, connection=None, editor_data=False, visible_from=None, public_view=False):
    selected = set(dates) if dates is not None else None
    owned = connection is None
    con = connection if connection is not None else s.core.db()
    try:
        if owned:con.execute('BEGIN')
        layout = json.loads(con.execute("SELECT value FROM settings WHERE key='editor_layout'").fetchone()[0])
        records = [dict(r) for r in con.execute('SELECT * FROM editor_lines WHERE deleted=0 ORDER BY date_local,id')]
        events = [dict(r) for r in con.execute('SELECT * FROM events WHERE visible_in_embed=1 ORDER BY start_at,id')]
        hidden = {r[0] for r in con.execute('SELECT date_local FROM editor_days WHERE hidden=1')}
        settings = dict(con.execute('SELECT key,value FROM settings'))
    finally:
        if owned:con.close()
    days = {e['date']:[] for e in layout.get('entries',[])}
    for row in records:
        if selected is not None and row['date_local'] not in selected:continue
        days.setdefault(row['date_local'],[]).append(dict(rich=s.without_bold(s.clean_html(row['body_html'])),type=row['activity_type'],
            whole_day=row['whole_day'],custom=row['custom_format'],event=False,record=('basis',row['id'])))
    for event in events:
        ds = s.datetime.fromisoformat(event['start_at']).astimezone(s.core.TZ).date().isoformat()
        if selected is not None and ds not in selected:continue
        days.setdefault(ds,[]).append(dict(rich=s.without_bold(s.clean_html(_event_line(event))),type=category_for_row(event),
            whole_day=event['all_day'],custom=bool(event['title_html'] or event['description_html']),event=True,record=('event',event['id'])))
    today = s.datetime.now(s.core.TZ).date()
    visible_from = visible_from if visible_from is not None else s.calendar_start_date()
    school_end = (today.year if today.month < 8 else today.year+1, 8)
    if public_view:
        from app.school_year_2027 import public_calendar_end, public_date_visible
        school_end = public_calendar_end(today, settings, school_end)
    months = {}
    for ds,items in sorted(days.items()):
        day = s.datetime.fromisoformat(ds).date()
        if public_view and not public_date_visible(day, today, settings):continue
        if selected is not None and ds not in selected:continue
        if ds in hidden or (hide_past and day<visible_from) or (selected is None and ((day.year,day.month)<(today.year,today.month) or (day.year,day.month)>school_end)):
            continue
        months.setdefault((day.year,day.month),[]).append((ds,items))

    def panel_for(item, meeting=False, previous=None):
        if item['type'] in TYPE_PANELS:
            return TYPE_PANELS[item['type']]
        text = item['text']
        if meeting or (AGENDA.match(text) and previous=='meeting'):
            return 'meeting'
        if re.search(r'\bstage(?:s|stagiair)?\b|\bstagiair',text,re.I):
            return 'stage'
        if ABSENCE.search(text) or is_replacement(text) or re.search(r'\bnascholing\b',text,re.I):
            return 'absence'
        if is_meeting(text):
            return 'meeting'
        if PRACTICAL.search(text):
            return 'practical'
        return 'activities'

    def content(item, key):
        soup = BeautifulSoup(item['rich'],'html.parser')
        for tag in soup.find_all(style=True):
            parts = []
            for part in tag['style'].split(';'):
                name,_,value = part.partition(':')
                if name.strip().lower() in ('font-weight','background-color','color'):
                    continue
                parts.append(part)
            if parts:tag['style']=';'.join(parts)
            else:del tag['style']
        rich = str(soup)
        return '<span data-custom-format="true">'+rich+'</span>' if item['custom'] else rich

    def moment_body(item):
        original = item['text']
        match = MOMENT.match(original)
        label,body = (match[1],original[match.end():]) if match else ('',original)
        if label.lower() in ('hele dag','dag') or (item['whole_day'] and not AGENDA.match(original)):
            label='DAG'
        elif not label and re.search(r'\bnascholing\b',original,re.I):
            label='DAG'
        elif re.match(r'^GR\d\s*-\s*niet op school:\s*GWP\s+Bosklassen\b',body,re.I):
            label='DAG'
        return label,body,match

    def editable(item,key):
        rich=content(item,key)
        if key=='stage':
            text=re.sub(r'\bstage\b\s*[:–-]?\s*','',s.plain(item['rich']),flags=re.I).strip()
        else:
            label,body,_=moment_body(item)
            text=(label+': ' if label else '')+body
        return s.clean_html(reshape_html(rich,text))

    def row(item,key):
        original=item['text']
        rich=content(item,key)
        label,body,match=moment_body(item)
        extra = ' absence-text' if key=='absence' and ABSENCE.search(original) else (' training-text' if key=='absence' and 'nascholing' in original.lower() else '')
        body_html = s.clean_html(reshape_html(rich,body)) if match else rich
        if key=='activities':body_html=emphasize_classes(body_html)
        if key=='absence':body_html=emphasize_substitute(body_html, original)
        # The time column is always present, aligning untimed rows as well.
        custom=' data-custom-format="true"' if item['custom'] else ''
        return f'<div class="calendar-row{extra}"><span class="moment">{html.escape(label)}</span><div class="item-text"{custom}>{body_html}</div></div>'

    def stage_item(item):
        rich = content(item,'stage')
        # The panel supplies the label; preserve the original text in storage.
        text = re.sub(r'\bstage\b\s*[:–-]?\s*', '', s.plain(item['rich']), flags=re.I).strip()
        rich = s.clean_html(reshape_html(rich,text))
        if item['description']:
            return '<div class="stage-note">'+rich+'</div>'
        head,*tail=re.split(r'\s+[–—-]\s+(?=toezicht)',text,maxsplit=1,flags=re.I)
        name,details=head,[]
        match=re.search(r'\s+(?:van\s+\d{1,2}u\d{2}\s+tot\s+\d{1,2}u\d{2}|bij\s+K\d)',head,re.I)
        if match:name,details=head[:match.start()],[head[match.start():].strip()]
        details+=tail
        custom=' data-custom-format="true"' if item['custom'] else ''
        return '<div class="stage-item"'+custom+'><span class="stage-name">'+s.clean_html(reshape_html(rich,name))+'</span> '+''.join('<span class="stage-detail">'+s.clean_html(reshape_html(rich,d))+'</span> ' for d in details)+'</div>'

    def rows(key, items):
        body, bullets = '', []
        def flush():
            if not bullets:return ''
            markup=bullet_lists(bullets)
            bullets.clear()
            if key=='stage':return '<div class="stage-note">'+markup+'</div>'
            return '<div class="calendar-row"><span class="moment"></span><div class="item-text">'+markup+'</div></div>'
        for item in items:
            if bullet_body(item['rich']) is not None:
                bullets.append(content(item,key))
            else:
                body+=flush()
                body+=stage_item(item) if key=='stage' else row(item,key)
        return body+flush()

    def absence_rows(items):
        all_day, other = [], []
        for item in items:
            label, body, _ = moment_body(item)
            # Older absences without a time or day part use the whole day.
            whole_day = label == 'DAG' or (not label and not TIME_MENTION.search(body))
            marker = ABSENCE.search(body)
            if whole_day and marker and not item['description'] and not REPLACEMENT.search(body):
                before = body[:marker.start()].rstrip()
                after = body[marker.end():].removeprefix('.')
                name = (before + after).strip(' :–—-')
                if name:
                    all_day.append(s.clean_html(reshape_html(content(item, 'absence'), name)))
                    continue
            other.append(item)
        summary = ''
        if all_day:
            summary = ('<div class="calendar-row absence-text all-day-absences">'
                       '<span class="moment">DAG</span> - <span class="item-text">'
                       + ', '.join(all_day) + '</span></div>')
        return summary + rows('absence', other)

    def panel(key,items):
        body=''
        if key=='absence':body=absence_rows(items)
        elif key=='meeting':
            group=None
            grouped=[]
            for item in items:
                if item['group']!=group:
                    if group is not None:body+=rows(key,grouped)+'</div>'
                    grouped=[]
                    body+='<div class="'+item['meeting_class']+'">';group=item['group']
                grouped.append(item)
            if group is not None:body+=rows(key,grouped)+'</div>'
        else:body=rows(key,items)
        return f'<section class="panel {key}"><h3>{PANEL_LABELS[key]}</h3>'+body+'</section>'

    blocks=[]
    rendered={}
    editing={}
    for (year,month),entries in months.items():
        c1,c2=MONTH_PALETTES[month]
        gradient=f'background:linear-gradient(135deg,{c1} 0%,{c2} 100%)'
        focus=settings.get(f'month_focus_{year}_{month:02d}',layout.get('focus',{}).get(f'{year}-{month:02d}',''))
        focus_html=f'<div class="focus"><span class="dot" style="background:{c1}"></span>{html.escape(focus)}</div>' if focus else ''
        cards=[]
        for ds,items in entries:
            packed=[f'<span data-card-index="{i}">{item["rich"]}</span>' for i,item in enumerate(items)]
            buckets={k:[] for k in ('absence','activities','practical','meeting','stage')}
            previous=None
            for group_index,fragment in enumerate(ordered_fragments(packed,style_meetings=True)):
                soup=BeautifulSoup(fragment,'html.parser')
                meeting=soup.select_one('.meeting-group,.overleg-group')
                for node in soup.select('[data-card-index]'):
                    source=items[int(node['data-card-index'])]
                    # Sort a stored activity as one unit, then draw its lines.
                    # This keeps its heading before instructions and times.
                    for line_index,rich in enumerate(s.split_lines(''.join(str(child) for child in node.contents))):
                        item=dict(source,rich=rich,text=s.plain(rich),description=source['event'] and line_index>0)
                        if item['description']:item['whole_day']=0
                        key=panel_for(item,bool(meeting),previous)
                        item['group']=group_index
                        item['meeting_class']=meeting['class'][0] if meeting else 'meeting-group'
                        if key=='meeting' and AGENDA.match(item['text']) and buckets['meeting']:
                            item['group']=buckets['meeting'][-1]['group']
                            item['meeting_class']=buckets['meeting'][-1]['meeting_class']
                        buckets[key].append(item);previous=key
            buckets['absence'] = sorted_absences(s.plain, buckets['absence'])
            activities=buckets['activities']
            heading=next((i for i,item in enumerate(activities) if re.fullmatch(r'digitale wolven\s*:?',s.plain(item['rich']),re.I)),None)
            slot=next((i for i,item in enumerate(activities) if re.search(r'\b(?:Panda|Scratch|Wunderkind|Digitale wolven)\b',s.plain(item['rich']),re.I) and i!=heading),None)
            if heading is not None and slot is not None and slot<heading:
                activities.insert(slot,activities.pop(heading))
            if editor_data:
                editing[ds]={key:[dict(item,rich=editable(item,key)) for item in bucket] for key,bucket in buckets.items()}
            # Derived rows belong on the card, outside the editable source records.
            add_swim_lessons(buckets)
            day=s.datetime.fromisoformat(ds)
            label=WEEKDAYS[day.weekday()]+' '+str(day.day)+' '+MONTH_NAMES[month].lower()
            current = ' is-today' if day.date() == today else ''
            aria_current = ' aria-current="date"' if current else ''
            card=f'<article class="calendar-day{current}" data-calendar-date="{ds}"{aria_current}><header class="day-header" style="{gradient}"><h2><span class="today-label">Vandaag</span>{label}</h2></header><div class="calendar-body">'
            if buckets['absence']:card+=panel('absence',buckets['absence'])
            left=''.join(panel(k,buckets[k]) for k in ('activities','practical','meeting') if buckets[k])
            if buckets['stage']:
                card+='<div class="day-columns"><div class="day-main">'+left+'</div><aside class="day-stages" aria-label="Stages">'+panel('stage',buckets['stage'])+'</aside></div>'
            elif left:card+='<div class="day-main">'+left+'</div>'
            if not items:card+='<p class="muted empty-day">Nog geen inhoud.</p>'
            rendered[ds]=card+'</div></article>'
            cards.append(rendered[ds])
        blocks.append('<section class="month-card">'+month_header(month)+focus_html+''.join(cards)+'</section>')
    if editor_data:return {'cards':rendered,'sections':editing}
    if cards_only:return rendered
    return '<!doctype html><html lang="nl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="refresh" content="7200"><title>Schoolkalender De Telescoop</title><style>'+CSS+'</style></head><body><main class="wrap"><img class="logo" src="https://telescoop-sgr8.smartschool.be/public/telescoop-sgr8/Images/P8JUKt6zzs28fnA9LjPg2owGK1768144749.PNG" alt="De Telescoop"><div class="links">'+s.links_html()+'</div>'+''.join(blocks)+'</main>'+TODAY_SCRIPT+'</body></html>'
