"""图库占位素材生成器：生成封面与照片 SVG，供演示数据使用。
   运行：python tools/make_placeholders.py  （在 blog 项目根目录执行）
   产物：home/static/img/cover-1..6.svg、photo-1..9.svg、favicon.svg
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMG_DIR = ROOT / 'home' / 'static' / 'img'

# 每个色板：(深色, 中间色, 亮色, 线条色)
PALETTES = [
    ('#1c4038', '#2f7365', '#d9e7de', '#e7c9a4'),
    ('#243b4d', '#39647d', '#dfe9ef', '#d8b789'),
    ('#4a3226', '#8a5a3b', '#f2e2d2', '#e9c79a'),
    ('#3a3f2c', '#6d7a4c', '#e9ecd9', '#dcc9a0'),
    ('#402c33', '#7a4a55', '#f0dfe2', '#e4c2a2'),
    ('#2d3238', '#556069', '#e6eaec', '#cfb183'),
]

COVERS = [
    ('cover-1', 0, 'beams'),
    ('cover-2', 1, 'arches'),
    ('cover-3', 2, 'sun'),
    ('cover-4', 3, 'grid'),
    ('cover-5', 4, 'waves'),
    ('cover-6', 5, 'blocks'),
]

PHOTOS = [
    ('photo-1', 0, 900, 1200, 'beams'),
    ('photo-2', 1, 1200, 900, 'arches'),
    ('photo-3', 2, 900, 1120, 'sun'),
    ('photo-4', 3, 1200, 860, 'grid'),
    ('photo-5', 4, 900, 1180, 'waves'),
    ('photo-6', 5, 1200, 900, 'blocks'),
    ('photo-7', 1, 900, 1080, 'sun'),
    ('photo-8', 3, 1200, 880, 'beams'),
    ('photo-9', 0, 900, 1150, 'arches'),
]


def svg(width, height, palette, motif, seed=1):
    deep, mid, light, line = palette
    w, h = width, height

    shapes = []
    if motif == 'beams':
        shapes.append(f'<path d="M0 {h*0.62} L{w} {h*0.18} L{w} {h*0.34} L0 {h*0.82} Z" fill="{light}" opacity=".18"/>')
        shapes.append(f'<circle cx="{w*0.72}" cy="{h*0.3}" r="{min(w, h)*0.18}" fill="{line}" opacity=".35"/>')
        shapes.append(f'<rect x="{w*0.1}" y="{h*0.6}" width="{w*0.55}" height="4" fill="{light}" opacity=".5"/>')
    elif motif == 'arches':
        shapes.append(f'<path d="M{w*0.12} {h} V{h*0.46} Q{w*0.12} {h*0.2} {w*0.38} {h*0.2} Q{w*0.64} {h*0.2} {w*0.64} {h*0.46} V{h} Z" fill="{light}" opacity=".16"/>')
        shapes.append(f'<path d="M{w*0.52} {h} V{h*0.56} Q{w*0.52} {h*0.34} {w*0.72} {h*0.34} Q{w*0.92} {h*0.34} {w*0.92} {h*0.56} V{h} Z" fill="{line}" opacity=".22"/>')
        shapes.append(f'<circle cx="{w*0.3}" cy="{h*0.22}" r="{min(w, h)*0.07}" fill="{line}" opacity=".4"/>')
    elif motif == 'sun':
        shapes.append(f'<circle cx="{w*0.66}" cy="{h*0.34}" r="{min(w, h)*0.2}" fill="{line}" opacity=".45"/>')
        shapes.append(f'<circle cx="{w*0.66}" cy="{h*0.34}" r="{min(w, h)*0.28}" fill="{light}" opacity=".12"/>')
        shapes.append(f'<path d="M0 {h*0.7} Q{w*0.35} {h*0.55} {w} {h*0.72} V{h} H0 Z" fill="{deep}" opacity=".35"/>')
    elif motif == 'grid':
        for i in range(6):
            x = w * (0.12 + i * 0.13)
            shapes.append(f'<rect x="{x}" y="{h*0.18}" width="{w*0.07}" height="{h*0.46}" fill="{light}" opacity="{0.06 + i*0.03:.2f}"/>')
        shapes.append(f'<rect x="0" y="{h*0.74}" width="{w}" height="3" fill="{line}" opacity=".5"/>')
    elif motif == 'waves':
        for i in range(4):
            y = h * (0.44 + i * 0.11)
            shapes.append(f'<path d="M0 {y} Q{w*0.25} {y - h*0.07} {w*0.5} {y} T{w} {y}" fill="none" stroke="{light}" stroke-width="{2 + i}" opacity="{0.5 - i*0.08:.2f}"/>')
        shapes.append(f'<circle cx="{w*0.22}" cy="{h*0.28}" r="{min(w, h)*0.12}" fill="{line}" opacity=".3"/>')
    else:  # blocks
        shapes.append(f'<rect x="{w*0.08}" y="{h*0.16}" width="{w*0.32}" height="{h*0.3}" fill="{light}" opacity=".14"/>')
        shapes.append(f'<rect x="{w*0.5}" y="{h*0.3}" width="{w*0.4}" height="{h*0.42}" fill="{line}" opacity=".18"/>')
        shapes.append(f'<rect x="{w*0.2}" y="{h*0.58}" width="{w*0.2}" height="{h*0.24}" fill="{mid}" opacity=".5"/>')

    body = '\n    '.join(shapes)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">
  <defs>
    <linearGradient id="bg{seed}" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{mid}"/>
      <stop offset="100%" stop-color="{deep}"/>
    </linearGradient>
    <radialGradient id="glow{seed}" cx="50%" cy="40%" r="60%">
      <stop offset="0%" stop-color="{light}" stop-opacity=".22"/>
      <stop offset="100%" stop-color="{light}" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <rect width="{w}" height="{h}" fill="url(#bg{seed})"/>
  <rect width="{w}" height="{h}" fill="url(#glow{seed})"/>
  {body}
  <rect x="{w*0.04}" y="{h*0.04}" width="{w*0.92}" height="{h*0.92}" fill="none" stroke="{light}" stroke-opacity=".12" stroke-width="2"/>
</svg>
'''.replace('{w}', str(w)).replace('{h}', str(h))


FAVICON = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">
  <defs>
    <linearGradient id="f" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#2a7a68"/>
      <stop offset="100%" stop-color="#164740"/>
    </linearGradient>
  </defs>
  <rect width="64" height="64" rx="16" fill="url(#f)"/>
  <text x="32" y="43" text-anchor="middle" font-family="Songti SC, serif" font-size="30" fill="#fff">匡</text>
</svg>
'''


def main():
    IMG_DIR.mkdir(parents=True, exist_ok=True)

    for index, (name, palette_idx, motif) in enumerate(COVERS, start=1):
        (IMG_DIR / f'{name}.svg').write_text(
            svg(1200, 760, PALETTES[palette_idx], motif, seed=index), encoding='utf-8'
        )

    for index, (name, palette_idx, width, height, motif) in enumerate(PHOTOS, start=20):
        (IMG_DIR / f'{name}.svg').write_text(
            svg(width, height, PALETTES[palette_idx], motif, seed=index), encoding='utf-8'
        )

    (IMG_DIR / 'favicon.svg').write_text(FAVICON, encoding='utf-8')

    print('生成完成：', len(COVERS) + len(PHOTOS) + 1, '个 SVG 文件 ->', IMG_DIR)


if __name__ == '__main__':
    main()
