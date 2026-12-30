# Tools

The skill runs these scripts for you. They also work on their own, for example to read one colour or to check a design system in a build.

All are in `skills/design-dna/scripts/`. The commands below are written from inside that folder.

| Script | Reads | Needs |
|---|---|---|
| [`web.mjs`](#webmjs) | Websites, HTML and SVG files | Node 22+ or Bun, Chrome or Edge |
| [`image.py`](#imagepy) | PNG, JPEG, WebP, GIF, BMP | Python with `pillow` and `numpy`; `font` also needs `web.mjs` |
| [`pdf.py`](#pdfpy) | PDF | Python with `pymupdf` |
| [`code.mjs`](#codemjs) | CSS, SCSS, Tailwind, JSX, Vue, Svelte, SVG and more | Node or Bun |
| [`check.mjs`](#checkmjs) | A generated design system | Node or Bun |

`css.mjs` is a helper used by the others.

## web.mjs

Opens a page in a hidden browser with an empty profile and reads its computed styles.

```
node web.mjs extract <url|file> --out DIR [--viewports 1440x900,390x844] [--no-dark] [--wait 1500]
```

| Option | Meaning | Default |
|---|---|---|
| `--out` | Folder for the screenshots and `web.json` | required |
| `--viewports` | Window sizes to read | `1440x900,390x844` |
| `--no-dark` | Skip dark mode | dark mode is read at the first size |
| `--wait` | Extra milliseconds before reading, for slow pages | `1500` |

It prints colours, type styles, shadows, spacing, and each component with its states:

```
button x1 "Save changes" 147x44 at 48,412: bg #5B3DF5; text #FFFFFF; border none; radius 8; padding 0 20; font Arial 700 16/24; shadow none
    hover: background #4527D9
    focus: outline 3px solid #B9ACFF offset 2
    active: background #4527D9
```

It also lists the CSS variables, loaded fonts, breakpoints and animations.

Take a screenshot of a page or of one element:

```
node web.mjs shot <url|file> OUT.png [--width 1440] [--height 900] [--scale 1] [--selector ".card"] [--full]
```

Set the environment variable `DESIGN_DNA_BROWSER` to use a specific browser. A third command, `fonts`, draws text in several fonts and is used by `image.py font`.

## image.py

Positions (`X Y W H`) are always pixels of the original file. Printed sizes are divided by `--scale`, so use `--scale 2` for a 2x screenshot.

**measure** finds colours, boxes, text lines and gaps:

```
python image.py measure IMG [--scale 2] [--json OUT]   # python3 on macOS and Linux
```

```
## Boxes (position in file px; size, radius and border in design px)
x1  280x180  fill #FFFFFF  radius 11.8  border 1px #E4E2EE  first at [96, 384]
x1  280x180  fill #FFFFFF  radius 20.3  border none  first at [704, 384]  shadow about 0px 8px 24px 0px rgba(1, 0, 25, 0.15)
x1  147x44  fill #5B3DF5  radius 8  border none  first at [96, 824]
```

The height listed for a text line is the height of the drawn letters, not the font size. Use `font` for the size.

**probe** reads one area: its colours, the contrast, and the line height if it holds several lines of text:

```
python image.py probe IMG X Y W H [--scale 2]
```

```
drawn colour #6B6880 on #F7F6FC, contrast 4.99, seen in 4976 pixels
ink box: x 97 y 222 size 499.5x44 px
2 lines, baseline to baseline: 28 px (this is the line height)
```

**font** draws the same words in several fonts and ranks them by likeness:

```
python image.py font IMG X Y W H "exact text" [--fonts "Inter,Roboto"] [--weights 400,600] [--scale 2]
```

Select a single line, the largest you have in that font. `--fonts` replaces the built-in list of 18 common fonts. Fonts not on your computer are loaded from Google Fonts by name. Add `--runtime bun` if you don't have Node.

```
score  font  weight  size  letter-spacing
0.795  Arial  700  39.6px  -0.016em
0.724  Inter  600  37.9px  -0.003em
VERDICT Arial is the best match among these candidates (a likeness, not proof)
```

**crop** enlarges an area to look at it closely, and **compare** shows how close a rebuild is to the original:

```
python image.py crop IMG X Y W H OUT [--zoom 4]
python image.py compare REFERENCE REBUILD [OUT]
```

`compare` prints the share of visibly different pixels and where they are. With `OUT`, it saves both images side by side with the differences in red.

## pdf.py

```
python pdf.py FILE --out DIR [--pages 1-5] [--password PW]
```

Prints the fonts, text styles, fill colours, lines and shapes stored in the file, and saves a picture of each page plus `pdf.json`. Sizes are in points: in a PDF exported from a design tool, 1pt is 1px.

If a page is only a scan or outlined letters, it says so. Measure the saved page picture with `image.py --scale 2` instead.

## code.mjs

```
node code.mjs <folder|file> [--json OUT]
```

Lists the declared variables and theme files, and counts how often each colour, size, radius, shadow and utility class is used. It skips dependencies, build output, `.env` files, tests, minified files and files over 600 KB.

## check.mjs

```
node check.mjs DIR
node check.mjs DIR --preview OUT.html [--reference IMAGE]
```

Checks a design system folder. The exit code is 1 if there are errors, so it can guard a build.

```
45 tokens: 7 exact, 32 measured, 6 estimated, 0 proposed; modes: base
OK: no errors
```

It reports an error when:

- one of the seven required files is missing
- a token has no source or no valid confidence label
- a token is in a table but not in the CSS block, or the other way round
- another file gives a token a different value from `tokens.md`
- a file uses a token or a colour that isn't defined
- a token refers to itself, or exists only in a mode such as dark
- a contrast ratio or its rating is wrong
- a link is broken, or unfinished text such as `TODO` is left in

A `NOTE` is advice and doesn't fail the check. `--preview` draws every token on one HTML page. The [output format](../skills/design-dna/references/output-format.md) has the full rules.

## Accuracy

The tests hold the tools to these limits, on pages drawn with known values:

| Value, read from a PNG | Allowed error |
|---|---|
| Flat colours, box sizes, border width and colour | none for colours and borders; 0.5px for box sizes |
| Corner radius | 1px; 0.5px on plain shapes |
| Shadow offset, blur, spread | 1px, 2px, 2px |
| Shadow opacity | 0.02 |
| Gradient end colours | 3 levels out of 255 |
| Font size of a 40px title | 1px |

In a JPEG, the main colours must be within 4 levels. Values from web pages, code and PDFs are read, not measured, and must match exactly.

Run the tests from the repo folder with `python tests/test_tools.py` (`python3` on macOS and Linux).
