"""Render the GitHub contribution calendar as an arcade dance stage.

One b-boy style dancer moves freely between the days that have contributions:
flip jumps across the floor, footwork, headspins and freezes. Every landing makes
that green panel flash neon, pops a judgment and bumps the combo counter.

Usage: python dance_graph.py <github_user> <out_dir> [--from-json days.json]
Writes dance-graph.svg and dance-graph-dark.svg. Standard library only.
"""
import json, math, os, re, sys, urllib.request
from datetime import date

PITCH, CELL = 14, 11
SIDE, TOP, BOTTOM = 62, 150, 34         # room for rails, note screen + dancer, month labels
SCROLL = 1.1                             # seconds a note takes to rise to the judgment line
NEON = '#39ff14'
GREENS = ['#141a24', '#0e4429', '#006d32', '#26a641', '#39d353']
FRAME = {'light': '#d0d7de', 'dark': '#30363d'}
SCALE = 1.25                             # dancer size
TEMPO = 1.6                              # stretches every move; larger is calmer
PIVOT = -21.5 * SCALE                    # body centre used for flips and headspins


# ---------------------------------------------------------------- data
def fetch_days(user):
    req = urllib.request.Request(f'https://github.com/users/{user}/contributions',
                                 headers={'User-Agent': 'dance-graph'})
    html = urllib.request.urlopen(req, timeout=30).read().decode()
    days = {}
    for td in re.findall(r'<td[^>]*ContributionCalendar-day[^>]*>', html):
        d = re.search(r'data-date="([\d-]+)"', td)
        lv = re.search(r'data-level="(\d)"', td)
        if d and lv:
            days[d.group(1)] = int(lv.group(1))
    if not days:
        raise SystemExit('No contribution data found; the page format may have changed.')
    return days


def group_weeks(days):
    weeks, cur = [], []
    for ds in sorted(days):
        dt = date.fromisoformat(ds)
        wd = (dt.weekday() + 1) % 7          # Sunday = 0
        if wd == 0 and cur:
            weeks.append(cur)
            cur = []
        cur.append((dt, wd, days[ds]))
    if cur:
        weeks.append(cur)
    return weeks


def tour(cells):
    """Nearest-neighbour route over the green cells, starting at the leftmost."""
    left = sorted(cells)
    route, rest = [left[0]], set(left[1:])
    while rest:
        cx, cy = route[-1][0], route[-1][1]
        nxt = min(rest, key=lambda c: (c[0] - cx) ** 2 + (c[1] - cy) ** 2)
        route.append(nxt)
        rest.remove(nxt)
    return route


# ---------------------------------------------------------------- choreography
# pose = arm L, arm R, leg L, leg R (degrees; 0 hangs straight down)
POSES = {
    'stand':   (15, -15, 4, -4),
    'stompL':  (150, -35, 38, -4),
    'stompR':  (35, -150, 4, -38),
    'crouch':  (70, -70, 28, -28),
    'tuck':    (130, -130, 70, -70),
    'reach':   (160, -160, 10, -10),
    'rockA':   (110, -25, 22, -6),
    'rockB':   (25, -110, 6, -22),
    'spin':    (90, -90, 40, -40),
    'freeze':  (15, -75, 80, -15),
}


class Timeline:
    def __init__(self):
        self.keys = []      # (t, x, y, rot, sx, pose)
        self.hits = []      # (t, cell)
        self.t = 0.0

    def key(self, dt, x, y, rot, sx, pose):
        self.t += dt * TEMPO
        self.keys.append((self.t, x, y, rot, sx, POSES[pose]))

    @property
    def last(self):
        return self.keys[-1]


