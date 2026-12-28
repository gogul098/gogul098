"""Keeps the profile page current: contributions, pull requests and new projects.

Run by .github/workflows/update-profile.yml. It asks GitHub for the latest numbers,
redraws only the pictures whose data changed and rewrites the marked parts of README.md.
Friendly names and descriptions live in names.json; everything else has a sensible default.

    python update.py               fetch from GitHub (needs GITHUB_TOKEN)
    python update.py --data x.json use a saved reply instead, for testing
"""
import datetime as dt
import html
import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np

from pixels import C, I, crop, dsky, save

USER = 'gogul098'
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
LIVE = ROOT / 'assets' / 'live'
STATE = HERE / 'state.json'
RAW = f'https://raw.githubusercontent.com/{USER}/{USER}/main/assets/live'
ALL_PRS = f'https://github.com/search?q=author%3A{USER}+type%3Apr+-user%3A{USER}&amp;type=pullrequests'
MAX_BOXES = 8
LEVELS = {'NONE': 0, 'FIRST_QUARTILE': 1, 'SECOND_QUARTILE': 2, 'THIRD_QUARTILE': 3, 'FOURTH_QUARTILE': 4}
QUERY = '''query($user: String!, $prs: String!) {
  user(login: $user) {
    contributionsCollection { contributionCalendar { totalContributions
      weeks { contributionDays { date weekday contributionLevel } } } }
    repositories(first: 50, privacy: PUBLIC, isFork: false, ownerAffiliations: OWNER,
                 orderBy: {field: CREATED_AT, direction: DESC}) {
      nodes { name url description createdAt isArchived } }
  }
  search(query: $prs, type: ISSUE, first: 100) {
    nodes { ... on PullRequest { number title url state createdAt mergedAt
      repository { nameWithOwner isPrivate } } }
  }
}'''


# ---------------------------------------------------------------- data

def fetch():
    body = json.dumps({'query': QUERY, 'variables': {
        'user': USER, 'prs': f'author:{USER} type:pr -user:{USER} is:public sort:created-desc'}}).encode()
    req = urllib.request.Request('https://api.github.com/graphql', body, {
        'Authorization': f"Bearer {os.environ['GITHUB_TOKEN']}", 'User-Agent': f'{USER}-profile'})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                reply = json.load(r)
            if reply.get('errors') or not reply.get('data', {}).get('user'):
                raise RuntimeError(reply.get('errors') or 'GitHub sent an empty reply')
            return reply['data']
        except Exception as e:
            if attempt == 3:
                raise
            print('GitHub did not answer properly, trying again:', e)
            time.sleep(10 * 2 ** attempt)


def digest(data, old):
    """Boil GitHub's reply down to what the page shows."""
    cal = data['user']['contributionsCollection']['contributionCalendar']
    weeks = [[[d['date'], d['weekday'], LEVELS[d['contributionLevel']]] for d in w['contributionDays']]
             for w in cal['weeks']][-53:]
    prs = []
    found = sorted((p for p in data['search']['nodes'] if p), key=lambda p: (p['createdAt'], p['number']))
    for i, p in enumerate(found):                                       # closed ones keep their colour slot
        if not p['repository']['isPrivate'] and p['state'] in ('OPEN', 'MERGED'):
            prs.append({'repo': p['repository']['nameWithOwner'], 'number': p['number'], 'title': p['title'],
                        'url': p['url'], 'state': p['state'], 'created': p['createdAt'], 'merged': p['mergedAt'],
                        'colour': i})
    if not weeks or (not data['search']['nodes'] and old.get('prs')):
        raise SystemExit('GitHub returned nothing where there was data before; leaving the page as it is.')
    return {'total': cal['totalContributions'], 'weeks': weeks, 'prs': prs}


def new_repos(data, names, readme):
    out = []
    listed = re.sub(r'<!-- new-projects:start -->.*?<!-- new-projects:end -->', '', readme, flags=re.S).lower()
    for r in data['user']['repositories']['nodes']:
        if (r['createdAt'][:10] >= names['new_repos_since'] and r['description'] and not r['isArchived']
                and r['name'] != USER and r['name'] not in names['hide_repos']
                and f"({r['url']})".lower() not in listed):
            out.append(r)
    return out


