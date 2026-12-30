# Layout

Values and sources are in [tokens.md](tokens.md).

## Spacing scale

The base unit is 4px. Every gap and padding in the reference is a multiple of it, with one exception: `--space-input-x` is 14px.

| Token | Value | Where |
|---|---|---|
| `--space-1` | 4px | Badge, top and bottom |
| `--space-2` | 8px | Title to paragraph |
| `--space-3` | 12px | Badge, sides |
| `--space-4` | 16px | Between controls in a row |
| `--space-5` | 20px | Button, sides |
| `--space-6` | 24px | Card padding, between cards |
| `--space-8` | 32px | Paragraph to cards |
| `--space-10` | 40px | Cards to controls |
| `--space-12` | 48px | Page padding |

Space grows with distance in the hierarchy: 4 to 14 inside small parts, 16 to 24 between siblings, 32 to 48 between sections.

## Page

- The screenshot is 1000 × 560 design pixels.
- Content starts 48px from the top and left edges (`--space-12`) and is aligned left.
- Three cards of 280 × 180 sit in a row with `--space-6` between them, 888px in total. The input is also 280 wide. These widths belong to the sample page, so they are not tokens.
- The intro paragraph wraps after "checked", which puts its maximum width somewhere between about 505 and 567px. The exact value can't be read.

## Density

Comfortable: controls are 44px high and cards have 24px of padding.

## Breakpoints

Not shown. The reference is one still image at one width.
