# Tokens

This is the only file where a value is decided. All sizes are in CSS pixels; `reference.png` is a 2x screenshot, so one design pixel is two file pixels. "Rebuild" means the HTML copy of the reference made from these tokens, which matched it with no differing pixels.

## Colour

| Token | Value | Use | Source | Confidence |
|---|---|---|---|---|
| `--color-page` | `#F7F6FC` | Page background | reference.png, background, 62% of the image | exact |
| `--color-surface` | `#FFFFFF` | Cards and input fill | reference.png, outlined card, raised card and email input | exact |
| `--color-text` | `#14122B` | Title and card titles | reference.png, "Design fixture" and "Raised card" | exact |
| `--color-text-muted` | `#6B6880` | Intro paragraph | reference.png, two lines under the title | measured |
| `--color-text-placeholder` | `#757575` | Input placeholder | reference.png, "Email address"; this is also the browser's default placeholder colour | measured |
| `--color-brand` | `#5B3DF5` | Filled button, outline button, gradient start | reference.png, "Save changes" fill and "Cancel" border | exact |
| `--color-on-brand` | `#FFFFFF` | Text on the brand colour | reference.png, "Save changes" label | measured |
| `--color-accent` | `#E93D82` | Gradient end; not seen on its own | reference.png, last pixel column of the gradient panel | measured |
| `--color-border` | `#E4E2EE` | Card outline | reference.png, outlined card | exact |
| `--color-border-input` | `#B8B5C9` | Input outline | reference.png, email input | exact |
| `--color-success` | `#0F8A5F` | Badge text | reference.png, "Active" label | measured |
| `--color-success-surface` | `#DDF5EA` | Badge fill | reference.png, "Active" badge | exact |
| `--gradient-brand` | `linear-gradient(90deg, var(--color-brand), var(--color-accent))` | Decorative panel | reference.png, third panel; sampled at 11 points, confirmed by rebuild | measured |

## Typography

| Token | Value | Use | Source | Confidence |
|---|---|---|---|---|
| `--font-sans` | `Arial, Helvetica, sans-serif` | All text | reference.png, Arial ranked first on all 8 text samples and rebuilt with no differing pixels; the fallbacks are conventional | estimated |
| `--text-title` | `40px` | Page title | reference.png, "Design fixture", read 40.7, settled by rebuild | measured |
| `--text-lead` | `18px` | Intro paragraph | reference.png, paragraph, read 17.8 | measured |
| `--text-body` | `16px` | Card titles, buttons, input | reference.png, 5 labels, read 15.5 to 15.9 | measured |
| `--text-badge` | `12px` | Badge | reference.png, "Active", read 11.7 | measured |
| `--leading-title` | `48px` | Page title | reference.png, title position, settled by rebuild | measured |
| `--leading-lead` | `28px` | Intro paragraph | reference.png, distance between the two baselines | measured |
| `--leading-body` | `24px` | Card titles | reference.png, "Raised card" position, settled by rebuild | measured |
| `--leading-badge` | `16px` | Badge | reference.png, badge is 24 high; the split between line height and padding is assumed | estimated |
| `--weight-regular` | `400` | Paragraph, input | reference.png; Arial draws 400 and 500 the same | estimated |
| `--weight-bold` | `700` | Title, card titles, buttons, badge | reference.png; Arial draws 600 and 700 the same | estimated |
| `--tracking-title` | `-0.02em` | Page title only | reference.png, "Design fixture", read -0.028, settled by rebuild | measured |

## Spacing

| Token | Value | Use | Source | Confidence |
|---|---|---|---|---|
| `--space-1` | `4px` | Badge vertical padding | reference.png, badge; depends on the assumed badge line height | estimated |
| `--space-2` | `8px` | Title to paragraph | reference.png, settled by rebuild | measured |
| `--space-3` | `12px` | Badge horizontal padding | reference.png, "Active" badge | measured |
| `--space-4` | `16px` | Gap between controls in a row | reference.png, button row, 3 gaps | measured |
| `--space-5` | `20px` | Button horizontal padding | reference.png, 3 buttons | measured |
| `--space-6` | `24px` | Card padding, gap between cards | reference.png, 2 cards with content, 2 gaps | measured |
| `--space-8` | `32px` | Paragraph to cards | reference.png, settled by rebuild | measured |
| `--space-10` | `40px` | Cards to button row | reference.png, vertical gap between rows | measured |
| `--space-12` | `48px` | Page padding, top and left | reference.png, page edge to content | measured |
| `--space-input-x` | `14px` | Input horizontal padding | reference.png, email input; an exception to the 4px scale | measured |

## Radius

| Token | Value | Use | Source | Confidence |
|---|---|---|---|---|
| `--radius-control` | `8px` | Buttons and input | reference.png, 4 controls, read 7.8 to 8 | measured |
| `--radius-card` | `12px` | Outlined card | reference.png, first card, read 11.8 | measured |
| `--radius-panel` | `16px` | Gradient panel | reference.png, third panel, read 16.2 | measured |
| `--radius-raised` | `20px` | Raised card | reference.png, second card, read 20.3 | measured |
| `--radius-full` | `999px` | Badge | reference.png, badge ends are fully round; any value from 12px up looks the same | estimated |

## Border

| Token | Value | Use | Source | Confidence |
|---|---|---|---|---|
| `--border-hairline` | `1px` | Card and input outlines | reference.png, outlined card and email input | measured |
| `--border-strong` | `2px` | Outline button | reference.png, "Cancel" | measured |

## Shadow

| Token | Value | Use | Source | Confidence |
|---|---|---|---|---|
| `--shadow-raised` | `0 8px 24px rgba(20, 18, 43, 0.16)` | Raised card | reference.png, second card; tint is `--color-text`, confirmed by rebuild | measured |

## Size

| Token | Value | Use | Source | Confidence |
|---|---|---|---|---|
| `--size-control` | `44px` | Height of buttons and input | reference.png, all 4 controls | measured |
| `--opacity-disabled` | `0.4` | Disabled button, applied to the whole button | reference.png, "Disabled"; fill and label both equal the filled button at 40% over the page | measured |

## CSS

```css
:root {
  --color-page: #F7F6FC;
  --color-surface: #FFFFFF;
  --color-text: #14122B;
  --color-text-muted: #6B6880;
  --color-text-placeholder: #757575;
  --color-brand: #5B3DF5;
  --color-on-brand: #FFFFFF;
  --color-accent: #E93D82;
  --color-border: #E4E2EE;
  --color-border-input: #B8B5C9;
  --color-success: #0F8A5F;
  --color-success-surface: #DDF5EA;
  --gradient-brand: linear-gradient(90deg, var(--color-brand), var(--color-accent));

  --font-sans: Arial, Helvetica, sans-serif;
  --text-title: 40px;
  --text-lead: 18px;
  --text-body: 16px;
  --text-badge: 12px;
  --leading-title: 48px;
  --leading-lead: 28px;
  --leading-body: 24px;
  --leading-badge: 16px;
  --weight-regular: 400;
  --weight-bold: 700;
  --tracking-title: -0.02em;

  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-5: 20px;
  --space-6: 24px;
  --space-8: 32px;
  --space-10: 40px;
  --space-12: 48px;
  --space-input-x: 14px;

  --radius-control: 8px;
  --radius-card: 12px;
  --radius-panel: 16px;
  --radius-raised: 20px;
  --radius-full: 999px;

  --border-hairline: 1px;
  --border-strong: 2px;

  --shadow-raised: 0 8px 24px rgba(20, 18, 43, 0.16);

  --size-control: 44px;
  --opacity-disabled: 0.4;
}
```