# ---------------------------------------------------------------- words

def safe(text):
    """Make text from GitHub harmless inside a markdown table."""
    text = re.sub(r'[\x00-\x1f\u200b-\u200f\u202a-\u202e]+', ' ', text)
    text = html.escape(text, quote=False)
    text = re.sub(r'([\\|\[\]`*_~])', r'\\\1', text).replace('@', '&#64;').replace('://', '&#58;//')
    return text.strip()


def plain_title(t):
    t = re.sub(r'^\s*\w+(\([^)]*\))?!?:\s*', '', t)                      # "fix(tools): "
    t = re.sub(r'[\U0001F000-\U0001FFFF\u2600-\u27BF\uFE0F]+', '', t).strip()
    return t[:1].upper() + t[1:]


def label(repo, names):
    """(text painted on the mailbox, name used in sentences)"""
    if repo in names['labels']:
        return names['labels'][repo]
    name = repo.split('/')[1]
    short = re.sub(r'[^A-Z0-9 ]+', ' ', name.upper()).strip()
    return [short[:14].strip(), name]


def nice_date(iso):
    # the page's owner is in India, so merge dates use Indian time
    d = dt.datetime.fromisoformat(iso.replace('Z', '+00:00')) + dt.timedelta(hours=5, minutes=30)
    return f'{d.day} {d:%B %Y}'


def number(n):
    words = 'no one two three four five six seven eight nine'.split()
    return words[n] if n < 10 else str(n)


# ---------------------------------------------------------------- pictures

COLOURS = [('teal', 'mint', 'indigo'), ('plum', 'lilac', 'dusk'), ('red', 'rose', 'crim'),
           ('gold', 'lemon', 'orange'), ('blue', 'sky', 'indigo')]      # green is kept for merged
TICK = ((-6, 0), (-5, 1), (-4, 2), (-3, 3), (-2, 4), (-1, 3), (0, 2), (1, 1), (2, 0), (3, -1), (4, -2), (5, -3))
CONFETTI = ((-18, 2, 'lemon'), (-13, 14, 'pink'), (-9, 24, 'ice'), (-4, 6, 'orange'), (3, 18, 'mint'),
            (8, 9, 'lemon'), (12, 27, 'pink'), (16, 4, 'ice'), (-16, 21, 'mint'), (14, 16, 'orange'))


