# design-dna

[![Listed on Claude Code Marketplace](https://www.claudemarketplace.net/badge/listed.svg)](https://www.claudemarketplace.net/skills/design-dna-2)

A skill for AI coding tools that turns design references into a design system, saved as structured markdown files.

Give it screenshots, PDFs, website links, code or a written description. It measures the real values with scripts instead of guessing them by eye, and labels how sure it is of each one. It works in Claude Code, and is written to work in Codex and Gemini tools too, though it hasn't been tested there yet.

| From this screenshot | To these tokens |
|---|---|
| ![A sample page with cards, buttons and an input](docs/example/reference.png) | ![A preview page showing the extracted colours, type sizes, corners, shadows and spacing](docs/example/preview.png) |

See the [full example](docs/example/README.md), including every file it produced.

## Quick start

You need Python 3, Node 22+ or Bun, and Chrome or Edge.

```
python -m pip install pillow numpy pymupdf
npx skills add ayushnawghane/design-dna
```

Or directly inside Claude Code (2.1.275+):

```
/plugin install design-dna --marketplace ayushnawghane/design-dna
```

**Live showcase:** [See the extracted example & tokens](https://ayushnawghane.github.io/design-dna/)

On macOS and Linux, type `python3` instead of `python`. If pip says the environment is externally managed, see [Fix problems](docs/guide.md#fix-problems).

The second command uses the open [skills](https://github.com/vercel-labs/skills) installer and asks which AI tool to install for. With Bun, use `bunx` instead of `npx`. You can also [install from a copy of this repo](docs/guide.md#install).

Then start a new session in your project and type:

```
/design-dna make a design system from D:\designs\home.png and https://example.com
```

In Codex, type `$design-dna` instead of `/design-dna`.

If it saves you time, a [star](https://github.com/ayushnawghane/design-dna) helps other people find it. Want to support my work? Get it on [Agensi](https://www.agensi.io/skills/design-dna). If a value comes out wrong, please [report it](https://github.com/ayushnawghane/design-dna/issues/new/choose).

## How it works

1. **Collect** any mix of references.
2. **Measure** each one: colours, type, spacing, corners, borders, shadows, gradients, and hover, focus and dark mode where the source has them.
3. **Work out** the design language across all of them.
4. **Draft** the files in a temporary folder and check them, including a rebuild that is compared with your reference.
5. **Confirm** with you, then save to your project. Nothing is saved before you agree.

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

An image can't show hover states, other screen sizes, or the certain name of a font. The guide explains [which references give the best results](docs/guide.md#choose-good-references).

## Documentation

- [User guide](docs/guide.md): install, choose references, review and save, update, fix problems
- [Example](docs/example/README.md): one screenshot and the complete design system made from it
- [Tools](docs/tools.md): the measuring scripts and the checker, which you can also run yourself
- [Output format](skills/design-dna/references/output-format.md): the rules every generated file follows

## Privacy

The measuring runs on your computer. Your AI tool sends what it reads to its model, as it always does. Links are opened in a browser with an empty temporary profile, so your logins aren't used. Font matching sends font names, never your text, to Google Fonts.

## Tests

```
python tests/test_tools.py
```

Use `python3` on macOS and Linux.

The tests render designs whose values are known, and check that each tool recovers them.

## Licence

[MIT](LICENSE). It covers this project's code, not the designs you use as references: logos, photos and licensed fonts still belong to their owners.