def choreograph(route, pos):
    tl = Timeline()
    x0, y0 = pos(route[0])
    tl.keys.append((0.0, x0, y0, 0, 1, POSES['stand']))
    rot = 0
    moves = ['double', 'rock', 'headspin', 'double', 'freeze', 'rock']
    stops = route + [route[0]]
    for i, cell in enumerate(stops):
        x, y = pos(cell)
        if i:  # travel from the previous cell
            px, py = tl.last[1], tl.last[2]
            dist = math.hypot(x - px, y - py)
            if dist > 3 * PITCH:     # big flip jump across the floor
                air = min(.32 + dist / 900, .7)
                h = min(26 + dist / 9, 58)
                tl.key(.12, px, py, rot, 1, 'crouch')
                tl.key(air / 2, (px + x) / 2, min(py, y) - h, rot + 180, 1, 'tuck')
                rot += 360
                tl.key(air / 2, x, y, rot, 1, 'reach' if dist > 12 * PITCH else 'crouch')
            elif dist > 0:           # quick hop
                tl.key(.09, px, py, rot, 1, 'crouch')
                tl.key(.11, (px + x) / 2, min(py, y) - 14, rot, 1, 'tuck')
                tl.key(.11, x, y, rot, 1, 'crouch')
            tl.hits.append((tl.t, cell))
        if i == len(stops) - 1:
            tl.key(.15, x, y, rot, 1, 'stand')
            break
        move = moves[i % len(moves)]
        if move == 'double':
            for side in ('stompL', 'stompR', 'stompL', 'stompR'):
                tl.key(.09, x, y - 6, rot, 1, side)
                tl.key(.09, x, y, rot, 1, 'stand')
                tl.hits.append((tl.t, cell))
        elif move == 'rock':
            for side in ('rockA', 'rockB', 'rockA', 'rockB'):
                tl.key(.16, x + (3 if side == 'rockA' else -3), y, rot, 1, side)
                tl.hits.append((tl.t, cell))
        elif move == 'headspin':
            tl.key(.18, x, y, rot + 180, 1, 'spin')
            tl.hits.append((tl.t, cell))
            for k in range(6):
                tl.key(.11, x, y, rot + 180, -1 if k % 2 == 0 else 1, 'spin')
                if k % 2:
                    tl.hits.append((tl.t, cell))
            tl.key(.2, x, y, rot + 360, 1, 'crouch')
            rot += 360
            tl.key(.1, x, y, rot, 1, 'stand')
        elif move == 'freeze':
            tl.key(.16, x, y, rot + 160, 1, 'freeze')
            tl.hits.append((tl.t, cell))
            tl.key(.5, x, y, rot + 160, 1, 'freeze')
            tl.key(.18, x, y, rot + 360, 1, 'crouch')
            rot += 360
            tl.key(.1, x, y, rot, 1, 'stand')
            tl.hits.append((tl.t, cell))
    return tl


# ---------------------------------------------------------------- drawing
def kt(ts, total):
    return ';'.join(f'{min(t / total, 1):.5f}' for t in ts)


def anim_rotate(vals, pivot, ts, total):
    v = ';'.join(f'{a:.1f} {pivot[0]} {pivot[1]}' for a in vals)
    return (f'<animateTransform attributeName="transform" type="rotate" values="{v}" keyTimes="{kt(ts, total)}" '
            f'dur="{total:.2f}s" repeatCount="indefinite"/>')


