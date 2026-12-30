# Example: one screenshot

This is the unedited result of one full run in Claude Code with Opus 5.6. The only input was the screenshot below.

![The reference: a sample page with a title, three cards, three buttons and an input](reference.png)

The screenshot shows the repo's own [test page](../../tests/fixture.html), so the result can be compared with the values that were really used.

## What came out

- **[design-system/](design-system/README.md)**: the seven files, starting with the design language
- **[tokens.md](design-system/tokens.md)**: 45 tokens, of which 7 are exact, 32 measured and 6 estimated
- A page rebuilt from only these tokens matched the screenshot with no visibly different pixels

![The preview page, showing every token](preview.png)

## Compared with the real values

| Value | Real | Extracted | Label |
|---|---|---|---|
| Brand colour | `#5B3DF5` | `#5B3DF5` | exact |
| Muted text | `#6B6880` | `#6B6880` | measured |
| Title | Arial bold, 40px, line height 48px, letter spacing -0.8px | the same (-0.02em is -0.8px at 40px) | size measured, font and weight estimated |
| Card corners | 12, 20 and 16px | the same | measured |
| Card shadow | `0 8px 24px rgba(20, 18, 43, .16)` | the same | measured |
| Input side padding | 14px | 14px | measured |
| Badge | line height 24px, no vertical padding | line height 16px plus 4px padding above and below | estimated |

The badge row shows why the labels matter. Both versions look identical, so the picture can't tell which one is real, and the value is marked as an estimate.

This page is simple and its font is a common one. Expect more estimates from a busy screenshot, a JPEG or an unusual font.

## What one screenshot couldn't show

The test page also has hover and focus styles, dark mode and a phone layout. None are visible in a still image, so the design system lists them as gaps instead of inventing them. Given the page itself instead of a picture, the [website tool](../tools.md#webmjs) reads all of them.

## Make the preview yourself

From the repo folder:

```powershell
node skills/design-dna/scripts/check.mjs docs/example/design-system --preview preview.html --reference docs/example/reference.png
```
