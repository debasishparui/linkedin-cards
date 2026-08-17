"""Nimbaris LinkedIn card generator.

JSON spec in, SVG out. Geometry is locked in the layout functions;
only the strings change between posts.
"""
import base64
import json
import os
import sys
from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(HERE, "fonts")   # bundled faces: woff2 + ttf


def _bootstrap_fonts():
    """Register the bundled faces with fontconfig so cairosvg can rasterise.
    Idempotent; safe to call on every run."""
    import shutil
    import subprocess
    dest = os.path.expanduser("~/.fonts")
    os.makedirs(dest, exist_ok=True)
    changed = False
    for fname in os.listdir(FONT_DIR):
        if not fname.endswith(".ttf"):
            continue
        target = os.path.join(dest, fname)
        if not os.path.exists(target):
            shutil.copy(os.path.join(FONT_DIR, fname), target)
            changed = True
    if changed:
        subprocess.run(["fc-cache", "-f"], capture_output=True)


_bootstrap_fonts()


# ---------------------------------------------------------------- palette
CREAM = "#faf7f2"
INK = "#1c1712"
NAVY = "#032d60"
INDIGO = "#3d35a8"
MUTED = "#6b6257"

# ---------------------------------------------------------------- canvas
W, H = 1080, 1350
M = 90                      # margin
CW = W - 2 * M              # content width = 900

# ---------------------------------------------------------------- metrics
_metrics = {}


FACE = {300: "Fraunces400", 301: "FrauncesIt400"}  # 300=display roman, 301=display italic


def _font_path(fname):
    return os.path.join(FONT_DIR, f"{fname}.ttf")


def _load(weight):
    if weight not in _metrics:
        if weight in FACE:                       # display faces, beside cards.py
            path = _font_path(FACE[weight])
        else:                                    # Inter, derived into the cache
            path = _font_path(f"Inter-{weight}")
        f = TTFont(path)
        cmap = f.getBestCmap()
        hmtx = f["hmtx"]
        upem = f["head"].unitsPerEm
        _metrics[weight] = (cmap, hmtx, upem, f.getGlyphOrder())
    return _metrics[weight]


def smarten(s):
    """Typographic quotes and dashes. The difference between 'designed'
    and 'generated' is mostly this."""
    out, prev = [], ""
    for ch in s:
        if ch == "'":
            out.append("\u2019" if prev.isalnum() else "\u2018")
        elif ch == '"':
            out.append("\u201d" if prev.isalnum() else "\u201c")
        else:
            out.append(ch)
        prev = ch
    s = "".join(out)
    return s.replace("--", "\u2014").replace(" - ", " \u2013 ")


def balanced_wrap(text, size, weight, max_width, letter_spacing=0.0):
    """Wrap, then tighten the measure so the last line isn't a widow.
    Finds the narrowest width giving the same line count."""
    base = wrap(text, size, weight, max_width, letter_spacing)
    if len(base) < 2:
        return base
    lo, hi = 1, max_width
    while hi - lo > 4:
        mid = (lo + hi) / 2
        if len(wrap(text, size, weight, mid, letter_spacing)) <= len(base):
            hi = mid
        else:
            lo = mid
    return wrap(text, size, weight, hi, letter_spacing)


def measure(text, size, weight=400, letter_spacing=0.0):
    """Advance width in px for a string at a given size/weight."""
    cmap, hmtx, upem, order = _load(weight)
    total = 0
    for ch in text:
        gname = cmap.get(ord(ch))
        if gname is None:
            gname = cmap.get(ord(" "))
        total += hmtx[gname][0]
    return total * size / upem + letter_spacing * max(len(text) - 1, 0)


def wrap(text, size, weight, max_width, letter_spacing=0.0):
    """Greedy wrap using real glyph metrics."""
    words, lines, cur = text.split(), [], ""
    for word in words:
        trial = f"{cur} {word}".strip()
        if measure(trial, size, weight, letter_spacing) <= max_width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


FLOOR = 27          # 2% of canvas height: the mobile legibility limit
WARNINGS = []


def fit(text, size, weight, max_width, letter_spacing=0.0, floor=FLOOR,
        where="text"):
    """Shrink size until the string fits. Warns if it hits the floor."""
    s = size
    while s > floor and measure(text, s, weight, letter_spacing) > max_width:
        s -= 1
    if measure(text, s, weight, letter_spacing) > max_width:
        WARNINGS.append(
            f"{where}: {len(text)} chars will not fit at the {floor}px "
            f"legibility floor - shorten to about "
            f"{int(len(text) * max_width / measure(text, s, weight, letter_spacing))} chars: "
            f'"{text[:50]}..."')
    return s