def dancer(tl, total):
    ts = [k[0] for k in tl.keys]
    trans = ';'.join(f'{k[1]:.1f} {k[2]:.1f}' for k in tl.keys)
    sx = ';'.join(f'{k[4]} 1' for k in tl.keys)
    rot = anim_rotate([k[3] for k in tl.keys], (0, PIVOT), ts, total)
    def limb(idx, pivot, body):
        return f'<g>{anim_rotate([k[5][idx] for k in tl.keys], pivot, ts, total)}{body}</g>'
    o = 'stroke="#0b0e14" stroke-width=".8" stroke-linejoin="round"'
    shoe = lambda x: f'<path d="M{x-4.6} 0 h9.2 a2 2 0 0 0 0-3.6 h-9.2 z" fill="#ffffff" {o}/><path d="M{x-4.6} -.6 h9.2" stroke="#ff2e4d" stroke-width="1"/>'
    leg = lambda s: (f'<path d="M{s*3.2} -16 L{s*4.4} -3" stroke="#2b2f3a" stroke-width="7" stroke-linecap="round"/>'
                     f'<path d="M{s*3.2} -16 L{s*4.4} -3" stroke="#3a4050" stroke-width="5" stroke-linecap="round"/>'
                     + shoe(s * 4.4))
    arm = lambda s: (f'<path d="M{s*7} -29 L{s*8} -17" stroke="#ff2e4d" stroke-width="5" stroke-linecap="round"/>'
                     f'<circle cx="{s*8}" cy="-16" r="2.2" fill="#f1c7a8"/>')
    figure = (
        limb(2, (-3.2, -16), leg(-1)) + limb(3, (3.2, -16), leg(1))
        + f'<path d="M-8.5 -31 Q0 -33.5 8.5 -31 L9.5 -14.5 Q0 -12.5 -9.5 -14.5 Z" fill="#ff2e4d" {o}/>'
        + '<path d="M-9.3 -17 Q0 -15 9.3 -17" stroke="#0b0e14" stroke-width="1.6" fill="none"/>'
        + '<path d="M-3 -30 Q0 -24 3 -30" stroke="#ffd84d" stroke-width="1.2" fill="none"/>'
        + '<text x="0" y="-19.5" font-size="5.5" font-weight="900" fill="#ffffff" text-anchor="middle" letter-spacing=".3">AJ</text>'
        + limb(0, (-7, -29), arm(-1)) + limb(1, (7, -29), arm(1))
        + f'<circle cx="0" cy="-37" r="5.6" fill="#f1c7a8" {o}/>'
        + '<path d="M-5.9 -38 Q0 -46 5.9 -38 Z" fill="#111317"/>'
        + '<path d="M5.4 -39.5 L10 -38.4" stroke="#111317" stroke-width="2.4" stroke-linecap="round"/>'
        + '<rect x="-5" y="-38.2" width="10" height="2.6" rx="1.2" fill="#0b0e14"/>'
        + '<path d="M-4.4 -37.6 h3.2" stroke="#7af7ff" stroke-width=".7"/>'
    )
    return (f'<g><animateTransform attributeName="transform" type="translate" values="{trans}" keyTimes="{kt(ts, total)}" '
            f'dur="{total:.2f}s" repeatCount="indefinite"/>'
            f'<ellipse cx="0" cy="1" rx="11" ry="2.4" fill="{NEON}" opacity=".25" filter="url(#glow)"/>'
            f'<g>{rot}<g><animateTransform attributeName="transform" type="scale" values="{sx}" keyTimes="{kt(ts, total)}" '
            f'dur="{total:.2f}s" repeatCount="indefinite"/><g transform="scale({SCALE})">{figure}</g></g></g></g>')


def flash_track(times, total, base):
    """(t, value) frames: rise to 1 at each hit, fall back to base."""
    fr = [(0.0, base)]
    for t in sorted(times):
        fr += [(t - .001, base), (t, 1.0), (t + .35, base)]
    fr.append((total, base))
    out = []
    for t, v in sorted(fr):
        t = min(max(t, 0.0), total)
        if out and t <= out[-1][0] + 1e-4:
            t = out[-1][0] + 2e-4
        if t <= total:
            out.append((t, v))
    out[-1] = (total, out[-1][1])
    return out


def rails(w, h):
    """Red neon handrails on both sides of the stage."""
    def rail(x0, d):
        return (f'<path d="M{x0} {h-8} V{TOP-6} Q{x0} {TOP-30} {x0 + d*22} {TOP-30} H{x0 + d*34}" fill="none" '
                f'stroke="#ff2e4d" stroke-width="5" stroke-linecap="round" filter="url(#glow)" opacity=".95"/>'
                f'<path d="M{x0} {h-8} V{TOP-6} Q{x0} {TOP-30} {x0 + d*22} {TOP-30} H{x0 + d*34}" fill="none" '
                f'stroke="#ffd0d8" stroke-width="1.2" stroke-linecap="round" opacity=".8"/>')
    return rail(18, 1) + rail(w - 18, -1)


