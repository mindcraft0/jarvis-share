"""Jarvis Pad remote map (Claude for Alex, 2026-10-29): same 8BitDo Zero 2 drawing as button_map.svg, with what each
button does ON THE PAD: 📄 slides · 🧠 quiz · 🃏 Anki. Writes pad_button_map.svg + .png (headless Chrome screenshot).
Keep it in sync with gamepadLoop() in D:/Projects/study-pad/pad.html."""
import subprocess
from pathlib import Path

HERE = Path(__file__).parent
W, H, DX, DY = 1600, 820, 200, 110          # remote drawing shifted right/down from the old 1200x680 map

def remote():
    s = f'<g transform="translate({DX},{DY})">'
    s += '''
  <rect x="400" y="214" width="110" height="34" rx="14" fill="#c9c9c9" stroke="#888" stroke-width="2"/>
  <rect x="690" y="214" width="110" height="34" rx="14" fill="#c9c9c9" stroke="#888" stroke-width="2"/>
  <text x="455" y="237" text-anchor="middle" font-weight="700" font-size="18" fill="#444">L</text>
  <text x="745" y="237" text-anchor="middle" font-weight="700" font-size="18" fill="#444">R</text>
  <rect x="380" y="250" width="440" height="230" rx="70" fill="#f2c94c" stroke="#b8902a" stroke-width="3"/>
  <text x="600" y="455" text-anchor="middle" font-weight="800" font-size="20" fill="#6b5212">8BitDo</text>
  <g fill="#3a3a3a"><rect x="452" y="318" width="30" height="94" rx="5"/><rect x="420" y="350" width="94" height="30" rx="5"/></g>
  <g fill="#ddd" font-size="12" text-anchor="middle"><text x="467" y="336">▲</text><text x="467" y="406">▼</text><text x="432" y="370">◀</text><text x="502" y="370">▶</text></g>
  <rect x="555" y="300" width="36" height="14" rx="7" fill="#555"/><rect x="609" y="300" width="36" height="14" rx="7" fill="#555"/>
  <text x="573" y="332" text-anchor="middle" font-size="11" fill="#6b5212">SELECT</text><text x="627" y="332" text-anchor="middle" font-size="11" fill="#6b5212">START</text>
  <g font-weight="700" font-size="20" text-anchor="middle" fill="#fff">
    <circle cx="735" cy="318" r="20" fill="#d64545"/><text x="735" y="325">X</text>
    <circle cx="777" cy="360" r="20" fill="#d64545"/><text x="777" y="367">A</text>
    <circle cx="735" cy="402" r="20" fill="#d64545"/><text x="735" y="409">B</text>
    <circle cx="693" cy="360" r="20" fill="#d64545"/><text x="693" y="367">Y</text>
  </g></g>'''
    return s

# (button name, anchor point on the remote in OLD coordinates, side, box top y, lines)
LEFT, RIGHT = 20, W - 20 - 400
B = [                                       # each side ordered by the button's height on the remote, so lines don't cross
    ('L', (430, 226), 'L', 120, ['🧠 Quiz: lock in as “unsure” (3) / Next', '🃏 Anki: Bury card']),
    ('Select', (573, 300), 'L', 202, ['🎤 Talk to Jarvis, everywhere', 'press, talk, press again to send']),
    ('▲', (467, 320), 'L', 284, ['📄 🧠 🃏 Scroll up (hold to keep going)']),
    ('◀', (420, 365), 'L', 340, ['📄 Slides: previous page', '🃏 Anki: Zoom out']),
    ('▶', (512, 372), 'L', 422, ['📄 Slides: next page', '🧠 Quiz: Next (or “unsure”) · results: Next up', '🃏 Anki: Zoom in']),
    ('▼', (467, 410), 'L', 530, ['📄 🧠 🃏 Scroll down (hold to keep going)']),
    ('R', (770, 226), 'R', 120, ['🧠 Quiz: 🤷 I don’t know', '🃏 Anki: Undo']),
    ('Start', (627, 300), 'R', 202, ['🃏 Anki: Suspend card']),
    ('X', (735, 298), 'R', 258, ['🧠 Quiz: answer D', '🃏 Anki: Flip card, then Good']),
    ('A', (797, 360), 'R', 340, ['🧠 Quiz: answer A · results: ▶ Next up', '🃏 Anki: More Time (P)']),
    ('Y', (680, 378), 'R', 422, ['🧠 Quiz: answer C', '🃏 Anki: 🚩 Flag card (red)']),
    ('B', (735, 422), 'R', 504, ['🧠 Quiz: answer B', '🃏 Anki: Again']),
]