# ---------------------------------------------------------------- fonts
def font_face_block():
    faces = []
    for name, style in (("Fraunces400", "normal"), ("FrauncesIt400", "italic")):
        with open(_font_path(name), "rb") as fh:
            b64 = base64.b64encode(fh.read()).decode("ascii")
        faces.append(
            f"@font-face{{font-family:'{name}';font-style:{style};"
            f"font-weight:300;font-display:block;"
            f"src:url(data:font/woff2;base64,{b64}) format('woff2');}}")
    for weight in (400, 600, 700):
        path = os.path.join(FONT_DIR, f"Inter-{weight}.woff2")
        with open(path, "rb") as fh:
            b64 = base64.b64encode(fh.read()).decode("ascii")
        faces.append(
            "@font-face{font-family:'Inter';font-style:normal;"
            f"font-weight:{weight};font-display:block;"
            f"src:url(data:font/woff2;base64,{b64}) format('woff2');}}"
        )
    return "\n".join(faces)


def esc(s):
    s = smarten(s)
    return (s.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;"))


def headline_svg(x, y, line, size, italic_word=None):
    """Fraunces 300 headline. Optionally one word in italic indigo."""
    if not italic_word or italic_word not in line:
        return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="300" '
                f'style="font-family:Fraunces400" fill="{INK}" letter-spacing="-1">'
                f'{esc(line)}</text>')
    before, _, after = line.partition(italic_word)
    parts = [f'<text x="{x}" y="{y}" font-size="{size}" font-weight="300" '
             f'style="font-family:Fraunces400" fill="{INK}" letter-spacing="-1">']
    if before:
        parts.append(f'<tspan>{esc(before)}</tspan>')
    parts.append(f'<tspan style="font-family:FrauncesIt400" fill="{INDIGO}">'
                 f'{esc(italic_word)}</tspan>')
    if after:
        parts.append(f'<tspan>{esc(after)}</tspan>')
    parts.append('</text>')
    return "".join(parts)


def txt(x, y, s, size, weight=400, fill=INK, ls=0, anchor="start"):
    a = f' text-anchor="{anchor}"' if anchor != "start" else ""
    l = f' letter-spacing="{ls}"' if ls else ""
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}"{l}{a}>{esc(s)}</text>')


def page_mark(spec):
    if not spec.get("total"):
        return ""
    label = f'{spec["index"]:02d} / {spec["total"]:02d}'
    return txt(M + CW, 126, label, 22, 600, MUTED, ls=3, anchor="end")


def shell(body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
        f'width="{W}" height="{H}">\n<defs><style>\n{font_face_block()}\n'
        f"text{{font-family:'Inter',system-ui,sans-serif;}}\n</style></defs>\n"
        f'<rect width="{W}" height="{H}" fill="{CREAM}"/>\n{body}\n</svg>\n'
    )


def header(spec, headline_size=72, lh=84, top=250, max_lines=2):
    """Eyebrow + headline + rule. Returns (svg, y_of_rule)."""
    out = [txt(M, 126, spec["eyebrow"].upper(), 22, 600, MUTED, ls=5)]
    size, lines = headline_size, None
    while size > 40:
        lines = balanced_wrap(spec["headline"], size, 300, CW, -1)
        if len(lines) <= max_lines:
            break
        size -= 4
        lh = int(size * 1.17)
    if len(lines) > max_lines:
        WARNINGS.append(
            f"headline: needs {len(lines)} lines, layout budgets "
            f"{max_lines} - shorten it: \"{spec['headline']}\"")
    y = top
    for line in lines:
        out.append(headline_svg(M, y, line, size,
                                spec.get("italic_word")))
        y += lh
    rule_y = y - lh + 60
    out.append(f'<line x1="{M}" y1="{rule_y}" x2="{M+CW}" y2="{rule_y}" '
               f'stroke="{NAVY}" stroke-width="2"/>')
    return "\n".join(out), rule_y


SIGNATURE = "Debasish Parui \u00b7 in/debasishparui"


def attribution(text):
    """Source credit for curation cards. Sits above the bar, same slot as the
    signature — the two never co-occur (curation cards are single, and the
    signature is carousel-final-slide only)."""
    label = f"Source: {text}"
    size = fit(label, 20, 400, CW, where="source attribution")
    return txt(M, 1108, label, size, 400, MUTED)