def mailboxes(boxes, merged, waiting, names, n=8):
    rows = (len(boxes) + 1) // 2
    height = 44 * rows + 44
    frames = []
    for k in range(n):
        g = I(320, height, 'cream')
        for y in range(8, height, 14):
            g.r(0, y, 320, 1, 'sand')
            for q in range(16):
                g.r(q * 20 + (y // 14 % 2) * 10, y, 1, 14, 'sand')
        g.r(0, 0, 320, 3, 'ink')
        g.box(8, 8, 304, 26, 'dusk', 'ink', 'indigo', 'night')
        g.t('PULL REQUESTS', 20, 14, 'lemon', 2)
        g.t(f'{merged} MERGED', 250, 12, 'leaf' if k % 4 < 2 else 'mint')
        g.t(f'{waiting} WAITING', 250, 22, 'white')
        for i in range(rows * 2):
            x, y = 2 + (i % 2) * 160, 40 + (i // 2) * 44
            if i >= len(boxes):                                         # a spare box for the next one
                g.box(x + 4, y + 3, 142, 36, 'grey', 'ink', 'steel', 'slate')
                g.r(x + 4, y + 39, 142, 2, 'tan')
                g.box(x + 9, y + 8, 96, 26, 'white', 'ink')
                g.t('NEXT ONE', x + 14, y + 11, 'ink')
                g.t('COMING SOON', x + 14, y + 22, 'grey')
                g.box(x + 112, y + 10, 24, 23, 'coal', 'ink')
                g.r(x + 146, y + 8, 2, 20, 'steel')
                g.r(x + 146, y + 28, 10, 5, 'red')
                continue
            p = boxes[i]
            done = p['state'] == 'MERGED'
            c, hi, lo = ('green', 'leaf', 'teal') if done else COLOURS[p['colour'] % len(COLOURS)]
            g.box(x + 4, y + 3, 142, 36, c, 'ink', hi, lo)
            g.r(x + 4, y + 39, 142, 2, 'tan')
            g.box(x + 9, y + 8, 96, 26, 'white', 'ink')
            g.t(label(p['repo'], names)[0], x + 14, y + 11, 'ink')
            g.t(f"#{p['number']}", x + 14, y + 22, 'red')
            g.r(x + 146, y + 8, 2, 20, 'steel')
            if done:                                                    # open parcel, tick, confetti
                cx, up = x + 124, (0, 1, 2, 3, 3, 2, 1, 0)[k % 8]
                for q, (a, b, cc) in enumerate(CONFETTI):
                    g.p(cx + a + (k + q) % 3 - 1, y + 8 + (b + k * 2) % 30, cc)
                g.box(x + 112, y + 23, 24, 13, 'sand', 'ink', 'cream', 'tan')
                g.poly([(x + 112, y + 23), (x + 106, y + 19), (x + 115, y + 19), (x + 119, y + 23)], 'tan')
                g.poly([(x + 136, y + 23), (x + 142, y + 19), (x + 133, y + 19), (x + 129, y + 23)], 'tan')
                g.r(x + 114, y + 23, 20, 2, 'dark')
                for dx, dy in TICK:
                    g.r(cx + dx - 1, y + 13 - up + dy - 1, 4, 5, 'ink')
                for dx, dy in TICK:
                    g.r(cx + dx, y + 13 - up + dy, 2, 3, 'lemon' if k % 8 in (3, 4) else 'white')
                g.r(x + 60, y + 20, 44, 13, 'green')
                g.r(x + 60, y + 20, 44, 1, 'leaf')
                g.t('MERGED', x + 64, y + 23, 'white')
                g.r(x + 146, y + 4, 2, 24, 'steel')
                g.r(x + 148, y + 4 + k % 2, 8, 6, 'leaf')
            else:                                                       # sealed parcel
                f = (k + i * 3) % n
                bob = 1 if f in (2, 3) else 0
                g.box(x + 112, y + 15 - bob, 24, 18, 'sand', 'ink', 'cream', 'tan')
                g.r(x + 122, y + 16 - bob, 4, 16, 'tan')
                g.r(x + 113, y + 23 - bob, 22, 1, 'tan')
                g.box(x + 127, y + 18 - bob, 7, 6, 'white', 'ink')
                g.r(x + 148, y + 8, 8, 6, 'rose' if f in (4, 5) else 'red')
        g.r(0, height - 4, 320, 4, 'ink')
        frames.append(g)
    return frames


def month_labels(weeks):
    out = []
    for i, week in enumerate(weeks):
        for date, _, _ in week:
            if date.endswith('-01') or (i == 0 and date == week[-1][0]):
                x = 1 + i * 6
                if out and x - out[-1][0] < 21:
                    out.pop()
                if x <= 302:
                    out.append((x, dt.date.fromisoformat(date).strftime('%b').upper()))
                break
    return out


def tower(total, weeks, n=18):
    lit = {1: 'orange', 2: 'gold', 3: 'lemon', 4: 'white'}
    rng = np.random.default_rng(8)
    stars = [(int(rng.integers(0, 320)), int(rng.integers(0, 44))) for _ in range(30)]
    shift = 18 * (len(str(total)) - 3)
    months = month_labels(weeks)
    frames = []
    for k in range(n):
        g = dsky(320, 162, ['ink', 'night', 'dusk', 'indigo', 'indigo', 'dusk'])
        for x, y in stars:
            g.p(x, y, 'white')
        g.t(str(total), 14, 9, 'lemon', 3, sh='crim')
        g.t('CONTRIBUTIONS', 74 + shift, 9, 'white', 2, sh='ink')
        g.t('ONE YEAR. ONE WINDOW PER DAY.', 75 + shift, 26, 'lilac')
        g.r(0, 40, 320, 122, 'ink')
        g.r(0, 41, 320, 121, 'brickd')
        for y in range(41, 162, 4):
            g.r(0, y, 320, 1, (0x6d, 0x2f, 0x32))
        g.r(0, 38, 320, 4, 'ink')
        g.r(0, 39, 320, 2, 'steel')
        for i, week in enumerate(weeks):
            for _, q, level in week:
                x, y = 1 + i * 6, 47 + q * 13
                on = level and (k < 9 or i < (k - 9) * 7.5)
                g.r(x, y, 5, 9, 'ink')
                g.r(x + 1, y + 1, 3, 7, lit[level] if on else 'night')
                g.r(x, y + 9, 5, 1, 'brickl')
                if on:
                    g.r(x + 1, y + 7, 3, 1, 'orange' if level > 1 else 'brick')
                    if (i * 7 + q * 3) % 11 == 0 and level < 4:         # someone is home
                        s = (k // 3 + i) % 3
                        g.r(x + 1 + min(s, 1), y + 4, 2, 4, 'ink')
                        g.p(x + 1 + min(s, 1), y + 3, 'ink')
                    if (i + q * 5 + k) % 29 == 0 and level > 1:
                        g.r(x + 1, y + 1, 1, 7, 'white')
                elif (i * 5 + q * 11) % 17 == 0:
                    g.r(x + 1, y + 1, 3, 2, 'dusk')
        g.r(0, 140, 320, 22, 'ink')
        g.r(0, 141, 320, 20, 'slate')
        g.r(0, 141, 320, 1, 'steel')
        for x, m in months:
            g.t(m, x, 147, 'lemon')
        frames.append(g)
    return frames


# ---------------------------------------------------------------- page

def picture(name, link, alt, width):
    return (f'<a href="{link}"><picture><source media="(prefers-reduced-motion: reduce)" '
            f'srcset="{RAW}/{name}-still.webp"><img src="./assets/live/{name}.webp" width="{width}" '
            f'align="top" alt="{html.escape(alt)}"></picture></a>')


def file_name(p):
    slug = re.sub(r'[^a-z0-9]+', '-', p['repo'].lower()).strip('-')
    return f"pr-{slug}-{p['number']}-{p['state'].lower()}"


def choose(prs):
    """Merged first, then open, newest first, and always leave room for some of each."""
    merged = sorted((p for p in prs if p['state'] == 'MERGED'), key=lambda p: p['merged'], reverse=True)
    waiting = sorted((p for p in prs if p['state'] == 'OPEN'), key=lambda p: (p['created'], p['number']), reverse=True)
    m = min(len(merged), max(MAX_BOXES // 2, MAX_BOXES - len(waiting)))
    return merged, waiting, merged[:m] + waiting[:MAX_BOXES - m]


def swap(readme, mark, body):
    start, end = f'<!-- {mark}:start -->', f'<!-- {mark}:end -->'
    if readme.count(start) != 1 or readme.count(end) != 1:
        raise SystemExit(f'README.md needs exactly one pair of {mark} markers')
    a, b = readme.index(start) + len(start), readme.index(end)
    return readme[:a] + '\n' + body + ('\n' if body else '') + readme[b:]


def pr_text(merged, waiting, names):
    m, w = len(merged), len(waiting)
    s = "Fixes I've sent to other people's open-source projects."
    if m:
        p = merged[0]
        lead = 'My fix' if m == 1 else f'{number(m).capitalize()} have been merged. The latest, my fix'
        s += f" {lead} to **{safe(label(p['repo'], names)[1])}**{' was merged' if m == 1 else ', went in'} on {nice_date(p['merged'])}."
    if w:
        one = w == 1
        s += (f" {'The other' if m else 'All'} {number(w)} {'is' if one else 'are'} still open and waiting on the maintainers."
              if m or not one else ' It is still open and waiting on the maintainers.')
    lines = [s, '', '| Project | What it fixes | Status |', '|:--|:--|:--|']
    for p in merged + waiting:
        repo, n = p['repo'], p['number']
        what = names['fixes'].get(f'{repo}#{n}') or plain_title(p['title'])
        badge = (f'https://img.shields.io/github/pulls/detail/state/{repo}/{n}'
                 f'?style=flat-square&label=%23{n}&labelColor=1b1a35')
        lines.append(f"| [**{safe(label(repo, names)[1])}**](https://github.com/{repo}) | [{safe(what)}]({p['url']}) "
                     f"| [![Pull request status]({badge})]({p['url']}) |")
    return '\n'.join(lines)


def main():
    names = json.loads((HERE / 'names.json').read_text())
    old = json.loads(STATE.read_text()) if STATE.exists() else {}
    data = json.loads(Path(sys.argv[2]).read_text()) if sys.argv[1:2] == ['--data'] else fetch()
    now = digest(data, old)
    merged, waiting, boxes = choose(now['prs'])
    readme = (ROOT / 'README.md').read_text()
    LIVE.mkdir(parents=True, exist_ok=True)
    look = {'labels': names['labels'], 'prs': [[file_name(p), p['colour']] for p in boxes],
            'counts': [len(merged), len(waiting)]}

    if [old.get('total'), old.get('weeks')] != [now['total'], now['weeks']] or not (LIVE / 'contributions.webp').exists():
        save(LIVE / 'contributions', tower(now['total'], now['weeks']), [260] * 9 + [190] * 9)
        print('redrew contributions:', now['total'])
    if old.get('look') != look or not (LIVE / 'pr-title.webp').exists():
        frames = mailboxes(boxes, len(merged), len(waiting), names)
        for f in LIVE.glob('pr-*.webp'):
            f.unlink()
        save(LIVE / 'pr-title', crop(frames, 0, 0, 320, 38), 260)
        spots = [file_name(p) for p in boxes] + ['pr-next'] * (len(boxes) % 2)
        for i, name in enumerate(spots):
            y = 38 + 44 * (i // 2)
            last = i // 2 == (len(spots) - 1) // 2
            save(LIVE / name, crop(frames, 160 * (i % 2), y, 160 * (i % 2) + 160, y + (50 if last else 44)), 260)
        print('redrew mailboxes:', len(merged), 'merged,', len(waiting), 'waiting')

    rows = [picture('pr-title', ALL_PRS, f'Pull requests: {number(len(merged))} merged, {number(len(waiting))} waiting', '100%')]
    cells = []
    for p in boxes:
        who = f"pull request {p['number']} to {label(p['repo'], names)[1]}"
        alt = f'Green mailbox with an opened parcel and a tick: {who}, merged' if p['state'] == 'MERGED' \
            else f'Mailbox with an unopened parcel: {who}'
        cells.append(picture(file_name(p), p['url'], alt, '50%'))
    if len(cells) % 2:
        cells.append(picture('pr-next', ALL_PRS, 'A spare mailbox for the next pull request', '50%'))
    rows += [''.join(cells[i:i + 2]) for i in range(0, len(cells), 2)]
    new = swap(readme, 'mailboxes', '\n'.join(rows))
    new = swap(new, 'contributions', picture('contributions', f'https://github.com/{USER}',
               f"{now['total']} contributions in one year. A tower block with one window per day, lit on the days he contributed.", '100%'))
    new = swap(new, 'pull-requests', pr_text(merged, waiting, names))
    new = swap(new, 'new-projects', '\n'.join(
        ['| New project | What it does |', '|:--|:--|'] +
        [f"| [**{safe(r['name'])}**]({r['url']}) | {safe(r['description'])} |" for r in fresh]) if (fresh := new_repos(data, names, new)) else '')
    if new != readme:
        (ROOT / 'README.md').write_text(new)
        print('updated README.md')
    now['look'] = look
    if now != old:
        STATE.write_text(json.dumps(now, separators=(',', ':'), ensure_ascii=False) + '\n')


if __name__ == '__main__':
    main()
