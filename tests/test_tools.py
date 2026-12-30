"""Checks every tool against designs whose values are known.  Run: python tests/test_tools.py"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "skills", "design-dna", "scripts")
NODE = shutil.which("node") or shutil.which("bun")
FIXTURE = os.path.join(HERE, "fixture.html")
W = tempfile.mkdtemp(prefix="design-dna-test-")


def tool(name, *args, ok=True):
    runner = sys.executable if name.endswith(".py") else NODE
    run = subprocess.run([runner, os.path.join(SCRIPTS, name), *map(str, args)], capture_output=True, text=True, encoding="utf-8", timeout=100)
    if ok and run.returncode:
        raise AssertionError(f"{name} {args[0]} failed:\n{run.stdout[-800:]}{run.stderr[-1500:]}")
    return run.stdout + run.stderr


def path(name):
    return os.path.join(W, name)


def make_pdf():
    import pymupdf
    document = pymupdf.open()
    page = document.new_page(width=600, height=400)
    page.draw_rect(pymupdf.Rect(40, 40, 340, 160), color=(0.8, 0.8, 0.85), fill=(0x5B / 255, 0x3D / 255, 0xF5 / 255), width=2, radius=0.1)
    page.insert_text((60, 80), "Heading", fontsize=24, fontname="hebo", color=(1, 1, 1))
    for i, line in enumerate(("First line of text", "Second line of text", "Third line")):
        page.insert_text((40, 220 + 18 * i), line, fontsize=12, color=(0x14 / 255, 0x12 / 255, 0x2B / 255))
    document.save(path("sample.pdf"))


def make_jpeg():
    from PIL import Image
    Image.open(path("one.png")).convert("RGB").save(path("one.jpg"), quality=88)


OUT = {}


def setUpModule():
    os.makedirs(path("code"))
    shutil.copy(FIXTURE, path("code/page.html"))
    os.makedirs(path("code/node_modules/x"))
    with open(path("code/node_modules/x/a.css"), "w") as f:
        f.write("a{color:#ABCDEF}")
    with open(path("code/.env"), "w") as f:
        f.write("SECRET=#FEDCBA")
    with open(path("code/Card.tsx"), "w") as f:
        f.write('export const Card = () => <div className="rounded-xl p-6 hover:bg-slate-50 text-sm" style={{ borderRadius: 14, color: "#abc" }} />;')
    make_pdf()
    size = ("--width", 1000, "--height", 560)
    first = {
        "s1": lambda: tool("web.mjs", "shot", FIXTURE, path("one.png"), *size),
        "s2": lambda: tool("web.mjs", "shot", FIXTURE, path("two.png"), *size, "--scale", 2),
        "s3": lambda: tool("web.mjs", "shot", os.path.join(HERE, "shapes.html"), path("shapes.png"), "--width", 900, "--height", 640),
        "web": lambda: tool("web.mjs", "extract", FIXTURE, "--out", path("web"), "--wait", 100),
        "code": lambda: tool("code.mjs", path("code")),
        "pdf": lambda: tool("pdf.py", path("sample.pdf"), "--out", path("pdf")),
    }
    with ThreadPoolExecutor(4) as pool:
        OUT.update({k: f.result() for k, f in {k: pool.submit(v) for k, v in first.items()}.items()})
        make_jpeg()
        second = {
            "one": lambda: tool("image.py", "measure", path("one.png"), "--json", path("one.json")),
            "two": lambda: tool("image.py", "measure", path("two.png"), "--scale", 2),
            "jpg": lambda: tool("image.py", "measure", path("one.jpg")),
            "shapes": lambda: tool("image.py", "measure", path("shapes.png")),
            "font": lambda: tool("image.py", "font", path("one.png"), 40, 50, 280, 52, "Design fixture", "--fonts", "Arial,Georgia,Courier New,Verdana,Segoe UI,Times New Roman,No Such Font Xyz", "--runtime", NODE),
            "lines": lambda: tool("image.py", "probe", path("two.png"), 90, 215, 1030, 110, "--scale", 2),
            "same": lambda: tool("image.py", "compare", path("one.png"), path("one.png")),
            "jpgdiff": lambda: tool("image.py", "compare", path("one.png"), path("shapes.png"), path("diff.png")),
        }
        OUT.update({k: f.result() for k, f in {k: pool.submit(v) for k, v in second.items()}.items()})


def tearDownModule():
    shutil.rmtree(W, ignore_errors=True)


class Images(unittest.TestCase):
    def boxes(self, key):
        found = []
        for line in OUT[key].split("## Boxes")[1].split("##")[0].splitlines():
            m = re.match(r"x\d+  (\S+?)x(\S+)  fill (\S+)  radius (\S+)  border (.+?)  first at \[(\d+), (\d+)\](.*)", line)
            if m:
                found.append(m.groups())
        return found

    def find(self, key, width, height, fill, near=None):
        for b in self.boxes(key):
            if abs(float(b[0].split("..")[0]) - width) <= 0.5 and abs(float(b[1]) - height) <= 0.5 and b[2] == fill:
                if near is None or abs(int(b[5]) - near) <= 2:
                    return b
        self.fail(f"no {width}x{height} {fill} in {self.boxes(key)}")

    def test_flat_colours_are_exact(self):
        colors = set(re.findall(r"^(#\w{6})", OUT["one"].split("## Flat")[1].split("## ")[0], re.M))
        self.assertTrue({"#F7F6FC", "#FFFFFF", "#5B3DF5", "#14122B", "#DDF5EA"} <= colors, colors)
        self.assertLessEqual(len(colors), 8, "shadow or gradient steps leaked into the palette")

    def test_boxes_at_both_scales(self):
        for key, k in (("one", 1), ("two", 2)):
            card = self.find(key, 280, 180, "#FFFFFF", 48 * k)
            self.assertAlmostEqual(float(card[3]), 12, delta=1)
            self.assertEqual(card[4], "1px #E4E2EE")
            self.assertAlmostEqual(float(self.find(key, 147, 44, "#5B3DF5")[3]), 8, delta=0.5)
            self.assertEqual(self.find(key, 60, 24, "#DDF5EA")[3], "full")
            quiet = self.find(key, 96, 44, "#F7F6FC")
            self.assertEqual(quiet[4], "2px #5B3DF5")
            self.assertEqual(self.find(key, 280, 44, "#FFFFFF")[4], "1px #B8B5C9")

    def test_no_phantom_boxes(self):
        self.assertEqual(len(self.boxes("one")), 8, self.boxes("one"))
        self.assertEqual(len(self.boxes("two")), 8, self.boxes("two"))

    def test_shadow(self):
        for key, k in (("one", 1), ("two", 2)):
            text = self.find(key, 280, 180, "#FFFFFF", 352 * k)[7]
            x, y, blur, spread = map(float, re.search(r"about (\S+)px (\S+)px (\S+)px (\S+)px", text).groups())
            self.assertAlmostEqual(y, 8, delta=1)
            self.assertAlmostEqual(blur, 24, delta=2)
            self.assertEqual((x, spread), (0, 0))

    def test_other_shadows_and_corners(self):
        want = {80: (1, 3, 0, 0.10), 360: (4, 6, 0, 0.10), 640: (25, 50, -12, 0.25)}
        for x, (offset, blur, spread, alpha) in want.items():
            text = self.find("shapes", 160, 140, "#F4F6FA", x)[7]
            got = [float(v) for v in re.search(r"about \S+px (\S+)px (\S+)px (\S+)px rgba\(0, 0, 0, (\S+)\)", text).groups()]
            for a, b, slack in zip(got, (offset, blur, spread, alpha), (1, 2, 2, 0.02)):
                self.assertAlmostEqual(a, b, delta=slack)
        for x, radius in ((80, 4), (240, 16), (400, 32)):
            self.assertAlmostEqual(float(self.find("shapes", 100, 100, "#2255CC", x)[3]), radius, delta=0.5)
        self.assertEqual(self.find("shapes", 100, 100, "#2255CC", 560)[3], "full")

    def test_gradient(self):
        m = re.search(r"gradient  280x180 at \[656, 192\]  radius (\S+)  left (\S+)  .*right (\S+)  top", OUT["one"])
        self.assertIsNotNone(m, OUT["one"])
        self.assertAlmostEqual(float(m[1]), 16, delta=1)
        for got, want in ((m[2], "#5B3DF5"), (m[3], "#E93D82")):
            self.assertTrue(all(abs(int(got[i:i + 2], 16) - int(want[i:i + 2], 16)) <= 3 for i in (1, 3, 5)), (got, want))

    def test_text_and_spacing(self):
        text = OUT["one"].split("## Text")[1]
        for color, on in (("#14122B", "#F7F6FC"), ("#6B6880", "#F7F6FC"), ("#0F8A5F", "#DDF5EA"), ("#FFFFFF", "#5B3DF5"), ("#757575", "#FFFFFF")):
            self.assertIn(f"{color} on {on}", text)
        self.assertIn("horizontal 16 x3", text)
        self.assertIn("horizontal 24 x2", text)
        self.assertIn("baseline to baseline: 28 px", OUT["lines"])

    def test_font_match(self):
        self.assertIn("VERDICT Arial is the best match", OUT["font"])
        self.assertIn("could not be loaded: No Such Font Xyz", OUT["font"])
        size = float(re.search(r"Arial  \d+  ([\d.]+)px", OUT["font"])[1])
        self.assertAlmostEqual(size, 40, delta=1)

    def test_jpeg_is_flagged_and_close(self):
        self.assertIn("Lossy compression", OUT["jpg"])
        colors = [[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in re.findall(r"^#\w{6}", OUT["jpg"], re.M)]
        for want in ((0xF7, 0xF6, 0xFC), (0xFF, 0xFF, 0xFF), (0x5B, 0x3D, 0xF5)):
            self.assertTrue(any(max(abs(a - b) for a, b in zip(c, want)) <= 4 for c in colors), (want, colors))

    def test_compare(self):
        self.assertIn("visibly different pixels: 0.00%", OUT["same"])
        self.assertNotIn("visibly different pixels: 0.00%", OUT["jpgdiff"])
        self.assertIn("SIZE DIFFERS", OUT["jpgdiff"])


class Web(unittest.TestCase):
    def test_styles_and_states(self):
        text = OUT["web"]
        for part in ("40px / 48 / 700 / Arial, sans-serif / letter-spacing -0.8px", "#14122B 16% 0px 8px 24px 0px", "linear-gradient(90deg, #5B3DF5, #E93D82)",
                     "hover: background #4527D9", "outline 3px solid #B9ACFF offset 2", "0.15s ease-out", "max 768px x1", "DISABLED", "opacity 0.4",
                     "--brand: #5B3DF5", '#757575  x1  "placeholder: Email address"'):
            self.assertIn(part, text)

    def test_dark_and_phone(self):
        dark = OUT["web"].split("# 1440px dark")[1].split("# Declared")[0]
        self.assertIn("page background #100E1F", dark)
        with open(path("web/web.json"), encoding="utf-8") as f:
            phone = json.load(f)["views"][1]
        card = next(c for c in phone["data"]["components"] if c["kind"] == "card")
        self.assertEqual(card["at"][0], 20, "the phone layout was not used")

    def test_errors_are_clear(self):
        out = tool("web.mjs", "shot", "missing-file", path("x.png"), ok=False)
        self.assertIn("No such file or address", out)


class CodeAndPdf(unittest.TestCase):
    def test_code(self):
        text = OUT["code"]
        for part in ("--brand: #5B3DF5", "#AABBCC", "rounded-xl", "p-6", "text-sm", "hover:bg-slate-50", "14 x1", "max 768px"):
            self.assertIn(part, text)
        self.assertNotIn("#ABCDEF", text, "read node_modules")
        self.assertNotIn("#FEDCBA", text, "read .env")

    def test_pdf(self):
        text = OUT["pdf"]
        for part in ("Helvetica-Bold  24pt  #FFFFFF", "Helvetica  12pt  #14122B", "line height 18", "300x120  #5B3DF5  radius 12", "2pt"):
            self.assertIn(part, text)
        self.assertTrue(os.path.exists(path("pdf/page-1.png")))


GOOD = {
    "tokens.md": """# Tokens