def signature():
    """Attribution for slides that may travel alone. Sits above the bar so
    the bar remains the last word."""
    return txt(M, 1108, SIGNATURE, 20, 400, MUTED)


def bottom_bar(text):
    size = fit(text, 34, 600, CW - 80, where="bottom bar")
    return (f'<rect x="{M}" y="1140" width="{CW}" height="110" fill="{NAVY}"/>\n'
            + txt(M + CW / 2, 1206, text, size, 600, CREAM, anchor="middle"))


# ---------------------------------------------------------------- layouts
def layout_sequence(spec):
    head, rule_y = header(spec, max_lines=2)
    out = [head]
    steps = spec["steps"]
    if sum(1 for x in steps if x.get("accent")) > 1:
        WARNINGS.append("accent: more than one step flagged - the palette allows exactly one")
    n = len(steps)
    first, gap = 575, 132
    last = first + gap * (n - 1)
    out.append(f'<line x1="{M+30}" y1="{first}" x2="{M+30}" y2="{last}" '
               f'stroke="{NAVY}" stroke-width="2"/>')
    for i, st in enumerate(steps):
        cy = first + gap * i
        accent = st.get("accent", False)
        out.append(f'<circle cx="{M+30}" cy="{cy}" r="30" fill="{NAVY}"/>')
        out.append(txt(M + 30, cy + 12, str(i + 1), 28, 700, CREAM,
                       anchor="middle"))
        lsize = fit(st["label"].upper(), 34, 700, CW - 106, 1.5)
        out.append(txt(M + 96, cy - 7, st["label"].upper(), lsize, 700, NAVY,
                       ls=1.5))
        if st.get("desc"):
            dx = M + 119 if accent else M + 96
            dsize = fit(st["desc"], 28, 400, M + CW - dx)
            if accent:
                out.append(f'<rect x="{M+96}" y="{cy+9}" width="5" height="34" '
                           f'fill="{INDIGO}"/>')
            out.append(txt(dx, cy + 35, st["desc"], dsize, 400,
                           INDIGO if accent else MUTED))
    out.append(bottom_bar(spec["bar"]))
    return shell("\n".join(out))


def layout_stat(spec):
    head, rule_y = header(spec, headline_size=64, lh=76, top=236, max_lines=2)
    out = [head]
    fig = spec["figure"]
    fsize = fit(fig, 260, 300, 560, -4)
    fw = measure(fig, fsize, 300, -4)
    cap = fsize * 0.73                       # visual height of the digits

    # pre-wrap everything so the block height is known before placing it
    unit_lines = balanced_wrap(spec["figure_label"], 30, 600, CW - fw - 60)
    support_lines = []
    for line in spec.get("support", []):
        support_lines.extend(wrap(line, 28, 400, CW))

    block_h = cap + (90 + 40 * (len(support_lines) - 1) if support_lines else 0)
    band_top, band_bottom = rule_y, 1140
    fig_y = band_top + (band_bottom - band_top - block_h) / 2 + cap

    out.append(f'<text x="{M}" y="{fig_y}" font-size="{fsize}" '
           f'font-weight="300" style="font-family:Fraunces400" fill="{NAVY}" '
           f'letter-spacing="-4">{esc(fig)}</text>')

    uy = fig_y - 30 * (len(unit_lines) - 1) - 34
    for line in unit_lines:
        out.append(txt(M + fw + 40, uy, line, 30, 600, INDIGO))
        uy += 38

    y = fig_y + 90
    for wl in support_lines:
        out.append(txt(M, y, wl, 28, 400, MUTED))
        y += 40

    out.append(bottom_bar(spec["bar"]))
    return shell("\n".join(out))


