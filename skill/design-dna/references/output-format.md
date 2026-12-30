# Output format

One folder, by default `design-system/` in the project root. `scripts/check.mjs` enforces the rules marked **checked**.

| File | Contents |
|---|---|
| `README.md` | Sources, the design language, principles, how to use the files, confidence summary, gaps and open questions |
| `tokens.md` | Every token with its value, use, source and confidence, plus one CSS block to copy |
| `colors.md` | Colour roles, when to use each, pairings, contrast table, modes |
| `typography.md` | Families, type styles and where each is used, fallbacks, font licences to check |
| `layout.md` | Spacing scale, page grid, containers, breakpoints, density |
| `surfaces.md` | Radius, borders, shadows, gradients, layering |
| `components.md` | Anatomy, sizes, variants and states of each component seen in the references |
| `motion.md` | Only when a source shows motion: a live page, code or a video |
| `imagery.md` | Only when the references contain icons, photos or illustration |

The first seven files are always present (**checked**). If a reference shows nothing for one of them, say so in that file in one line.

## tokens.md

`tokens.md` is the only place a value is decided. Other files name tokens, and may repeat a value beside the name only if it is identical (**checked**).

Group the tables: Colour, Typography, Spacing, Radius, Border, Shadow, Size, Motion. Leave out empty groups. Every table has these columns (**checked**):

```
| Token | Value | Use | Source | Confidence |
|---|---|---|---|---|
| `--color-brand` | `#5B3DF5` | Primary buttons, links, focus | home.png, "Save changes" button fill | exact |
| `--radius-card` | `12px` | Cards and dialogs | home.png, 6 cards, read 11.5 to 12 | measured |
| `--font-sans` | `"Inter", Arial, sans-serif` | All text | home.png, best of 18 candidates, score 0.86 | estimated |
```

Then one CSS block holding every token (**checked** both ways). Other modes redefine only what changes:

````
```css
:root {
  --color-brand: #5B3DF5;
  --color-focus: var(--color-brand);
}
[data-theme="dark"] {
  --color-brand: #8F7BFF;
}
```
````

**Names.** If the source has its own token names, keep them. Otherwise name by role, not appearance: `--color-text-muted`, not `--color-gray-3`. Use these prefixes so the preview can draw them: `--color-`, `--gradient-`, `--font-` (families), `--text-` (sizes), `--leading-`, `--weight-`, `--tracking-`, `--space-`, `--radius-`, `--border-`, `--shadow-`, `--size-`, `--duration-`, `--ease-`.

**Source.** Say where to look to confirm it: the file or page, and the element. "Screenshot" is not a source.

**Confidence.** One word (**checked**):

| Word | Meaning |
|---|---|
| exact | Read from code, computed styles, a PDF's own data, or flat pixels of a lossless image |
| measured | Measured from pixels: sizes to about 1px, corners, shadows, lossy colours, thin text |
| estimated | Judged by eye or by likeness: font names from images, purpose, anything partly hidden |
| proposed | Not in the references. Added only because the user agreed, for example a missing error colour |

## colors.md

Describe roles in order of importance: page, surfaces, text, brand, borders, status, data colours. Give rough proportions, since a palette used 90% neutral and 5% brand reads very differently from an even split. Then the pairs that really occur in the references:

```
| Text | Background | Ratio | Result | Mode |
|---|---|---|---|---|
| `--color-text` | `--color-page` | 16.98 | AAA | light |
```

Ratios are recomputed (**checked**). Result is `AAA` from 7, `AA` from 4.5, `large text only` from 3, otherwise `fail`. Report failures in the reference honestly; don't change its colours to fix them.

## typography.md

One row per real text style, largest first: name, size, line height, weight, letter spacing, case, colour token, where it appears. For each family give fallbacks and whether the name is exact or a likeness. For a commercial or unknown font, say that a licence is needed and name the closest free match as `proposed`.

## components.md

For every component seen in the references:

- **Anatomy**: its parts in order.
- **Specification** table: height, padding, gap, radius, border, background, text style, shadow. Use token names, not raw colours (**checked**: a colour that no token has is an error).
- **Variants and sizes** that were seen, with where.
- **States**: only the ones observed. A still image shows one state, so write "hover, focus and disabled are not shown in the references" instead of inventing them.
- **Rules**: patterns that hold across the examples, such as one filled button per card.

## README.md

1. **Sources** table: what was given, what kind it is, how it was read, and its limits.
2. **Design language**: one short paragraph anyone would recognise the product from, then 4 to 7 traits. Tie each trait to evidence: "Quiet surfaces: 1px borders on 9 of 11 cards, shadow only on menus", not "clean and modern".
3. **Principles**: do and don't pairs that follow from that evidence.
4. **Confidence**: the counts from `check.mjs`, and every estimated token by name.
5. **Conflicts**: where the sources disagree, what each says, and which one was used.
6. **Gaps**: what a full system needs and the references don't show.
