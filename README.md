# linkedin-cards

Deterministic LinkedIn card generator. JSON in, SVG or PDF out.

Geometry, colour and typography are locked in code. The JSON supplies strings
only. There is no way to nudge a margin or a font size from the spec, which is
the point — the same input produces the same output every week.

## Install

```bash
pip install cairosvg pypdf fonttools brotli
```

Fonts are bundled in `fonts/` and registered with fontconfig automatically on
first run. Nothing else to install.

## Run

```bash
# single card
python3 cards.py post.json out.svg
python3 -c "import cairosvg; cairosvg.svg2png(url='out.svg', \
  write_to='out.png', output_width=1080, output_height=1350)"

# carousel -> one multi-page PDF, ready to upload as a LinkedIn document post
python3 cards.py carousel.json carousel.pdf
```

Exit code is **1** if any string will not fit legibly. Warnings go to stderr
and name what to shorten and by how much. Do not ship a card that warned.

## Canvas

1080 x 1350 (4:5 portrait). 90px margins. Fraunces 400 for the headline and
the stat figure, Inter 400/600/700 for everything else. Nothing drops below
27px, which is the mobile legibility floor.

Palette: cream `#faf7f2`, ink `#1c1712`, navy `#032d60`, indigo `#3d35a8`
(accent, used once), muted `#6b6257`.

## Common fields

| field | notes |
|---|---|
| `eyebrow` | 2–5 words, topic descriptor. Never run metadata. |
| `headline` | Max 8 words, ideally under 6. Auto-wrapped and balanced. |
| `italic_word` | One word from the headline, set in Fraunces italic indigo. Pick the word carrying the reframe — never a verb or adjective. |
| `bar` | Bottom navy bar. Under 55 characters. The line you want remembered. |
| `source` | Optional. Credit line for curation cards, rendered as `Source: <text>` above the bar. Name the author **and** the publication: `"Ben Smith, Salesforce Ben"`. |

## Layouts

### stat — a number carries the hook

```json
{
  "layout": "stat",
  "eyebrow": "Data 360 · Data quality",
  "headline": "Your audience of 2 million is 500,000 people",
  "italic_word": "500,000",
  "figure": "4.2",
  "figure_label": "profiles per real customer",
  "support": ["One line of detail.", "A second line of detail."],
  "bar": "A smoke alarm, not a fire extinguisher"
}
```

### sequence — ordered steps, one flagged as the pivot

```json
{
  "layout": "sequence",
  "eyebrow": "Data 360 · GDPR",
  "headline": "The unified profile is a new copy, not a view",
  "italic_word": "copy",
  "steps": [
    {"label": "Standardise ingestion", "desc": "One short line"},
    {"label": "Resolve identities", "desc": "One short line", "accent": true},
    {"label": "Harmonise to C360", "desc": "One short line"},
    {"label": "Activate for agents", "desc": "One short line"}
  ],
  "bar": "Erasure reprocesses at 30 / 60 / 90 days"
}
```

`accent: true` on exactly one step. Two triggers a warning.

### statement — argument only, no structure

```json
{
  "layout": "statement",
  "eyebrow": "Agentforce · Architecture",
  "headline": "One agent that does everything",
  "italic_word": "everything",
  "sub": "Two or three sentences carrying the argument.",
  "bar": "The fastest way to fail with Agentforce right now"
}
```

### binary — two named paths

```json
{
  "layout": "binary",
  "eyebrow": "Agentforce · The shift",
  "headline": "Monolith or orchestrator",
  "italic_word": "orchestrator",
  "sides": [
    {"label": "One big agent", "points": ["Short", "Short", "Short"]},
    {"label": "Routed specialists", "points": ["Short", "Short", "Short"]}
  ],
  "bar": "Multi-Agent Orchestration went GA in June 2026"
}
```

### carousel

```json
{ "layout": "carousel", "slides": [ /* five specs from above */ ] }
```

Front-loaded SCQA, **not** textbook order — leading with Situation spends the
best slide on the least contested claim:

1. `statement` — the sharp end of the claim
2. `stat` — the complication made concrete; the reader's question goes in `bar`
3. `binary` — the choice
4. `sequence` — the mechanism, one accent step
5. `statement` — evidence, closing question in `bar`

No two consecutive slides share a layout. No two consecutive slides italicise
the same word. Slide numbering (`01 / 05`) and the signature on the final slide
are added automatically — never write them into a string.

## Writing rules

`desc`, `points` and `support` take **fragments, not sentences**. Write labels.

> Bad: "Transitive clustering pulls A, B and C together."
> Good: "Transitive clustering: A + B + C"

The prose lives in the post. The card carries structure.

## Fonts

Fraunces and Inter, both SIL Open Font License 1.1. The Fraunces files are
static instances at wght 400, opsz 72, generated with `fontTools.varLib.
instancer` — the variable font defaults to wght 900, so never load it directly.