def layout_statement(spec):
    out = [txt(M, 126, spec["eyebrow"].upper(), 22, 600, MUTED, ls=5)]
    # measured in Fraunces 400 (weight slot 300), balanced, 3-line budget
    size, lh, lines = 96, 112, None
    while size > 60:
        lines = balanced_wrap(spec["headline"], size, 300, CW, -2)
        if len(lines) <= 3:
            break
        size -= 6
        lh = int(size * 1.17)
    if len(lines) > 3:
        WARNINGS.append(
            f"headline: needs {len(lines)} lines at minimum size, layout "
            f"budgets 3 - shorten it")
    sub_lines = balanced_wrap(spec.get("sub", ""), 32, 400, CW - 160)

    head_h = lh * len(lines)
    sub_h = 46 * len(sub_lines)
    block_h = head_h + 70 + sub_h + 46          # + accent mark
    band_top = 200
    band_bottom = 1140 if spec.get("bar") else H - 120
    if spec.get("source"):
        band_bottom -= 60          # reserve the attribution slot at y=1108
    y = band_top + (band_bottom - band_top - block_h) / 2 + 70

    for line in lines:
        out.append(headline_svg(M, y, line, size, spec.get("italic_word")))
        y += lh
    y += 12
    out.append(f'<rect x="{M}" y="{y}" width="120" height="6" fill="{INDIGO}"/>')
    y += 58
    for line in sub_lines:
        out.append(txt(M, y, line, 32, 400, MUTED))
        y += 46
    if spec.get("source") and y - 46 > 1060:
        WARNINGS.append(
            f"sub: {len(sub_lines)} lines runs into the source attribution - "
            f"cut roughly {int((y - 46 - 1060) / 46 * 9)} words")
    if spec.get("bar"):
        out.append(bottom_bar(spec["bar"]))
    return shell("\n".join(out))


def layout_binary(spec):
    head, rule_y = header(spec, headline_size=64, lh=76, top=236, max_lines=2)
    out = [head]
    colw = (CW - 60) / 2
    # measure the tallest column so the pair can be centred in the band
    tallest = 0
    for side in spec["sides"]:
        h = 120
        for point in side["points"]:
            h += 36 * len(wrap(point, 26, 400, colw - 24)) + 14
        tallest = max(tallest, h)
    top = rule_y + (1140 - rule_y - tallest) / 2
    for i, side in enumerate(spec["sides"]):
        x = M + i * (colw + 60)
        fill = NAVY if i == 0 else INDIGO
        out.append(f'<rect x="{x}" y="{top}" width="{colw}" height="8" '
                   f'fill="{fill}"/>')
        ls_ = fit(side["label"].upper(), 32, 700, colw, 1.2)
        out.append(txt(x, top + 66, side["label"].upper(), ls_, 700, fill,
                       ls=1.2))
        y = top + 120
        for point in side["points"]:
            for wl in wrap(point, 26, 400, colw - 24):
                out.append(txt(x + 24, y, wl, 26, 400, MUTED))
                y += 36
            y += 14
    out.append(bottom_bar(spec["bar"]))
    return shell("\n".join(out))


LAYOUTS = {"sequence": layout_sequence, "stat": layout_stat,
           "statement": layout_statement, "binary": layout_binary}


def render(spec):
    svg = LAYOUTS[spec["layout"]](spec)
    extras = page_mark(spec)
    if spec.get("source"):
        extras += "\n" + attribution(spec["source"])
    elif spec.get("footer"):
        extras += "\n" + signature()
    if extras:
        svg = svg.replace("</svg>", extras + "\n</svg>")
    return svg


def render_carousel(spec, stem):
    """Render N cards and merge them into one LinkedIn-ready PDF."""
    import cairosvg
    from pypdf import PdfWriter
    slides, writer = spec["slides"], PdfWriter()
    paths = []
    for i, slide in enumerate(slides, 1):
        slide["index"], slide["total"] = i, len(slides)
        slide["footer"] = (i == len(slides))   # last slide only
        svg_path = f"{stem}-{i:02d}.svg"
        with open(svg_path, "w") as fh:
            fh.write(render(slide))
        pdf_path = f"{stem}-{i:02d}.pdf"
        cairosvg.svg2pdf(url=svg_path, write_to=pdf_path,
                         output_width=W, output_height=H)
        writer.append(pdf_path)
        paths.append(svg_path)
    out_pdf = f"{stem}.pdf"
    with open(out_pdf, "wb") as fh:
        writer.write(fh)
    return out_pdf, paths


if __name__ == "__main__":
    spec = json.load(open(sys.argv[1]))
    out = sys.argv[2]
    if spec.get("layout") == "carousel":
        pdf, paths = render_carousel(spec, out.rsplit(".", 1)[0])
        print(f"wrote {pdf} ({len(paths)} slides, "
              f"{os.path.getsize(pdf)//1024} KB)")
        for w in WARNINGS:
            print(f"  WARNING  {w}", file=sys.stderr)
        sys.exit(1 if WARNINGS else 0)
    with open(out, "w") as fh:
        fh.write(render(spec))
    print(f"wrote {out} ({os.path.getsize(out)//1024} KB)")
    for w in WARNINGS:
        print(f"  WARNING  {w}", file=sys.stderr)
    if WARNINGS:
        sys.exit(1)
