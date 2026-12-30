# Colours

Values and sources are in [tokens.md](tokens.md).

## Roles

1. **Page**: `--color-page`, a very light violet grey. About 62% of the reference.
2. **Surfaces**: `--color-surface`, white. About 19%. Cards and the input stand out from the page by this small step, plus an outline or a shadow.
3. **Text**: `--color-text` for titles, `--color-text-muted` for supporting text, `--color-text-placeholder` for empty inputs. The first two are violet-tinted. The placeholder is a neutral grey and matches the browser default, so it may never have been chosen on purpose.
4. **Brand**: `--color-brand`. As a flat fill it covers about 1% of the image: one filled button and one outline button. `--color-on-brand` is the text on it.
5. **Accent**: `--color-accent` appears only as the end of `--gradient-brand`. Nothing in the reference uses it alone.
6. **Borders**: `--color-border` for cards, the darker `--color-border-input` for the input.
7. **Status**: `--color-success` on `--color-success-surface`. No other status is shown.

The gradient panel covers about 9% of the image, but it is a sample block, so don't read it as a normal share of the palette.

## Contrast

Pairs that occur in the reference:

| Text | Background | Ratio | Result | Mode |
|---|---|---|---|---|
| `--color-text` | `--color-surface` | 18.24 | AAA | light |
| `--color-text` | `--color-page` | 16.98 | AAA | light |
| `--color-on-brand` | `--color-brand` | 6.12 | AA | light |
| `--color-brand` | `--color-page` | 5.70 | AA | light |
| `--color-text-muted` | `--color-page` | 4.99 | AA | light |
| `--color-text-placeholder` | `--color-surface` | 4.61 | AA | light |
| `--color-success` | `--color-success-surface` | 3.80 | large text only | light |

Problems in the reference, recorded as they are:

- **The badge fails AA.** Its text is 12px, which needs 4.5.
- **The input outline is faint.** `--color-border-input` is about 2.0 against white. WCAG asks for 3 where the outline is what identifies the field.
- The disabled button's label reaches 1.95 on its fill. WCAG exempts disabled controls, but it is hard to read.

## Modes

Only a light mode is shown.
