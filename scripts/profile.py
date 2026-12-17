"""Refresh the profile SVGs with Python 3.10+ and an authenticated GitHub CLI.

Run 'python3 scripts/profile.py' at the repository root, then commit assets/.
Only public repositories and the public contribution calendar are used.
"""
import json
import subprocess
from collections import Counter
from datetime import date, timedelta
from html import escape
from pathlib import Path

USER = 'sudeepsagar123'
OUT = Path('assets')
BLUE, WHITE, MUTED, GRID = '#58a6ff', '#e6edf3', '#a3b1c2', '#263346'
DAY = timedelta(days=1)


def fetch():
    query = """
    query($user: String!, $after: String) {
      user(login: $user) {
        contributionsCollection { contributionCalendar {
          weeks { contributionDays { date contributionCount } }
        }}
        repositories(first:100, after:$after, ownerAffiliations:OWNER, privacy:PUBLIC) {
          nodes { name forkCount primaryLanguage { name } }
          pageInfo { hasNextPage endCursor }
        }
      }
    }
    """
    repos, cursor = [], []
    while True:
        raw = subprocess.check_output(['gh', 'api', 'graphql', '-f', 'query=' + query,
                                       '-f', 'user=' + USER, *cursor])
        result = json.loads(raw)
        if result.get('errors'):
            raise RuntimeError(result['errors'])
        user = result['data']['user']
        page = user['repositories']
        repos.extend(dict(name=r['name'], language=(r['primaryLanguage'] or {}).get('name'),
                          forks_count=r['forkCount']) for r in page['nodes'])
        info = page['pageInfo']
        if not info['hasNextPage']:
            break
        cursor = ['-f', 'after=' + info['endCursor']]
    weeks = user['contributionsCollection']['contributionCalendar']['weeks']
    counts = {d['date']: d['contributionCount'] for w in weeks for d in w['contributionDays']}
    return dict(end=max(counts), contributions=counts, repos=repos)


def label(x, y, value, size=16, color=WHITE, weight=500, anchor='start'):
    return (f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
            f'font-weight="{weight}" text-anchor="{anchor}">{escape(str(value))}</text>')


def rect(x, y, w, h, fill=GRID, radius=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}"/>'


def save(name, title, w, h, body):
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
           f'viewBox="0 0 {w} {h}" role="img" font-family="Segoe UI,Arial,sans-serif">',
           f'<title>{escape(title)}</title>', rect(0, 0, w, h, '#0d1117', 14), *body, '</svg>']
    (OUT / (name + '.svg')).write_text('\n'.join(svg) + '\n', encoding='utf-8')


def stats(repos, counts, end):
    body = [label(24, 33, 'GitHub Stats', 21, BLUE, 700),
            label(470, 32, end.strftime('%d %b %Y'), 14, MUTED, anchor='end')]
    metrics = [('Public repositories', len(repos)), ('Forks received', sum(r['forks_count'] for r in repos)),
               ('Contributions this past year', sum(counts.values())),
               ('Active days this past year', len(counts))]
    for i, (title, value) in enumerate(metrics):
        y = 71 + i * 33
        body.extend([rect(25, y-10, 8, 8, BLUE, 2), label(45, y, title, 17),
                     label(470, y, value, 19, WHITE, 700, 'end')])
    save('stats', 'GitHub Stats', 495, 195, body)