def esc(t): return t.replace('&', '&amp;').replace('<', '&lt;')

parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Segoe UI, Segoe UI Emoji, Arial, sans-serif">',
         f'<rect width="{W}" height="{H}" fill="#6f8fd6"/>',
         '<text x="40" y="66" font-family="Consolas, \'Courier New\', monospace" font-weight="700" font-size="42" fill="#fff8d6" letter-spacing="2">JARVIS PAD REMOTE - BUTTON MAPPING</text>',
         '<text x="42" y="100" font-size="20" fill="#eef2ff">8BitDo Zero 2 on the iPad · 📄 = slides · 🧠 = quiz open in the side panel · 🃏 = Anki open on the pad</text>',
         remote()]
lines, boxes = [], []
for name, (ax, ay), side, top, txt in B:
    h = 16 + 26 * len(txt)
    x = LEFT if side == 'L' else RIGHT
    ex = x + 400 if side == 'L' else x
    ey = top + h / 2
    px, py = ax + DX, ay + DY
    lines.append(f'<polyline points="{px},{py} {ex + (40 if side == "L" else -40)},{ey} {ex},{ey}"/>')
    boxes.append(f'<rect x="{x}" y="{top}" width="400" height="{h}" rx="6" fill="#2b2f3a"/>')
    boxes.append(f'<text x="{x + 14}" y="{top + 31}" font-size="22" font-weight="800" fill="#ffd166">{esc(name)}</text>')
    tx = x + (88 if len(name) > 2 else 52)
    for i, t in enumerate(txt):
        boxes.append(f'<text x="{tx}" y="{top + 30 + 26 * i}" font-size="18" fill="#fff">{esc(t)}</text>')
parts.append('<g stroke="#fff8d6" stroke-width="2.5" fill="none">' + ''.join(lines) + '</g>')
parts += boxes
foot = [
    '🧠 Quiz: press the SAME letter again = lock it in as “sure” (5) · ⚡ Skim mode: one press answers and moves on',
    '🃏 Anki buttons work the same as at the desk · Zoom only goes OUT? Remote is in Switch mode: turn it off, then on holding X + power',
]
for i, t in enumerate(foot):
    parts.append(f'<text x="{W / 2}" y="{H - 62 + 30 * i}" text-anchor="middle" font-size="18" fill="#eef2ff">{esc(t)}</text>')
parts.append('</svg>')
svg = HERE / 'pad_button_map.svg'; svg.write_text('\n'.join(parts), encoding='utf-8')

html = HERE / '_pad_button_map.html'
html.write_text(f'<!doctype html><meta charset="utf-8"><style>html,body{{margin:0}}</style>{svg.read_text(encoding="utf-8")}', encoding='utf-8')
chrome = next(p for p in [r'C:\Program Files\Google\Chrome\Application\chrome.exe', r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe',
                          r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'] if Path(p).exists())
png = HERE / 'pad_button_map.png'
subprocess.run([chrome, '--headless=new', '--disable-gpu', '--hide-scrollbars', f'--window-size={W},{H}', f'--screenshot={png}', html.as_uri()],
               check=True, capture_output=True, timeout=60)
html.unlink()
print(png, png.stat().st_size)
