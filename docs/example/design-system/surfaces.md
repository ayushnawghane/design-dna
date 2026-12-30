# Surfaces

Values and sources are in [tokens.md](tokens.md).

## Radius

| Token | Value | Where |
|---|---|---|
| `--radius-control` | 8px | 3 buttons, 1 input |
| `--radius-card` | 12px | Outlined card |
| `--radius-panel` | 16px | Gradient panel |
| `--radius-raised` | 20px | Raised card |
| `--radius-full` | 999px | Badge |

Steps of 4px from 8 to 20. The control radius is seen four times, the others once each. Three cards of the same size have three different radii, so the split by card type is a reading of one example, not a proven rule.

## Borders

| Token | Value | Where |
|---|---|---|
| `--border-hairline` | 1px | Outlined card in `--color-border`, input in `--color-border-input` |
| `--border-strong` | 2px | Outline button in `--color-brand` |

## Shadow

One shadow, `--shadow-raised`, on the raised card. It is tinted with the text colour instead of black, and falls 8px downwards.

A card has either an outline or a shadow. The reference never puts both on one card.

## Gradient

`--gradient-brand` runs left to right from `--color-brand` to `--color-accent`. It fills one panel with no text on it, so its contrast with text is untested.

## Layers

Three levels are visible: page, outlined surface, raised surface. Menus, dialogs and overlays are not shown.
