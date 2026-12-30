"""Measure a design from a PDF: real fonts, sizes, colours and shapes, read from the file itself.

  python pdf.py FILE --out DIR [--pages 1-5] [--password PW]

Also saves each page as a PNG to look at. Needs: pip install pymupdf
"""
import argparse
import json
import os
import sys
from collections import Counter, defaultdict

try:
    import pymupdf
except ImportError:
    python = "python" if os.name == "nt" else f"'{sys.executable}'"
    sys.exit(f"Missing package: pymupdf. Run: {python} -m pip install pymupdf")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def to_hex(color):
    if color is None:
        return None
    if isinstance(color, int):
        return f"#{color:06X}"
    return "#" + "".join(f"{round(max(0, min(1, c)) * 255):02X}" for c in color)


def number(value):
    return f"{value:.1f}".rstrip("0").rstrip(".")


def page_range(text, total):
    if not text:
        return range(total)
    pages = set()
    for part in text.split(","):
        first, _, last = part.partition("-")
        pages.update(range(int(first) - 1, int(last or first)))
    return sorted(p for p in pages if 0 <= p < total)


def corner(drawing):
    """Radius of a rounded rectangle, from the first curve in its path."""
    for item in drawing["items"]:
        if item[0] == "c":
            return max(abs(item[4].x - item[1].x), abs(item[4].y - item[1].y))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file")
    parser.add_argument("--out", required=True)
    parser.add_argument("--pages")
    parser.add_argument("--password")
    args = parser.parse_args()
    os.makedirs(args.out, exist_ok=True)
    document = pymupdf.open(args.file)
    if document.needs_pass and not document.authenticate(args.password or ""):
        sys.exit("This PDF is locked. Pass its password with --password.")
    pages = page_range(args.pages, len(document))
    if not pages:
        sys.exit(f"No such pages; the file has {len(document)}.")

    styles, samples = Counter(), {}
    fills, strokes, shapes, leading = Counter(), Counter(), Counter(), defaultdict(Counter)
    pictures, sizes, shots, spaces = 0, Counter(), [], set()
    for index in pages:
        page = document[index]
        sizes[f"{number(page.rect.width)}x{number(page.rect.height)} pt"] += 1
        area = page.rect.width * page.rect.height
        previous = None
        for block in page.get_text("dict")["blocks"]:
            if block["type"] == 1:
                pictures += 1
                continue
            for line in block["lines"]:
                spans = [s for s in line["spans"] if s["text"].strip()]
                for span in spans:
                    name = span["font"].split("+")[-1]
                    key = (name, round(span["size"], 1), to_hex(span["color"]))
                    styles[key] += len(span["text"].strip())
                    samples.setdefault(key, span["text"].strip()[:50])
                if spans:
                    main_span = max(spans, key=lambda s: len(s["text"]))
                    here = (main_span["font"], round(main_span["size"], 1), main_span["origin"][1], main_span["origin"][0])
                    step = here[2] - previous[2] if previous else 0
                    # Next line of the same paragraph: same style, same left edge, a normal distance down.
                    if previous and previous[:2] == here[:2] and abs(previous[3] - here[3]) < 2 and 0.8 * here[1] < step < 2.2 * here[1]:
                        leading[(here[0].split("+")[-1], here[1])][round(here[2] - previous[2], 1)] += 1
                    previous = here
        for drawing in page.get_drawings():
            rect = drawing["rect"]
            size = abs(rect.width * rect.height)
            if drawing.get("fill"):
                fills[to_hex(drawing["fill"])] += size / area
            if drawing.get("color") and drawing.get("width"):
                strokes[(to_hex(drawing["color"]), number(drawing["width"]))] += 1
            if rect.width >= 12 and rect.height >= 8 and size < area * 0.95:
                shapes[(number(rect.width), number(rect.height), to_hex(drawing.get("fill")) or "no fill", number(corner(drawing)))] += 1
        for item in page.get_images(full=True):
            spaces.add(item[5])
        shot = os.path.join(args.out, f"page-{index + 1}.png")
        page.get_pixmap(matrix=pymupdf.Matrix(2, 2)).save(shot)
        shots.append(shot)

    print(f"# {os.path.basename(args.file)}: {len(document)} pages, {len(pages)} read, {', '.join(f'{s} x{n}' for s, n in sizes.items())}")
    print("Sizes are in points. 1 pt is 1 px in a PDF exported from a design tool; in print, 1 pt is 1.333 px.")
    if not styles:
        print("NOTE No real text: the pages are pictures or outlined letters. Measure the PNG files with image.py --scale 2.")
    if any("CMYK" in (s or "") for s in spaces):
        print("NOTE CMYK images found; screen colours are a conversion.")
    fonts = sorted({f"{f[3]} ({'embedded' if f[1] not in ('n/a', '') else 'not embedded'})" for i in pages for f in document[i].get_fonts()})
    print("\n## Fonts\n" + ("\n".join(f.split("+")[-1] for f in fonts) or "none"))
    print("\n## Text styles (font, size, colour, characters)")
    for key, count in styles.most_common(40):
        steps = leading.get(key[:2])
        print(f"{key[0]}  {number(key[1])}pt  {key[2]}  {count} chars"
              + (f"  line height {number(steps.most_common(1)[0][0])}" if steps else "") + f'  "{samples[key]}"')
    print("\n## Fill colours (share of a page, summed)")
    for color, share in fills.most_common(24):
        print(f"{color}  {share:.2f}")
    print("\n## Lines (colour, width, times)")
    for (color, width), count in strokes.most_common(14):
        print(f"{color}  {width}pt  x{count}")
    print("\n## Shapes (size, fill, corner radius, times)")
    for (w, h, fill, radius), count in shapes.most_common(36):
        print(f"{w}x{h}  {fill}  radius {radius}  x{count}")
    print(f"\npictures: {pictures}")
    print("pages to look at:", ", ".join(shots[:30]))
    data = os.path.join(args.out, "pdf.json")
    with open(data, "w", encoding="utf-8") as out:
        json.dump({"styles": [[*k, n, samples[k]] for k, n in styles.most_common()], "fills": fills.most_common(),
                   "strokes": [[*k, n] for k, n in strokes.most_common()], "shapes": [[*k, n] for k, n in shapes.most_common()]}, out, indent=1)
    print("Full data:", data)


if __name__ == "__main__":
    main()