| Token | Value | Use | Source | Confidence |
|---|---|---|---|---|
| `--color-page` | `#F7F6FC` | Page | one.png, background | exact |
| `--color-text` | `#14122B` | Text | one.png, heading | exact |
| `--color-brand` | `#5B3DF5` | Buttons | one.png, button | exact |
| `--color-focus` | `var(--color-brand)` | Focus ring | user | proposed |
| `--radius-card` | `12px` | Cards | one.png, card | measured |
| `--font-sans` | `Arial, sans-serif` | All text | one.png, heading | estimated |
| `--text-title` | `40px` | Titles | one.png, heading | measured |

```css
:root { --color-page: #F7F6FC; --color-text: #14122B; --color-brand: #5B3DF5; --color-focus: var(--color-brand);
  --radius-card: 12px; --font-sans: Arial, sans-serif; --text-title: 40px; }
[data-theme="dark"] { --color-page: #100E1F; --color-text: #F3F1FF; }
```
""",
    "colors.md": """# Colours

| Text | Background | Ratio | Result | Mode |
|---|---|---|---|---|
| `--color-text` | `--color-page` | 16.98 | AAA | light |
| `--color-text` | `--color-page` | 17.05 | AAA | dark |
""",
    "typography.md": "# Typography\n\nTitles use `--text-title`.\n", "layout.md": "# Layout\n", "surfaces.md": "# Surfaces\n\nCards use `--radius-card` (12px).\n",
    "components.md": "# Components\n\nButton: `--color-brand` (#5B3DF5).\n", "README.md": "# Design system\n\nSee [tokens](tokens.md).\n",
}


class Checker(unittest.TestCase):
    longMessage = False

    def check(self, *extra, **changes):
        folder = tempfile.mkdtemp(dir=W)
        for name, text in {**GOOD, **{k.replace("_", "."): v for k, v in changes.items()}}.items():
            if text is not None:
                with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
                    f.write(text)
        return tool("check.mjs", folder, *extra, ok=False)

    def test_good_system_passes(self):
        out = self.check("--preview", path("preview.html"), "--reference", path("one.png"))
        self.assertIn("OK: no errors", out)
        self.assertIn("3 exact, 2 measured, 1 estimated, 1 proposed", out)
        with open(path("preview.html"), encoding="utf-8") as f:
            html = f.read()
        for part in ("--color-brand", "The quick brown fox", "border-radius:var(--radius-card)", "#100E1F"):
            self.assertIn(part, html)

    def test_mistakes_are_caught(self):
        t, c = GOOD["tokens.md"], GOOD["colors.md"]
        cases = {
            "tokens.md declares": dict(tokens_md=t.replace("| `#5B3DF5` |", "| `#5B3DF6` |")),
            "has confidence": dict(tokens_md=t.replace("| measured |", "| sure |", 1)),
            "has no source": dict(tokens_md=t.replace("one.png, button", "")),
            "no table row": dict(tokens_md=t.replace("--text-title: 40px;", "--text-title: 40px; --space-1: 4px;")),
            "never defined": dict(layout_md="Gap is `--space-9`."),
            "not the value of any token": dict(components_md="Button is #5B3DF7."),
            "is 16.98, not 15.2": dict(colors_md=c.replace("16.98", "15.2")),
            'should be marked "AAA"': dict(colors_md=c.replace("| AAA | light", "| AA | light")),
            "unfinished text": dict(layout_md="TODO"),
            "which does not exist": dict(README_md="[x](nothing.md)"),
            "layout.md is missing": dict(layout_md=None),
            "refers to itself": dict(tokens_md=t.replace("--color-brand: #5B3DF5;", "--color-brand: var(--color-focus);")),
            "exists only in": dict(tokens_md=t.replace('dark"] {', 'dark"] { --color-new: #FFFFFF;')),
        }
        with ThreadPoolExecutor(6) as pool:
            results = {message: pool.submit(self.check, **change) for message, change in cases.items()}
        for message, result in results.items():
            with self.subTest(message):
                self.assertIn(message, result.result())


if __name__ == "__main__":
    unittest.main()