LANES = [(-90, '#ff4fd8'), (180, '#7af7ff'), (0, '#ffd84d'), (90, '#39ff14')]   # left, down, up, right
CHEVRON = 'M0 -7 L7 0 L3.6 0 L3.6 6.5 L-3.6 6.5 L-3.6 0 L-7 0 Z'


def note_screen(w, hits, total):
    """Arcade screen: notes rise to the judgment arrows and hit exactly when the dancer lands."""
    sw, sh = 236, 94
    sx, sy = (w - sw) / 2, 8
    lane_x = [sx + 48 + k * 47 for k in range(4)]
    target, start = sy + 20, sy + sh + 8
    out = [f'<rect x="{sx}" y="{sy}" width="{sw}" height="{sh}" rx="8" fill="#05060c" stroke="#7af7ff" stroke-opacity=".35"/>',
           f'<clipPath id="scr"><rect x="{sx}" y="{sy}" width="{sw}" height="{sh}" rx="8"/></clipPath>',
           f'<g clip-path="url(#scr)">']
    for k, x in enumerate(lane_x):
        out.append(f'<rect x="{x-14}" y="{sy}" width="28" height="{sh}" fill="{LANES[k][1]}" opacity=".05"/>')
    # judgment arrows (receptors) pulse on every hit in their lane
    lane_hits = {k: [] for k in range(4)}
    for i, (t, _) in enumerate(hits):
        lane_hits[(i * 3 + i // 4) % 4].append(t)
    for k, x in enumerate(lane_x):
        ang, col = LANES[k]
        ts = lane_hits[k]
        fr = flash_track(ts, total, .35) if ts else [(0, .35), (total, .35)]
        K = ';'.join(f'{t/total:.5f}' for t, _ in fr)
        V = ';'.join(f'{v:.2f}' for _, v in fr)
        out.append(f'<g transform="translate({x} {target}) rotate({ang})"><path d="{CHEVRON}" transform="scale(1.35)" fill="none" stroke="{col}" stroke-width="1.2" opacity=".35">'
                   f'<animate attributeName="opacity" values="{V}" keyTimes="{K}" dur="{total:.2f}s" repeatCount="indefinite"/></path></g>')
    # rising notes
    for i, (t, _) in enumerate(hits):
        k = (i * 3 + i // 4) % 4
        ang, col = LANES[k]
        t0 = t - SCROLL
        if t0 < 0:
            t0 += total; t += total   # wraps around the loop start
        a, b = t0 / total, t / total
        if b <= 1:
            kts, vals, op = f'0;{a:.5f};{b:.5f};{min(b + .0002, 1):.5f};1', f'0 {start};0 {start};0 {target};0 {start};0 {start}', f'0;1;1;0;0'
        else:  # note visible across the loop boundary
            b -= 1
            kts, vals, op = (f'0;{b:.5f};{min(b + .0002, a - .0001):.5f};{a:.5f};1',
                             f'0 {target - (target - start) * (1 - b * total / SCROLL):.1f};0 {target};0 {start};0 {start};0 {target - (target - start) * (1 - b * total / SCROLL):.1f}',
                             '1;1;0;1;1')
        out.append(f'<g><animateTransform attributeName="transform" type="translate" values="{vals}" keyTimes="{kts}" dur="{total:.2f}s" repeatCount="indefinite"/>'
                   f'<g transform="translate({lane_x[k]} 0) rotate({ang})"><path d="{CHEVRON}" transform="scale(1.35)" fill="{col}" stroke="#ffffff" stroke-width=".6" filter="url(#glow)" opacity="0">'
                   f'<animate attributeName="opacity" values="{op}" keyTimes="{kts}" calcMode="discrete" dur="{total:.2f}s" repeatCount="indefinite"/></path></g></g>')
    out.append('</g>')
    return ''.join(out)


def render(weeks, theme):
    n = len(weeks)
    w = SIDE + n * PITCH + SIDE - 6
    h = TOP + 7 * PITCH + BOTTOM
    pos = lambda c: (SIDE + c[0] * PITCH + CELL / 2, TOP + c[1] * PITCH + CELL / 2 + 3)
    green = [(i, wd, lv) for i, wk in enumerate(weeks) for (_, wd, lv) in wk if lv > 0]
    if not green:   # no contributions yet: dance on a few empty panels
        green = [(int(n * f), r, 0) for f, r in ((.2, 3), (.5, 1), (.8, 5))]
    tl = choreograph(tour(green), pos)
    total = tl.t
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
           f'font-family="-apple-system,BlinkMacSystemFont,\'Segoe UI\',Helvetica,Arial,sans-serif">',
           '<title>Contribution graph as an arcade dance stage: a dancer flips, spins and stomps on the days with contributions, which flash neon</title>',
           '<defs><filter id="glow" x="-150%" y="-150%" width="400%" height="400%"><feGaussianBlur stdDeviation="2.4" result="b"/>'
           '<feMerge><feMergeNode in="b"/><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
           '<linearGradient id="stage" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1b1036"/>'
           '<stop offset=".45" stop-color="#0d1020"/><stop offset="1" stop-color="#07090f"/></linearGradient>'
           '<linearGradient id="beam" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#7af7ff" stop-opacity=".22"/>'
           '<stop offset="1" stop-color="#7af7ff" stop-opacity="0"/></linearGradient></defs>',
           f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="14" fill="url(#stage)" stroke="{FRAME[theme]}"/>']
    # sweeping spotlights
    for k, (cx, c) in enumerate(((w * .3, '#7af7ff'), (w * .7, '#ff4fd8'))):
        out.append(f'<path d="M{cx} 0 L{cx-70} {h} L{cx+70} {h} Z" fill="{c}" opacity=".07">'
                   f'<animateTransform attributeName="transform" type="rotate" values="-18 {cx} 0;18 {cx} 0;-18 {cx} 0" '
                   f'dur="{6 + k*1.7:.1f}s" repeatCount="indefinite"/></path>')
    out.append(rails(w, h))
    # marquee
    out.append(f'<text x="{SIDE}" y="30" font-size="15" font-weight="900" font-style="italic" letter-spacing="2" fill="#ff2e4d" filter="url(#glow)">COMMIT STAGE</text>')
    out.append(f'<text x="{SIDE + 150}" y="30" font-size="10" font-weight="700" letter-spacing="1.5" fill="#7af7ff">♪ DAILY MIX</text>')
    # combo counter (one label per count, shown in its own time window)
    hits = sorted(tl.hits, key=lambda x: x[0])
    out.append(f'<text x="{w - SIDE}" y="21" font-size="9" font-weight="800" letter-spacing="2" fill="#ffd84d" text-anchor="end">COMBO</text>')
    for k, (t, _) in enumerate(hits):
        t1 = hits[k + 1][0] if k + 1 < len(hits) else total
        out.append(f'<text x="{w - SIDE}" y="40" font-size="20" font-weight="900" font-style="italic" fill="#ffffff" text-anchor="end" opacity="0">{k + 1}'
                   f'<animate attributeName="opacity" values="0;1;0" keyTimes="0;{t/total:.5f};{min(t1/total, 1):.5f}" calcMode="discrete" '
                   f'dur="{total:.2f}s" repeatCount="indefinite"/></text>')
    # labels
    for r, lab in ((1, 'Mon'), (3, 'Wed'), (5, 'Fri')):
        out.append(f'<text x="{SIDE-8}" y="{TOP + r*PITCH + 9}" font-size="9" fill="#8b93a7" text-anchor="end">{lab}</text>')
    last = None
    for i, wk in enumerate(weeks):
        d0 = wk[0][0]
        if d0.month != last and d0.day <= 7:
            out.append(f'<text x="{SIDE + i*PITCH}" y="{TOP + 7*PITCH + 16}" font-size="9" fill="#8b93a7">{d0.strftime("%b")}</text>')
            last = d0.month
    # floor panels
    for i, wk in enumerate(weeks):
        for (_, wd, lv) in wk:
            out.append(f'<rect x="{SIDE + i*PITCH}" y="{TOP + wd*PITCH}" width="{CELL}" height="{CELL}" rx="2" '
                       f'fill="{GREENS[lv]}" stroke="#7af7ff" stroke-opacity="{.06 if lv == 0 else .25}"/>')
    # neon flashes on green panels + judgments
    by_cell = {}
    for t, c in hits:
        by_cell.setdefault(c, []).append(t)
    for c, times in by_cell.items():
        if c[2] == 0:
            continue
        x, y = SIDE + c[0] * PITCH, TOP + c[1] * PITCH
        fr = flash_track(times, total, .1 + .05 * c[2])
        K = ';'.join(f'{t/total:.5f}' for t, _ in fr)
        V = ';'.join(f'{v:.2f}' for _, v in fr)
        out.append(f'<rect x="{x-1}" y="{y-1}" width="{CELL+2}" height="{CELL+2}" rx="2.5" fill="{NEON}" filter="url(#glow)" opacity="0">'
                   f'<animate attributeName="opacity" values="{V}" keyTimes="{K}" dur="{total:.2f}s" repeatCount="indefinite"/></rect>')
    words = ['PERFECT!', 'GREAT!', 'PERFECT!', 'COOL!']
    for k, (t, c) in enumerate(hits):
        if c[2] == 0 and k % 2:
            continue
        x, y = SIDE + c[0] * PITCH + CELL / 2, TOP + c[1] * PITCH
        a, b = t / total, min((t + .45) / total, 1)
        col = ['#ffd84d', '#7af7ff', '#ffd84d', '#ff4fd8'][k % 4]
        out.append(f'<circle cx="{x}" cy="{y + CELL/2}" r="4" fill="none" stroke="{NEON}" stroke-width="1.5" opacity="0">'
                   f'<animate attributeName="opacity" values="0;0;.9;0;0" keyTimes="0;{max(a-.0002,0):.5f};{a:.5f};{b:.5f};1" dur="{total:.2f}s" repeatCount="indefinite"/>'
                   f'<animate attributeName="r" values="4;4;5;16;16" keyTimes="0;{max(a-.0002,0):.5f};{a:.5f};{b:.5f};1" dur="{total:.2f}s" repeatCount="indefinite"/></circle>')
        if k % 3 == 0:
            out.append(f'<text x="{x}" y="{y - 52}" font-size="10" font-weight="900" font-style="italic" fill="{col}" text-anchor="middle" opacity="0">{words[k % 4]}'
                       f'<animate attributeName="opacity" values="0;0;1;0;0" keyTimes="0;{max(a-.0002,0):.5f};{a:.5f};{b:.5f};1" dur="{total:.2f}s" repeatCount="indefinite"/>'
                       f'<animateTransform attributeName="transform" type="translate" values="0 6;0 6;0 0;0 -6;0 -6" keyTimes="0;{max(a-.0002,0):.5f};{a:.5f};{b:.5f};1" dur="{total:.2f}s" repeatCount="indefinite"/></text>')
    out.append(note_screen(w, hits, total))
    out.append(dancer(tl, total))
    out.append('</svg>')
    return '\n'.join(out)


def main():
    user, out_dir = sys.argv[1], sys.argv[2]
    if '--from-json' in sys.argv:
        days = json.load(open(sys.argv[sys.argv.index('--from-json') + 1]))
    else:
        days = fetch_days(user)
    weeks = group_weeks(days)
    os.makedirs(out_dir, exist_ok=True)
    for theme, name in (('light', 'dance-graph.svg'), ('dark', 'dance-graph-dark.svg')):
        with open(os.path.join(out_dir, name), 'w') as f:
            f.write(render(weeks, theme))
    print(f'{len(weeks)} weeks, {sum(1 for v in days.values() if v)} green days written to {out_dir}')


if __name__ == '__main__':
    main()
