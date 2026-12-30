# design-dna

A skill that turns design references into a design system, saved as structured markdown files. It works in Claude Code and is written to work in Codex and Gemini tools too.

Give it screenshots, PDFs, website links, code or a written description. It measures the real values with scripts instead of guessing them by eye, and labels how sure it is of each one.

## How it works

1. **Collect** any mix of references.
2. **Measure** each one: colours, type, spacing, corners, borders, shadows, gradients, and hover, focus and dark mode where the source has them.
3. **Work out** the design language across all of them.
4. **Draft** the files in a temporary folder and check them, including a rebuild that is compared with your reference.
5. **Confirm** with you, then save to your project.

## What you get

A `design-system/` folder:

| File | Contents |
|---|---|
| `README.md` | Design language, principles, sources, gaps |
| `tokens.md` | Every token with its source and confidence, and a CSS block to copy |
| `colors.md`, `typography.md`, `layout.md`, `surfaces.md`, `components.md` | How to use them |
| `motion.md`, `imagery.md` | Only when the references show motion or imagery |

## How accurate is it?

Every value carries one of these labels:

| Label | Meaning |
|---|---|
| exact | Read from code, a live page, a PDF's own data, or flat pixels of a lossless image |
| measured | Measured from pixels, usually to within 1px |
| estimated | Judged by eye or likeness, such as a font name taken from an image |
| proposed | Not in your references; added only if you agree |

Best sources, in order: code or a live link, then PDF, then PNG at 2x, then JPEG. An image can't show hover states, other screen sizes, or the certain name of a font. An image pasted into the chat can't be measured, so give a file path.

## Install

Needs Python 3 with three packages, Node 22+ or Bun, and Chrome or Edge.

```powershell
python -m pip install pillow numpy pymupdf
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

This installs for each tool whose config folder exists. To choose, add `-Tools claude`, `-Tools codex` or `-Tools gemini`. Run it again after editing files here.

## Use

```
/design-dna make a design system from D:\designs\home.png and https://example.com
```

In Codex, type `$design-dna` instead.

## Privacy

Everything runs on your computer, except what the AI tool itself sends to its model. Links are opened in a browser with an empty temporary profile, so your logins aren't used. Font matching sends font names, never your text, to Google Fonts.

## Tests

```powershell
python tests/test_tools.py
```

The tests render designs whose values are known, and check that each tool recovers them.
