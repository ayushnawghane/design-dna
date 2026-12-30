# Typography

Values and sources are in [tokens.md](tokens.md).

## Family

`--font-sans` is used for everything. Arial is what the screenshot shows: it ranked first on every text sample, and text set in it matched the reference with no differing pixels. It is still marked estimated, because an image can't show the declared font stack. The page may name another font first and have fallen back to Arial.

Helvetica and `sans-serif` are conventional fallbacks, not something the reference shows. Arial is preinstalled on Windows and macOS. It needs a licence if you want to host it as a web font.

## Styles

| Style | Size | Line height | Weight | Letter spacing | Case | Colour | Seen in |
|---|---|---|---|---|---|---|---|
| Title | `--text-title` | `--leading-title` | `--weight-bold` | `--tracking-title` | Sentence | `--color-text` | "Design fixture" |
| Lead | `--text-lead` | `--leading-lead` | `--weight-regular` | none | Sentence | `--color-text-muted` | Paragraph under the title |
| Card title | `--text-body` | `--leading-body` | `--weight-bold` | none | Sentence | `--color-text` | "Raised card" |
| Button label | `--text-body` | centred in the control | `--weight-bold` | none | Sentence | `--color-on-brand` or `--color-brand` | "Save changes", "Cancel", "Disabled" |
| Input text | `--text-body` | centred in the control | `--weight-regular` | none | Sentence | `--color-text-placeholder` | "Email address" |
| Badge | `--text-badge` | `--leading-badge` | `--weight-bold` | none | Sentence | `--color-success` | "Active" |

## Notes

- **Four sizes**: 12, 16, 18 and 40. There is no constant ratio, and nothing between 18 and 40, so section headings are a gap.
- **Two weights.** Hierarchy comes from weight and size together; muted colour marks supporting text.
- Arial has only regular and bold, so 600 looks like 700 and 500 looks like 400. If the font changes to one with more weights, check the intended weight first.
- Card title, input and button share one size.
