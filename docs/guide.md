# User guide

- [Install](#install)
- [Choose good references](#choose-good-references)
- [Run it](#run-it)
- [Review the draft](#review-the-draft)
- [Use the design system](#use-the-design-system)
- [Update it later](#update-it-later)
- [Fix problems](#fix-problems)
- [Remove it](#remove-it)

## Install

| Needed | For |
|---|---|
| Python 3 with `pillow`, `numpy` and `pymupdf` | Images and PDFs |
| Node 22+ or Bun | Websites, code and the checker |
| Chrome or Edge | Websites, font matching and the rebuild test |

On any system:

```
python -m pip install pillow numpy pymupdf
npx skills add ayushnawghane/design-dna
```

On macOS and Linux, type `python3` instead of `python`.

This uses the open [skills](https://github.com/vercel-labs/skills) installer. By default it installs for the current project only; add `-g` to have the skill in all your projects. With Bun, use `bunx` instead of `npx`.

### Install from a copy of the repo

Use this if you want to change the skill yourself. It installs for all your projects.

**Windows**

```powershell
git clone https://github.com/ayushnawghane/design-dna.git
cd design-dna
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

The installer copies the skill for each tool whose settings folder it finds:

| Tool | Skill goes to |
|---|---|
| Claude Code | `%USERPROFILE%\.claude\skills\design-dna` |
| Codex, Gemini tools | `%USERPROFILE%\.agents\skills\design-dna` (shared) |

To install for one tool only, add `-Tools claude`, `-Tools codex` or `-Tools gemini`. Run the command once per tool if you want two.

**macOS and Linux**

```bash
git clone https://github.com/ayushnawghane/design-dna.git
cd design-dna
mkdir -p ~/.claude/skills
ln -s "$PWD/skills/design-dna" ~/.claude/skills/design-dna
```

This links the skill for Claude Code, so your edits apply without installing again. For Codex and Gemini tools, use `~/.agents/skills` instead of `~/.claude/skills`.

Start a new session after installing, whichever way you chose. On macOS and Linux, the scripts look for Chrome and Edge in the usual places, but they have only been run on Windows so far.

## Choose good references

The better the source, the more values are exact. Best first:

| Reference | What it gives | Limits |
|---|---|---|
| Code, or a link to a live page | Exact values, hover and focus, dark mode, phone layout, breakpoints | Pages behind a login can't be opened |
| PDF exported from a design tool | Exact fonts, sizes, colours and shapes | One state of each screen. A scanned PDF is treated as an image |
| PNG screenshot at 2x | Exact flat colours; sizes, corners and shadows to about 1px | Font names are a likeness; no hover or other screen sizes |
| JPEG | Close colours and sizes | Compression shifts every value slightly |
| Text | Names, rules and intent | Values only if you state them |

Tips:

- **Give file paths.** An image pasted into the chat has no file to measure, so its values would only be estimates.
- **Give more than one screen** if you can. A value seen on five pages is a rule; a value seen once may be an accident.
- **Combine sources.** A link for the values and a PDF for the brand rules work well together. When they disagree, code wins over a live page, then PDF, PNG and JPEG. What you say yourself wins over all of them, and each conflict is written down.
- **Figma:** connect a Figma tool if you have one, or export frames as PNG at 2x or as PDF.
- **Pages behind a login:** take a screenshot or save the page as HTML. Never give the skill a password.

## Run it

```
/design-dna make a design system from D:\designs\home.png
/design-dna use https://example.com and https://example.com/pricing
/design-dna extract the design system of this project's src folder
/design-dna combine D:\brand\guide.pdf with https://example.com; the PDF wins for colours
```

In Codex, type `$design-dna` instead.

You can also say where to save it ("save to docs/design") or what matters most ("I mainly need the colours and type").

One full run in Claude Code with Opus 5.6, from a single screenshot, took five and a half minutes and cost $1.37 at API list prices. More references take longer.

## Review the draft

Before anything is saved, you get a short summary and a question: save as shown, or change something first? Check these in order:

1. **Estimated values.** They are listed by name. The font is the most common one: if you know the real name, say so.
2. **Gaps.** Things your references didn't show, such as error colours or dark mode. They are left out on purpose. Ask for proposals if you want them; they are labelled `proposed`.
3. **Conflicts.** Where two sources disagreed, and which was used.
4. **The preview.** An HTML page that draws every colour, size, corner and shadow. Open it beside your reference.

Reply in plain words, for example "the font is Söhne, and call the brand colour primary". The draft is changed and checked again before you are asked once more.

## Use the design system

- Copy the CSS block from `tokens.md` into your global stylesheet, and use the token names in your code.
- Tell your AI tool to follow it, for example: "Build the settings page using design-system/. Use only its tokens and components."
- To make that permanent, add a line to your project's `CLAUDE.md` or `AGENTS.md`: "UI work follows design-system/. Read its README.md first."

`tokens.md` is the only file where a value is decided. If you change a value by hand, change it there first, in both the table and the CSS block, then run the [checker](tools.md#checkmjs) to find other files that still have the old one.

## Update it later

Run the skill again with the new references and say it is an update: "update design-system/ from this new screenshot". It lists the files that would change, and keeps what you wrote yourself unless you tell it to replace it.

To update the skill itself, run `npx skills update`. If you installed from a copy of the repo, run `git pull` there. On Windows, then run `install.ps1` again.

## Fix problems

| What you see | What to do |
|---|---|
| `/design-dna` isn't found | Start a new session. If it is still missing, run the installer again and read which folders it lists |
| `No supported tool found` | The installer found no settings folder. Name your tool, for example `-Tools claude` |
| `Missing package: ...` | Run the install command it prints, with the same Python your AI tool uses |
| `python: command not found` | Use `python3`. macOS and many Linux systems have no `python` command |
| `externally-managed-environment` | Your system's Python blocks direct installs. Run `python3 -m venv ~/.design-dna-venv`, then `~/.design-dna-venv/bin/python -m pip install pillow numpy pymupdf`, and tell your AI tool to run the skill's Python scripts with `~/.design-dna-venv/bin/python` |
| `Chrome or Edge was not found` | Set the environment variable `DESIGN_DNA_BROWSER` to the full path of the browser |
| `WARNING ... looks like a login or bot-check page` | The site didn't show its real page. Use a screenshot or saved HTML |
| `answered with HTTP 403` or similar | The site refused the visit or the page doesn't exist. Check the link, or use a screenshot |
| `This PDF is locked` | Save a copy without a password and use that |
| All sizes are double what you expect | The screenshot is 2x. Say "this is a 2x screenshot" |
| The font is wrong | Tell it the real name. From an image, the name is only the best match among the fonts it tried |
| A shadow is slightly off | Very small shadows (blur of 3px or less) are hard to read from an image. A link or code gives the exact one |
| Many small approvals are asked for | The skill runs one command per step. Allow `node` and `python` (or `python3`) for this skill's `scripts` folder in your tool's settings |

## Remove it

If you installed with `npx skills add`, run `npx skills remove design-dna` (add `-g` if you installed it for all projects).

If you installed from a copy of the repo, delete the skill's folder. On macOS and Linux, remove the link with `rm ~/.claude/skills/design-dna`. Codex and Gemini tools share one copy, so removing it affects both.

```powershell
Remove-Item -Recurse "$env:USERPROFILE\.claude\skills\design-dna"
Remove-Item -Recurse "$env:USERPROFILE\.agents\skills\design-dna"
```

Design systems you saved in your projects are not touched.