def languages(repos):
    # The profile renderer itself should not count as a Python project.
    dist = Counter(r['language'] for r in repos if r['language'] and r['name'] != USER)
    total = dist.total()
    if not total:
        raise ValueError('No primary languages reported')
    items = dist.most_common()
    if len(items) > 6:
        items = items[:5] + [('Other', sum(v for _, v in items[5:]))]
    colors = ['#58a6ff', '#ff985c', '#bc9aff', '#56d4a0', '#ffd56e', '#f778ba']
    body = [label(26, 37, 'Top Languages', 22, BLUE, 700),
            label(874, 36, f'Primary language of {total} public repositories', 16, MUTED, anchor='end')]
    start = 0
    for i, (name, n) in enumerate(items):
        left, right = round(848*start/total), round(848*(start+n)/total)
        body.append(rect(26+left, 59, max(1, right-left-3), 14, colors[i], 4))
        x, y = 26 + 288*(i%3), 111 + 36*(i//3)
        body.extend([rect(x, y-12, 12, 12, colors[i], 6), label(x+21, y, name, 17),
                     label(x+257, y, f'{100*n/total:.1f}%', 17, WHITE, 700, 'end')])
        start += n
    save('languages', 'Top languages by primary repository language', 900, 139+36*((len(items)-1)//3), body)


def trophies(counts, end):
    best = run = 0
    prev = None
    for d in sorted(counts):
        run = run+1 if prev and d == prev+DAY else 1
        best = max(run, best)
        prev = d
    weeks = Counter()
    for d, n in counts.items():
        weeks[d - d.weekday()*DAY] += n
    months = Counter(d.strftime('%Y-%m') for d in counts.elements())
    awards = [('Longest streak', f'{best} days', '#ffce64'), ('Best day', max(counts.values(), default=0), BLUE),
              ('Best week', max(weeks.values(), default=0), '#b69afa'),
              ('Best month', max(months.values(), default=0), '#54dba1')]
    body = [label(450, 28, 'Contribution records for the year ending ' + end.strftime('%d %b %Y'),
                  16, MUTED, 500, 'middle')]
    for i, (title, value, color) in enumerate(awards):
        x = 114 + 224*i
        if i:
            body.append(rect(x-112, 52, 1, 115))
        body.extend([f'<g transform="translate({x} 75)" fill="{color}">',
                     '<circle r="32" opacity=".10"/>',
                     '<path d="M-12 -13H-21Q-21 0 -10 1M12 -13H21Q21 0 10 1M0 7V16M-8 17H8" '
                     f'fill="none" stroke="{color}" stroke-width="3" stroke-linecap="round"/>',
                     '<path d="M-14 -18H14Q14 8 0 9Q-14 8 -14 -18Z"/>',
                     '<path d="M0 -14L2 -9L8 -9L3 -5L5 1L0 -3L-5 1L-3 -5L-8 -9L-2 -9Z" fill="#111927"/></g>',
                     label(x, 137, value, 25, WHITE, 700, 'middle'),
                     label(x, 163, title, 17, MUTED, 500, 'middle')])
    save('trophies', 'Contribution trophies', 900, 187, body)


def activity(counts, end):
    months = [end.replace(day=1)]
    for _ in range(11):
        months.insert(0, (months[0]-DAY).replace(day=1))
    totals = Counter()
    for d, n in counts.items():
        totals[d.replace(day=1)] += n
    step = max(1, (max(totals.values(), default=0)+19)//20)*5
    body = [label(26, 37, 'Monthly contributions', 22, BLUE, 700),
            label(874, 36, f'{months[0]:%b %Y} – {end:%d %b %Y}', 16, MUTED, anchor='end'),
            '<defs><linearGradient id="area" x1="0" y1="0" x2="0" y2="1">'
            f'<stop stop-color="{BLUE}" stop-opacity=".36"/>'
            f'<stop offset="1" stop-color="{BLUE}" stop-opacity=".03"/></linearGradient></defs>']
    for i in range(5):
        y = 224-37*i
        body.extend([label(39, y+5, i*step, 14, MUTED, anchor='end'), rect(53, y, 813, 1)])
    points = [(59+73*i, 224-round(148*totals[m]/(4*step))) for i, m in enumerate(months)]
    line = 'M'+' L'.join(f'{x} {y}' for x, y in points)
    body.extend([f'<path d="{line} L862 224 H59 Z" fill="url(#area)"/>',
                 f'<path d="{line}" fill="none" stroke="{BLUE}" stroke-width="3" stroke-linejoin="round"/>'])
    for (x, y), month in zip(points, months):
        body.append(f'<circle cx="{x}" cy="{y}" r="4.5" fill="#ff906d"/>')
        if totals[month]:
            body.append(label(x, y-13, totals[month], 16, WHITE, 700, 'middle'))
        body.append(label(x, 254, month.strftime('%b'), 16, MUTED, anchor='middle'))
    save('activity', 'Monthly GitHub contributions', 900, 276, body)


def snake(counts, end):
    # Traverse each active column, then restore the calendar between passes.
    start = end - (end.weekday()+1)%7*DAY - 52*7*DAY
    cells = {}
    body = []
    prev = None
    colors = ['#1b2532', '#12452e', '#087d42', '#24b55a', '#55e77b']
    for col in range(53):
        sunday = start + col*7*DAY
        if sunday.month != prev and col < 51 and (col or sunday.day <= 7):
            body.append(label(28+col*16, 26, sunday.strftime('%b'), 14, MUTED))
        prev = sunday.month
        for row in range(7):
            d = sunday + row*DAY
            if d > end:
                break
            n = counts[d]
            level = sum(n >= threshold for threshold in (1, 3, 5, 10))
            x, y = 28+col*16, 39+row*16
            body.append(rect(x, y, 13, 13, colors[0], 3))
            if level:
                cells[col, row] = rect(x, y, 13, 13, colors[level], 3)
    path = [(-1, 3)]
    for col in range(53):
        row = path[-1][1]
        path.append((col, row))
        targets = sorted(y for x, y in cells if x == col)
        if targets and row-targets[0] > targets[-1]-row:
            targets.reverse()
        for target in targets:
            while row != target:
                row += 1 if target > row else -1
                path.append((col, row))
    path.extend((x, path[-1][1]) for x in range(53, 61))
    duration = len(path)*0.125
    rules = ['.tail{opacity:0}', '@media (prefers-reduced-motion:no-preference){']
    for i, (cell, square) in enumerate(cells.items()):
        at = 100*path.index(cell)/len(path)
        rules.append(f'@keyframes eat{i}{{0%,{at:.2f}%{{opacity:1}}{at+.4:.2f}%,94%{{opacity:0}}100%{{opacity:1}}}}')
        rules.append(f'.c{i}{{animation:eat{i} {duration}s linear infinite}}')
        body.append(f'<g class="c{i}">{square}</g>')
    rules.append('@keyframes crawl{')
    for i, (x, y) in enumerate(path):
        rules.append(f'{100*i/len(path):.2f}%{{transform:translate({28+16*x}px,{39+16*y}px)}}')
    rules.extend(['100%{transform:translate(1010px,39px)}}',
                  f'.tail{{opacity:1;animation:crawl {duration}s linear infinite}}','}'])
    body.append('<style>'+'\n'.join(rules)+'</style>')
    for i, color in enumerate(['#f0f6fc', '#90cbff', '#58a6ff', '#3082db', '#1f60b6'][::-1]):
        body.append(f'<g class="tail" style="animation-delay:{-i*.125}s">'+rect(0,0,13,13,color,4)+'</g>')
    body.append(label(28, 176, f'{sum(counts.values())} contributions in the year ending {end:%d %b %Y}', 15, MUTED))
    body.append(label(698, 176, 'Less', 14, MUTED))
    body.extend(rect(740+i*16, 165, 13, 13, c, 3) for i, c in enumerate(colors))
    body.append(label(828, 176, 'More', 14, MUTED))
    save('snake', 'Animated contribution calendar', 900, 194, body)


def render(data):
    OUT.mkdir(exist_ok=True)
    end = date.fromisoformat(data['end'])
    counts = Counter({date.fromisoformat(k): v for k, v in data['contributions'].items() if v})
    stats(data['repos'], counts, end)
    languages(data['repos'])
    trophies(counts, end)
    snake(counts, end)
    activity(counts, end)


if __name__ == '__main__':
    render(fetch())
