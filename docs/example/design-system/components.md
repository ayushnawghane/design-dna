# Components

Five components appear in `reference.png`. Values and sources are in [tokens.md](tokens.md).

## Button

**Anatomy**: container, label. No icons are shown.

| Property | Filled | Outline |
|---|---|---|
| Height | `--size-control` | `--size-control` |
| Horizontal padding | `--space-5` | `--space-5`, inside the border |
| Radius | `--radius-control` | `--radius-control` |
| Border | none | `--border-strong` in `--color-brand` |
| Background | `--color-brand` | transparent, the page shows through |
| Label | `--text-body`, `--weight-bold`, `--color-on-brand` | `--text-body`, `--weight-bold`, `--color-brand` |
| Shadow | none | none |

**Variants**: filled ("Save changes") and outline ("Cancel"). One size.

**States**: default for both, and disabled for filled ("Disabled"), which is the whole button at `--opacity-disabled`. Hover, focus, active and loading are not shown, nor is a disabled outline button.

**Rules**: width follows the label. Buttons in a row are `--space-4` apart. The filled button comes first and the outline button second.

## Text input

**Anatomy**: container, placeholder. No label, icon or help text is shown.

| Property | Value |
|---|---|
| Height | `--size-control` |
| Horizontal padding | `--space-input-x`, inside the border |
| Radius | `--radius-control` |
| Border | `--border-hairline` in `--color-border-input` |
| Background | `--color-surface` |
| Placeholder | `--text-body`, `--weight-regular`, `--color-text-placeholder` |

**States**: empty only. Filled, focus, error and disabled are not shown. The colour of typed text is unknown.

**Rules**: same height and radius as buttons, so they line up in one row. The reference shows no visible label; add one when building a real form, because a placeholder disappears on typing.

## Card

**Anatomy**: container, then content from the top left.

| Property | Outlined | Raised |
|---|---|---|
| Padding | `--space-6`, inside the border | `--space-6` |
| Radius | `--radius-card` | `--radius-raised` |
| Border | `--border-hairline` in `--color-border` | none |
| Background | `--color-surface` | `--color-surface` |
| Shadow | none | `--shadow-raised` |
| Title | not shown | `--text-body`, `--leading-body`, `--weight-bold`, `--color-text` |

**States**: default only. Hover and selected are not shown.

**Rules**: outline or shadow, never both.

## Gradient panel

| Property | Value |
|---|---|
| Radius | `--radius-panel` |
| Background | `--gradient-brand` |
| Border, shadow | none |

Shown once, empty. Its purpose is not clear from the reference.

## Badge

**Anatomy**: container, label.

| Property | Value |
|---|---|
| Height | 24px, from `--leading-badge` plus twice `--space-1` |
| Horizontal padding | `--space-3` |
| Radius | `--radius-full` |
| Background | `--color-success-surface` |
| Label | `--text-badge`, `--weight-bold`, `--color-success` |

**Variants**: success only ("Active").
