"""Measure a design from an image (PNG, JPEG, WebP, GIF, BMP).

  python image.py measure IMG [--scale 2] [--json OUT]   colours, boxes, text lines, spacing
  python image.py crop    IMG X Y W H OUT [--zoom 4]     enlarge an area to look at it closely
  python image.py probe   IMG X Y W H [--scale 2]        exact colours and ink size in one area
  python image.py font    IMG X Y W H "exact text" [--fonts "Inter,Roboto"] [--weights 400,600]
                                                         rank candidate fonts, estimate size
  python image.py compare REF REBUILD [OUT]              how close a rebuild is to the reference

Coordinates are always pixels of the original file. Sizes are divided by --scale, so
use --scale 2 for a 2x (retina) screenshot. Needs: pip install pillow numpy
"""
import argparse
import io
import json
import math
import os
import subprocess
import sys
import tempfile

try:
    import numpy as np
    from PIL import Image, ImageCms, ImageOps
except ImportError as error:
    python = "python" if os.name == "nt" else f"'{sys.executable}'"
    sys.exit(f"Missing package: {error.name}. Run: {python} -m pip install pillow numpy")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

LOSSY_TOLERANCE = 6


# ---------- colour ----------

def pack(rgb):
    rgb = rgb.astype(np.uint32)
    return (rgb[..., 0] << 16) | (rgb[..., 1] << 8) | rgb[..., 2]


def unpack(value):
    value = np.asarray(value, dtype=np.uint32)
    return np.stack([(value >> 16) & 255, (value >> 8) & 255, value & 255], axis=-1).astype(np.int32)


def to_hex(value):
    if not np.isscalar(value) and np.ndim(value) == 1:
        value = (int(value[0]) << 16) | (int(value[1]) << 8) | int(value[2])
    return f"#{int(value):06X}"


def linear(rgb):
    c = np.asarray(rgb, dtype=np.float64) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def oklab(rgb):
    c = linear(rgb)
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    l = np.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    m = np.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    s = np.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    return np.stack([
        0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
        1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
        0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s,
    ], axis=-1)


def luminance(rgb):
    return float(np.dot(linear(rgb), [0.2126, 0.7152, 0.0722]))


def contrast(a, b):
    hi, lo = sorted([luminance(a), luminance(b)], reverse=True)
    return (hi + 0.05) / (lo + 0.05)


# ---------- loading ----------

def load(path):
    image = Image.open(path)
    info = {"file": os.path.basename(path), "format": image.format, "notes": []}
    image = ImageOps.exif_transpose(image)
    icc = image.info.get("icc_profile")
    has_alpha = image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info
    alpha = None
    if has_alpha:
        image = image.convert("RGBA")
        alpha = np.asarray(image)[..., 3]
    if icc:
        # Screenshots from Macs and phones often carry a wide-gamut profile. Without this
        # conversion every colour read from the file would be slightly wrong.
        try:
            source = ImageCms.ImageCmsProfile(io.BytesIO(icc))
            name = ImageCms.getProfileDescription(source).strip()
            if "srgb" not in name.lower():
                base = image.convert("RGB")
                image = ImageCms.profileToProfile(base, source, ImageCms.createProfile("sRGB"), outputMode="RGB")
                info["notes"].append(f"Converted from colour profile '{name}' to sRGB; colours are within 1 or 2 levels.")
        except (ImageCms.PyCMSError, OSError):
            info["notes"].append("The colour profile could not be read; colours may be slightly off.")
    rgb = np.asarray(image.convert("RGB")).astype(np.int32)
    if alpha is not None and (alpha < 255).any():
        share = float((alpha < 255).mean())
        a = alpha[..., None] / 255
        rgb = np.rint(rgb * a + 255 * (1 - a)).astype(np.int32)
        info["notes"].append(f"{share:.0%} of the image is transparent; shown on white.")
    info["width"], info["height"] = rgb.shape[1], rgb.shape[0]
    info["lossy"] = is_lossy(info["format"], rgb)
    if info["lossy"]:
        info["notes"].append("Lossy compression: colours are accurate to a few levels, not exact. A PNG would be exact.")
    return rgb, info


def is_lossy(fmt, rgb):
    if fmt == "JPEG":
        return True
    if fmt in ("GIF", "BMP"):
        return False
    # A PNG made from a JPEG still has the noise. Flat areas give it away: neighbours differ
    # by one or two levels almost everywhere instead of being identical.
    step = np.abs(rgb[:, 1:] - rgb[:, :-1]).max(axis=-1)
    tiny, same = float(((step > 0) & (step <= 2)).mean()), float((step == 0).mean())
    return tiny > 0.15 and same < 0.75


# ---------- flat colours ----------

def solid_mask(rgb, tolerance=0):
    """True where a pixel matches its four neighbours, so edges, text blur and photos drop out."""
    h, w, _ = rgb.shape
    across = np.abs(rgb[:, 1:] - rgb[:, :-1]).max(axis=-1) <= tolerance
    down = np.abs(rgb[1:] - rgb[:-1]).max(axis=-1) <= tolerance
    mask = np.ones((h, w), bool)
    mask[:, 1:] &= across
    mask[:, :-1] &= across
    mask[1:] &= down
    mask[:-1] &= down
    return mask


def near_neighbours(packed):
    """Pairs of touching colours that differ by at most 3 levels, each pair once per direction."""
    pairs = []
    for a, b in ((packed[:, 1:], packed[:, :-1]), (packed[1:], packed[:-1])):
        differ = a != b
        a, b = a[differ], b[differ]
        close = np.abs(unpack(a) - unpack(b)).max(axis=-1) <= 3
        a, b = a[close].astype(np.uint64), b[close].astype(np.uint64)
        pairs += [np.unique((a << np.uint64(32)) | b), np.unique((b << np.uint64(32)) | a)]
    pairs = np.unique(np.concatenate(pairs))
    return (pairs >> np.uint64(32)).astype(np.uint32), (pairs & np.uint64(0xFFFFFFFF)).astype(np.uint32)


def flat_colors(rgb, lossy):
    """Flat colours with their share of the image. Edges, text blur, shadows and photos are left out."""
    total = rgb.shape[0] * rgb.shape[1]
    if lossy:
        mask = solid_mask(rgb, 4)
        packed = pack(rgb)
        values, counts = np.unique(packed[mask], return_counts=True)
        order = np.argsort(-counts)[:4000]
        values, counts = values[order], counts[order]
        levels, lab = unpack(values), oklab(unpack(values))
        cluster = np.full(len(values), -1)
        flats = []
        for i in range(len(values)):
            if cluster[i] >= 0:
                continue
            near = (np.linalg.norm(lab - lab[i], axis=1) < 0.02) & (cluster < 0)
            cluster[near] = len(flats)
            peak = near & (np.abs(levels - levels[i]).max(axis=1) <= 3)
            mean = np.rint(np.average(levels[peak], axis=0, weights=counts[peak])).astype(int)
            flats.append({"hex": to_hex(mean), "share": int(counts[near].sum()) / total})
        # Steps of a gradient run smoothly into the next step; a real flat colour ends at an edge.
        places = np.sort(values)
        found = np.clip(np.searchsorted(places, packed), 0, len(places) - 1)
        area = np.where(mask & (places[found] == packed), cluster[np.argsort(values)][found], -1)
        touching = {}
        for p, q in ((area[:, 1:], area[:, :-1]), (area[1:], area[:-1])):
            meet = (p != q) & (p >= 0) & (q >= 0)
            pairs, times = np.unique(np.sort(np.stack([p[meet], q[meet]]), axis=0), axis=1, return_counts=True)
            for (one, two), n in zip(pairs.T.tolist(), times.tolist()):
                if n >= 12:
                    touching.setdefault(one, set()).add(two)
                    touching.setdefault(two, set()).add(one)
        keep = [c for i, c in enumerate(flats) if c["share"] * total >= max(60, total * 0.0002)
                and not (c["share"] < 0.05 and len(touching.get(i, ())) >= 2 and c["share"] < 10 * max(flats[j]["share"] for j in touching[i]))]
        return sorted(keep, key=lambda c: -c["share"])[:40]

    packed = pack(rgb)
    mask = solid_mask(rgb)
    values, counts = np.unique(packed[mask], return_counts=True)
    if not len(values):
        return []
    # A step of a gradient or shadow is a thin band between two colours that are almost the same.
    # A real flat colour has at most one such neighbour, outweighs them all, or fills a deep area.
    deep = mask
    for _ in range(3):
        inner = deep.copy()
        inner[:, 1:] &= deep[:, :-1]
        inner[:, :-1] &= deep[:, 1:]
        inner[1:] &= deep[:-1]
        inner[:-1] &= deep[1:]
        deep = inner
    thick = dict(zip(*(v.tolist() for v in np.unique(packed[deep], return_counts=True))))
    everything, amounts = np.unique(packed, return_counts=True)
    first, second = near_neighbours(packed)
    weight = amounts[np.searchsorted(everything, second)]
    own = amounts[np.searchsorted(everything, first)]
    matters = weight >= 0.02 * own
    first, second, weight = first[matters], second[matters], weight[matters]
    # Very slow gradients have thick bands too: there, a lighter and a darker band both match in size.
    bands = {}
    for one, two in zip(first.tolist(), second.tolist()):
        if thick.get(one, 0) >= 40 and 0.2 * thick[one] <= thick.get(two, 0) <= 5 * thick[one]:
            bands.setdefault(one, set()).add(sum(unpack(two)) > sum(unpack(one)))
    total_near = dict(zip(*np.unique(first, return_counts=True))) if len(first) else {}
    order = np.argsort(first, kind="stable")
    starts = np.unique(first[order], return_index=True)
    heaviest = dict(zip(starts[0], np.maximum.reduceat(weight[order], starts[1]))) if len(first) else {}
    size = dict(zip(everything.tolist(), amounts.tolist()))
    flats = []
    for value, count in zip(values.tolist(), counts.tolist()):
        if count < 30 or len(bands.get(value, ())) == 2:
            continue
        surface = thick.get(value, 0) >= max(40, 0.05 * size[value])
        if not surface and total_near.get(value, 0) >= 2 and size[value] < 10 * heaviest[value]:
            continue
        flats.append({"hex": to_hex(value), "share": count / total})
    return sorted(flats, key=lambda c: -c["share"])[:60]


def soft_areas(rgb, info, flats, scale):
    """Gradients, photos and illustrations: areas made of many colours."""
    h, w, _ = rgb.shape
    packed = pack(rgb)
    limit = 24 if info["lossy"] else 2
    smooth_step = 10 if info["lossy"] else 6
    flat = np.isin(packed, np.array([int(c["hex"][1:], 16) for c in flats], dtype=np.uint32))
    across = np.abs(rgb[:, 1:] - rgb[:, :-1]).max(axis=-1)
    down = np.abs(rgb[1:] - rgb[:-1]).max(axis=-1)
    found = []
    # Gradients: neighbouring pixels are almost equal all the way through.
    labels, count = label(None, ~flat, across <= smooth_step, down <= smooth_step)
    x0, y0, x1, y1, area = bounds(labels, count)
    for i in np.flatnonzero((x1 - x0 >= 20 * scale) & (y1 - y0 >= 12 * scale) & (area > 0.6 * (x1 - x0) * (y1 - y0))):
        box = [int(x0[i]), int(y0[i]), int(x1[i]), int(y1[i])]
        inside = rgb[box[1]:box[3], box[0]:box[2]][labels[box[1]:box[3], box[0]:box[2]] == i]
        if info["lossy"] and (min(box[2] - box[0], box[3] - box[1]) < 48 * scale or np.ptp(np.percentile(inside, (5, 95), axis=0), axis=0).max() < 24):
            continue
        shades, amounts = np.unique(pack(inside), return_counts=True)
        if np.ptp(inside, axis=0).max() >= 8 and len(shades) >= 5 and amounts.max() < 0.5 * len(inside):
            found.append(("gradient", box))
    # Photos: almost every pixel in a tile has its own colour.
    size = 16
    rows, cols = h // size, w // size
    if rows >= 2 and cols >= 2:
        tiles = packed[:rows * size, :cols * size].reshape(rows, size, cols, size).swapaxes(1, 2).reshape(rows, cols, -1)
        distinct = (np.diff(np.sort(tiles, axis=-1), axis=-1) != 0).sum(axis=-1) + 1
        parts = rgb[:rows * size, :cols * size].reshape(rows, size, cols, size, 3).swapaxes(1, 2).reshape(rows, cols, -1, 3)
        reach = (parts.max(axis=2) - parts.min(axis=2)).max(axis=-1)
        busy = (distinct >= size * size * 0.42) & (reach > (60 if info["lossy"] else 12))
        labels, count = label(None, busy, busy[:, 1:] & busy[:, :-1], busy[1:] & busy[:-1])
        x0, y0, x1, y1, area = bounds(labels, count)
        for i in range(1, count + 1):
            box = [int(x0[i]) * size, int(y0[i]) * size, int(x1[i]) * size, int(y1[i]) * size]
            overlaps = any(box[0] < b[2] and b[0] < box[2] and box[1] < b[3] and b[1] < box[3] for _, b in found)
            least = 4 if info["lossy"] else 2
            if area[i] >= 6 and x1[i] - x0[i] >= least and y1[i] - y0[i] >= least and not overlaps:
                found.append(("photo or illustration", [max(0, box[0] - size), max(0, box[1] - size), min(w, box[2] + size), min(h, box[3] + size)]))
    results = []
    for kind, (a, b, c, d) in found:
        a, b, c, d = max(0, a - 3), max(0, b - 3), min(w, c + 3), min(h, d + 3)
        patch = packed[b:d, a:c]
        rim = np.concatenate([patch[0], patch[-1], patch[:, 0], patch[:, -1]])
        around, times = np.unique(rim, return_counts=True)
        radii = [0.0] * 4
        if times.max() > 0.5 * len(rim):
            # On a flat background the exact outline can be read from the pixels.
            outside = np.abs(rgb[b:d, a:c] - unpack(around[times.argmax()])).max(axis=-1) <= limit
            ys, xs = np.flatnonzero((~outside).mean(axis=1) > 0.3), np.flatnonzero((~outside).mean(axis=0) > 0.3)
            if len(ys) and len(xs):
                body = ~outside[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1]
                a, b, c, d = a + int(xs[0]), b + int(ys[0]), a + int(xs[-1]) + 1, b + int(ys[-1]) + 1
                radii = [corner_radius(body, 1.0), corner_radius(body[:, ::-1], 1.0),
                         corner_radius(body[::-1, ::-1], 1.0), corner_radius(body[::-1], 1.0)]
        rim_ = 0.05 if info["lossy"] else 0.01
        points = {"left": (rim_, 0.5), "middle": (0.5, 0.5), "right": (1 - rim_, 0.5), "top": (0.5, rim_), "bottom": (0.5, 1 - rim_)}
        colors = {n: to_hex(packed[min(d - 1, b + int((d - b) * v)), min(c - 1, a + int((c - a) * u))]) for n, (u, v) in points.items()}
        results.append({"box": [a, b, c - a, d - b], "kind": kind, "radii": radii, "colors": colors})
    return sorted(results, key=lambda s: -s["box"][2] * s["box"][3])[:20]


# ---------- shapes ----------

def label(values, active, across=None, down=None):
    """Connected areas. Returns a label per pixel (0 = none) and how many there are.

    Neighbours join when their values are equal, or where across and down say so.
    """
    h, w = active.shape
    across = values[:, 1:] == values[:, :-1] if across is None else across
    down = values[1:] == values[:-1] if down is None else down
    start = active.copy()
    start[:, 1:] &= ~(active[:, :-1] & across)
    runs = np.cumsum(start.ravel()).reshape(h, w)
    runs = np.where(active, runs, 0)
    count = int(runs.max()) if runs.size else 0
    if count == 0:
        return runs, 0
    touching = active[1:] & active[:-1] & down
    pairs = np.unique((runs[1:][touching].astype(np.uint64) << 32) | runs[:-1][touching].astype(np.uint64))
    low, high = (pairs & np.uint64(0xFFFFFFFF)).astype(np.int64), (pairs >> np.uint64(32)).astype(np.int64)
    parent = np.arange(count + 1)
    # Repeatedly pull each run down to the smallest run it touches.
    while True:
        a, b = parent[low], parent[high]
        smallest, largest = np.minimum(a, b), np.maximum(a, b)
        moving = smallest != largest
        if not moving.any():
            break
        np.minimum.at(parent, largest[moving], smallest[moving])
        while True:
            jumped = parent[parent]
            if (jumped == parent).all():
                break
            parent = jumped
    _, compact = np.unique(parent, return_inverse=True)
    result = compact.reshape(-1)[runs]
    return result, int(compact.max())


def bounds(labels, count):
    h, w = labels.shape
    flat = labels.ravel()
    used = np.flatnonzero(flat)
    ids = flat[used]
    ys, xs = np.divmod(used, w)
    x0 = np.full(count + 1, w)
    y0 = np.full(count + 1, h)
    x1 = np.full(count + 1, -1)
    y1 = np.full(count + 1, -1)
    np.minimum.at(x0, ids, xs)
    np.minimum.at(y0, ids, ys)
    np.maximum.at(x1, ids, xs)
    np.maximum.at(y1, ids, ys)
    return x0, y0, x1 + 1, y1 + 1, np.bincount(ids, minlength=count + 1)


def corner_radius(shape, edge=0.0):
    """Fit a circle to the top-left corner of a filled shape (a boolean array).

    edge=0: the shape holds only fully covered pixels. edge=1: it also holds partly covered ones.
    """
    limit = min(shape.shape) // 2
    if limit < 1:
        return 0.0
    rows = shape[:limit]
    inset = np.where(rows.any(axis=1), rows.argmax(axis=1), limit).astype(float)
    if inset[0] <= 0:
        return 0.0
    y = np.arange(limit) + edge
    radii = np.arange(0.5, limit + 0.51, 0.5)[:, None]
    curve = radii - np.sqrt(np.clip(radii ** 2 - (radii - y) ** 2, 0, None))
    ideal = np.where(y < radii, curve, 0)
    # A pixel that is more than about 99% covered already has the exact colour after rounding.
    ideal = np.floor(ideal) if edge else np.ceil(ideal - 0.12)
    errors = np.abs(ideal - inset).sum(axis=1)
    best = np.flatnonzero(errors <= errors.min() + 1e-9)
    return float(np.median(radii[best]))


def refine_radius(rgb, box, corner, rough):
    """Sharpen a corner radius with the blended edge pixels, which show how much of each is covered."""
    x, y, w, h = box
    size = int(rough) + 3
    if rough <= 0 or size * 2 > min(w, h):
        return rough
    left, top = corner in (0, 3), corner in (0, 1)
    patch = rgb[y if top else y + h - size:, x if left else x + w - size:][:size, :size].astype(float)
    patch = patch[:, ::1 if left else -1][::1 if top else -1]
    outside, inside = patch[0, 0], patch[-1, -1]
    axis = inside - outside
    if np.abs(axis).max() < 5:
        return rough
    covered = np.clip((patch - outside) @ axis / (axis @ axis), 0, 1)
    radius = math.sqrt(max(0.0, size * size - covered.sum()) / (1 - math.pi / 4))
    return radius if abs(radius - rough) <= 1.25 else rough


def border_around(packed, box, known):
    """A thin line of one colour hugging the box on at least three sides."""
    x, y, w, h = box
    height, width = packed.shape
    found = {}
    for side in range(4):
        long = w if side < 2 else h
        start, stop = int(long * 0.25), max(int(long * 0.25) + 1, int(long * 0.75))
        thickness, color = 0, None
        for step in range(1, 11):
            row = y - step if side == 0 else y + h - 1 + step
            col = x - step if side == 2 else x + w - 1 + step
            if side < 2 and not 0 <= row < height or side >= 2 and not 0 <= col < width:
                break
            line = packed[row, x + start:x + stop] if side < 2 else packed[y + start:y + stop, col]
            first = int(line[len(line) // 2])
            if (line == first).mean() < 0.9 or (color is not None and first != color):
                break
            color, thickness = first, step
        # Ten pixels of one colour is the background, not a border. And when the next pixel is almost
        # the same but not a flat colour either, this is the first step of a shadow or glow.
        fades = False
        if color is not None and thickness < 9 and color not in known:
            row = {0: y - thickness - 1, 1: y + h + thickness}.get(side, y + h // 2)
            col = {2: x - thickness - 1, 3: x + w + thickness}.get(side, x + w // 2)
            if 0 <= row < height and 0 <= col < width:
                beyond = int(packed[row, col])
                fades = beyond not in known and np.abs(unpack(beyond) - unpack(color)).max() <= 24
        if color is not None and thickness < 9 and not fades:
            found.setdefault((color, thickness), []).append(side)
    if not found:
        return None
    (color, thickness), sides = max(found.items(), key=lambda f: len(f[1]))
    return (color, thickness) if len(sides) >= 3 else None


def fit_shadow(rgb, box, scale):
    """Fit offset, blur, spread and colour of a box shadow to the pixels around a box."""
    x, y, w, h = box
    height, width, _ = rgb.shape
    reach = int(min(96 * scale, max(w, h)))
    cx, cy = x + w // 2, y + h // 2
    lines = {
        "top": rgb[max(0, y - reach):y, cx][::-1], "bottom": rgb[y + h:y + h + reach, cx],
        "left": rgb[cy, max(0, x - reach):x][::-1], "right": rgb[cy, x + w:x + w + reach],
    }
    profiles, base = {}, None
    for side, line in lines.items():
        if len(line) < 6:
            return None
        steps = np.abs(np.diff(line, axis=0)).max(axis=1)
        sharp = np.flatnonzero(steps > 10 + 14 / scale)
        line = line[:sharp[0] + 1] if len(sharp) else line
        # A shadow only fades. Stop where the line gets darker again: something else starts there.
        light = line.sum(axis=1)
        darker = np.flatnonzero(light < np.maximum.accumulate(light) - 6)
        line = line[:darker[0]] if len(darker) else line
        if len(line) < 6:
            return None
        profiles[side] = line.astype(float)
    ends = np.array([p[-1] for p in profiles.values()])
    base = ends[ends.sum(axis=1).argmax()]
    if (np.abs(ends - base).max() > 6):
        return None
    drop = {side: base - line for side, line in profiles.items()}
    edge = np.max([d[:3].mean(axis=0) for d in drop.values()], axis=0)
    if edge.max() < 3:
        return None
    channel = int(edge.argmax())
    observed = np.concatenate([d[:, channel] for d in drop.values()])
    depth = {side: np.arange(len(d)) + 0.5 for side, d in drop.items()}
    root = math.sqrt(2)
    erf = np.vectorize(math.erf)
    table = erf(np.linspace(-4, 4, 1601))

    def amount(distance, sigma):
        return 0.5 * (1 - np.interp(distance / (sigma * root), np.linspace(-4, 4, 1601), table))

    def span(near, far, sigma):
        # A box is finite, so a wide blur never reaches full strength in the middle.
        return amount(near, sigma) - amount(far, sigma)

    def model(dx, dy, blur, grow):
        sigma = max(0.3, blur / 2)
        tall, wide = h + 2 * grow, w + 2 * grow
        across, down = span(-wide / 2 + abs(dx), wide / 2 + abs(dx), sigma), span(-tall / 2 + abs(dy), tall / 2 + abs(dy), sigma)
        shift = {"top": -dy, "bottom": dy, "left": -dx, "right": dx}
        return np.concatenate([
            span(depth[s] - shift[s] - grow, depth[s] - shift[s] + (tall if s in ("top", "bottom") else wide) - grow, sigma)
            * (across if s in ("top", "bottom") else down) for s in profiles])

    def score(params):
        shape = model(*params)
        strength = float(shape @ observed) / max(1e-9, float(shape @ shape))
        return float(np.abs(shape * strength - observed).mean()), strength

    best = None
    for grow in (0, -2, -4, -6, -8, -12, 1, 2, 4):
        local = None
        for blur in (1, 2, 3, 4, 6, 8, 10, 12, 15, 16, 20, 24, 28, 30, 32, 40, 48, 50, 60, 64, 80):
            for dy in (0, 1, 2, 3, 4, 6, 8, 10, 12, 16, 20, 24, 25, 32):
                if dy > blur * 1.2 + 2:
                    continue
                params = (0, dy * scale, blur * scale, grow * scale)
                error, strength = score(params)
                if local is None or error < local[0]:
                    local = (error, params, strength)
        # Spread is only believed when it explains the pixels clearly better than none.
        if best is None or local[0] < best[0] * 0.7:
            best = local
    error, params, strength = best
    improving = True
    while improving:
        improving = False
        for i, size in ((0, 0.5), (1, 0.5), (2, 1)):
            for sign in (-1, 1):
                trial = list(params)
                trial[i] += sign * size * scale
                if trial[2] <= 0:
                    continue
                e, s = score(tuple(trial))
                if e < error * 0.985:
                    error, params, strength, improving = e, tuple(trial), s, True
    # Many colour and opacity pairs give the same pixels. Report the most transparent one.
    full = edge / max(1e-9, edge[channel]) * strength
    alpha = float(np.clip((full / np.maximum(base, 1)).max(), 0.01, 1))
    color = np.clip(np.rint(base - full / alpha), 0, 255).astype(int)
    if error > max(1.6, strength * 0.05):
        return {"unclear": True}
    dx, dy, blur, grow = (p / scale for p in params)
    return {"x": dx, "y": dy, "blur": blur, "spread": grow, "color": to_hex(color), "alpha": round(alpha, 3), "error": round(error, 2)}


def find_boxes(rgb, info, flats, scale):
    h, w, _ = rgb.shape
    table = np.array([[int(c["hex"][i:i + 2], 16) for i in (1, 3, 5)] for c in flats]).reshape(-1, 3)
    if not len(table):
        return []
    if info["lossy"]:
        best = np.full((h, w), 10 ** 6, dtype=np.int64)
        packed = np.zeros((h, w), dtype=np.uint32)
        for color in table:
            distance = np.abs(rgb - color).max(axis=-1)
            closer = distance < best
            best[closer] = distance[closer]
            packed[closer] = pack(color)
        active = best <= LOSSY_TOLERANCE
    else:
        packed = pack(rgb)
        active = np.isin(packed, pack(table))
        # The far end of a neighbour's shadow can tint an edge by one level. Count that as flat.
        rest = np.flatnonzero(~active)
        loose, flat_view, on = rgb.reshape(-1, 3)[rest], packed.reshape(-1), active.reshape(-1)
        for color in table:
            close = np.abs(loose - color).max(axis=1) <= 1
            flat_view[rest[close]] = pack(color)
            on[rest[close]] = True
    known = set(pack(table).tolist())
    labels, count = label(packed, active)
    x0, y0, x1, y1, area = bounds(labels, count)
    bw, bh = x1 - x0, y1 - y0
    candidates = np.flatnonzero((bw >= 10 * scale) & (bh >= 8 * scale) & (area >= 40))
    candidates = candidates[np.argsort(-(bw * bh)[candidates])][:3000]
    boxes = []
    for i in candidates:
        a, b, c, d = int(x0[i]), int(y0[i]), int(x1[i]), int(y1[i])
        part = labels[b:d, a:c] == i
        small = min(c - a, d - b)
        filled = np.maximum.accumulate(part, axis=1) & np.maximum.accumulate(part[:, ::-1], axis=1)[:, ::-1]
        solidity = float(filled.mean())
        # Straight sides mean a box. A pill or circle has short sides but still a full body.
        sides = [part[0].mean(), part[-1].mean(), part[:, 0].mean(), part[:, -1].mean()]
        radii = [corner_radius(filled), corner_radius(filled[:, ::-1]),
                 corner_radius(filled[::-1, ::-1]), corner_radius(filled[::-1])]
        round_ends = min(radii) >= small / 2 - 1.5 * scale and solidity > 0.74
        # Large corners leave shorter straight sides, so expect less of each side then.
        r = float(np.median(radii))
        least = [0.75 * max(0.0, 1 - 2 * r / side) for side in (c - a, c - a, d - b, d - b)]
        straight = all(s >= max(0.12, e) for s, e in zip(sides, least)) and max(radii) - min(radii) <= max(3 * scale, 0.2 * r)
        if solidity < 0.75 or not (min(sides) >= 0.4 or round_ends or straight):
            continue
        if small < 32 * scale and max(radii) - min(radii) > 2 * scale:
            continue
        box = {"box": [a, b, c - a, d - b], "fill": to_hex(int(packed[b:d, a:c][part][0])), "radii": radii}
        whole = c - a >= w * 0.98 and d - b >= h * 0.98
        edge = None if whole else border_around(packed if not info["lossy"] else np.where(active, packed, 0xFFFFFFFF), box["box"], known)
        if edge and edge[0] != 0xFFFFFFFF:
            color, t = edge
            box["border"] = {"color": to_hex(color), "width": t}
            box["box"] = [a - t, b - t, c - a + 2 * t, d - b + 2 * t]
            box["radii"] = [r + t if r > 0 else 0.0 for r in radii]
        elif not whole and not info["lossy"]:
            box["radii"] = [refine_radius(rgb, box["box"], corner, r) for corner, r in enumerate(radii)]
        boxes.append(box)
    # A thick border is also found as a shape of its own, the same size as the box it frames.
    framed = {tuple(b["box"]) for b in boxes if "border" in b}
    boxes = [b for b in boxes if "border" in b or tuple(b["box"]) not in framed]
    if not info["lossy"]:
        for box in boxes:
            _, _, bw_, bh_ = box["box"]
            if min(bw_, bh_) >= 20 * scale and not (bw_ >= w * 0.98 and bh_ >= h * 0.98):
                shadow = fit_shadow(rgb, box["box"], scale)
                if shadow:
                    box["shadow"] = shadow
    boxes.sort(key=lambda b: (b["box"][1] // 4, b["box"][0]))
    return boxes


# ---------- text ----------

def spread(mask, across, down):
    out = mask.copy()
    for i in range(1, across + 1):
        out[:, i:] |= mask[:, :-i]
        out[:, :-i] |= mask[:, i:]
    base = out.copy()
    for i in range(1, down + 1):
        out[i:] |= base[:-i]
        out[:-i] |= base[i:]
    return out


def ink(area, background=None, lossy=False):
    """Background, text colour and coverage (0 to 1) for one patch of text."""
    packed = pack(area)
    if background is None:
        values, counts = np.unique(packed, return_counts=True)
        background = unpack(values[counts.argmax()])
    delta = area - background
    distance = np.abs(delta).sum(axis=-1)
    if distance.max() < 24:
        return background, None, None, 0
    if lossy:
        far = distance >= np.percentile(distance[distance >= 24], 90) * 0.9
        foreground, counts = np.rint(np.median(area[far], axis=0)).astype(np.int32), np.array([0])
    else:
        far = distance >= distance.max() * 0.97
        values, counts = np.unique(packed[far], return_counts=True)
        foreground = unpack(values[counts.argmax()])
    axis = (foreground - background).astype(float)
    coverage = np.clip((delta @ axis) / max(1.0, float(axis @ axis)), 0, 1)
    return background, foreground, coverage, int(counts.max())


def trim(coverage, threshold=0.35):
    rows, cols = np.flatnonzero((coverage > threshold).any(axis=1)), np.flatnonzero((coverage > threshold).any(axis=0))
    if len(rows) == 0:
        return None
    return int(cols[0]), int(rows[0]), int(cols[-1] + 1), int(rows[-1] + 1)


def find_text(rgb, info, scale, boxes):
    edges = ~solid_mask(rgb, 10 if info["lossy"] else 2)
    reach = max(4, int(round(6 * scale)))
    joined = spread(edges, reach, 1)
    labels, count = label(np.zeros(joined.shape, np.uint8), joined)
    x0, y0, x1, y1, _ = bounds(labels, count)
    outlines = np.array([b["box"] for b in boxes]).reshape(-1, 4)
    lines = []
    for i in range(1, count + 1):
        a, b, c, d = int(x0[i]) + reach, int(y0[i]) + 1, int(x1[i]) - reach, int(y1[i]) - 1
        bw, bh = c - a, d - b
        if not (5 * scale <= bh <= 140 * scale and bw >= 4 * scale):
            continue
        area = rgb[b:d, a:c]
        background, foreground, coverage, support = ink(area, lossy=info["lossy"])
        box = trim(coverage) if foreground is not None else None
        if box is None:
            continue
        drawn = [a + box[0], b + box[1], box[2] - box[0], box[3] - box[1]]
        if len(outlines) and (np.abs(outlines - drawn).max(axis=1) <= 4 * scale).any():
            continue  # the outline of a box, not letters
        filled = float((coverage > 0.5).mean())
        flips = float(np.abs(np.diff((coverage > 0.5).astype(int), axis=1)).sum(axis=1).mean()) / max(1, bw / bh)
        if not (0.05 < filled < 0.62) or flips < 0.6 or len(np.unique(pack(area))) > max(400, area.size / 12):
            continue
        lines.append({"box": [a + box[0], b + box[1], box[2] - box[0], box[3] - box[1]],
                      "color": to_hex(foreground), "on": to_hex(background),
                      # How much of the letters has exactly this colour. Low means blended edges only.
                      "solid": round(support / max(1, int((coverage > 0.5).sum())), 3)})
    # Thin strokes may never reach their full colour, so they can read a little too pale. If a
    # stronger line on the same background lies in the same direction, mention it as a possibility.
    rgbs = [[np.array([int(t[k][i:i + 2], 16) for i in (1, 3, 5)], float) for k in ("color", "on")] for t in lines]
    for line, (color, on) in zip(lines, rgbs):
        reachs = []
        if line["solid"] >= 0.12:
            continue
        for other, (color2, on2) in zip(lines, rgbs):
            axis = color2 - on
            if other["on"] != line["on"] or other["color"] == line["color"] or other["solid"] < 0.12 or not axis.any():
                continue
            along = float((color - on) @ axis / (axis @ axis))
            if 0.9 <= along < 1 and np.abs(on + along * axis - color).max() <= 4:
                reachs.append((along, other["color"]))
        if reachs:
            line["maybe"] = min(reachs)[1]
    for line in lines:
        pair = [np.array([int(line[k][i:i + 2], 16) for i in (1, 3, 5)]) for k in ("color", "on")]
        line["contrast"] = round(contrast(*pair), 2)
    lines.sort(key=lambda t: (t["box"][1] // 6, t["box"][0]))
    return lines


def without_letters(boxes, lines):
    """Drop boxes that are really the inside of a large letter."""
    def letter(b):
        x, y, w, h = b["box"]
        return any(x >= p - 1 and y >= q - 1 and x + w <= p + r + 1 and y + h <= q + s + 1 for p, q, r, s in (t["box"] for t in lines))
    return [b for b in boxes if not letter(b)]


# ---------- spacing ----------

def spacing(boxes, scale):
    def inside(a, b):
        return (a[0] >= b[0] and a[1] >= b[1] and a[0] + a[2] <= b[0] + b[2] and a[1] + a[3] <= b[1] + b[3]
                and a[2] * a[3] < b[2] * b[3])

    rects = [b["box"] for b in boxes][:400]
    lines = [b.get("border", {}).get("width", 0) for b in boxes][:400]
    children = {}
    for i, r in enumerate(rects):
        holders = [j for j, o in enumerate(rects) if j != i and inside(r, o)]
        parent = min(holders, key=lambda j: rects[j][2] * rects[j][3], default=None)
        children.setdefault(parent, []).append(i)
    gaps, insets = {}, {}
    for parent, ids in children.items():
        for i in ids:
            x, y, w, h = rects[i]
            right = [rects[j][0] - (x + w) for j in ids if rects[j][0] >= x + w
                     and min(y + h, rects[j][1] + rects[j][3]) - max(y, rects[j][1]) > 0.5 * min(h, rects[j][3])]
            below = [rects[j][1] - (y + h) for j in ids if rects[j][1] >= y + h
                     and min(x + w, rects[j][0] + rects[j][2]) - max(x, rects[j][0]) > 0.5 * min(w, rects[j][2])]
            for found, name in ((right, "horizontal"), (below, "vertical")):
                if found and 0 < min(found) <= 160 * scale:
                    key = (name, min(found) / scale)
                    gaps[key] = gaps.get(key, 0) + 1
        if parent is not None:
            px, py, pw, ph = rects[parent]
            edge = {
                "left": min(rects[i][0] for i in ids) - px, "top": min(rects[i][1] for i in ids) - py,
                "right": px + pw - max(rects[i][0] + rects[i][2] for i in ids),
                "bottom": py + ph - max(rects[i][1] + rects[i][3] for i in ids),
            }
            for side, value in edge.items():
                value -= lines[parent]
                if 0 < value <= 160 * scale:
                    insets[value / scale] = insets.get(value / scale, 0) + 1
    return (sorted(([k[0], k[1], n] for k, n in gaps.items()), key=lambda g: -g[2])[:24],
            sorted(([k, n] for k, n in insets.items()), key=lambda g: -g[1])[:24])


# ---------- commands ----------

def number(value):
    return f"{value:.1f}".rstrip("0").rstrip(".")


def radius_text(radii, box, scale):
    limit = min(box[2], box[3]) / 2
    if min(radii) >= limit - 1.5 and limit >= 4:
        return "full"
    spread_ = max(radii) - min(radii)
    if spread_ <= 1.5:
        return number(float(np.median(radii)) / scale)
    return "/".join(number(r / scale) for r in radii)


def shadow_text(shadow):
    if "unclear" in shadow:
        return "present, but layered or unusual: judge it by eye"
    r, g, b = (int(shadow["color"][i:i + 2], 16) for i in (1, 3, 5))
    values = " ".join(f"{number(shadow[k])}px" for k in ("x", "y", "blur", "spread"))
    return f"about {values} rgba({r}, {g}, {b}, {shadow['alpha']:.2f})"


def measure(args):
    rgb, info = load(args.image)
    s = args.scale
    flats = flat_colors(rgb, info["lossy"])
    soft = soft_areas(rgb, info, flats, s)
    boxes = find_boxes(rgb, info, flats, s)
    lines = find_text(rgb, info, s, boxes)
    boxes = without_letters(boxes, lines)
    gaps, insets = spacing(boxes + soft, s)
    print(f"# {info['file']}: {info['width']}x{info['height']} px, {info['format']}, scale {number(s)}")
    for note in info["notes"]:
        print("NOTE", note)
    widths = [b["border"]["width"] for b in boxes if "border" in b]
    sizes = [v for b in boxes for v in b["box"][2:]]
    if s == 1 and len(sizes) >= 8 and np.mean([v % 2 == 0 for v in sizes]) > 0.92 and widths and min(widths) == 2:
        print("NOTE This looks like a 2x screenshot (even sizes, 2 px hairlines). Rerun with --scale 2.")
    accuracy = "within a few levels" if info["lossy"] else "exact"
    print(f"\n## Flat colours ({accuracy}; share of image)")
    for c in flats:
        print(f"{c['hex']}  {c['share']:.2%}")
    hairlines = {}
    for box in boxes:
        if "border" in box:
            hairlines[box["border"]["color"]] = hairlines.get(box["border"]["color"], 0) + 1
    if hairlines:
        print("borders: " + ", ".join(f"{c} x{n}" for c, n in sorted(hairlines.items(), key=lambda b: -b[1])))
    if soft:
        print("\n## Gradients and pictures (look at each)")
        for area in soft:
            print(f"{area['kind']}  {number(area['box'][2] / s)}x{number(area['box'][3] / s)} at {area['box'][:2]}  radius {'not readable in a lossy file' if info['lossy'] else radius_text(area['radii'], area['box'], s)}  "
                  + "  ".join(f"{k} {v}" for k, v in area["colors"].items()))
    print("\n## Boxes (position in file px; size, radius and border in design px)")
    groups = {}
    for b in boxes:
        key = (number(b["box"][3] / s), b["fill"], radius_text(b["radii"], b["box"], s),
               f"{number(b['border']['width'] / s)}px {b['border']['color']}" if "border" in b else "none",
               shadow_text(b["shadow"]) if "shadow" in b else "")
        groups.setdefault(key, []).append(b)
    for (height, fill, radius, border, shadow), found in sorted(groups.items(), key=lambda g: (g[1][0]["box"][1], g[1][0]["box"][0]))[:80]:
        first = found[0]
        size = sorted({number(b["box"][2] / s) for b in found}, key=float)
        width = size[0] if len(size) == 1 else f"{size[0]}..{size[-1]}"
        print(f"x{len(found)}  {width}x{height}  fill {fill}  radius {radius}  border {border}  first at {first['box'][:2]}"
              + (f"  shadow {shadow}" if shadow else ""))
    print("\n## Text lines (ink = visible glyph height in design px, not font size)")
    for t in lines[:90]:
        x, y, w, h = t["box"]
        sure = f"  (thin strokes: could be the {t['maybe']} used elsewhere)" if "maybe" in t else "" if t["solid"] >= 0.12 else "  (thin strokes: colour is approximate)"
        print(f"box {t['box']}  ink {number(h / s)}  {t['color']} on {t['on']}  contrast {t['contrast']}{sure}")
    print("\n## Gaps between neighbouring boxes (direction, px, times)")
    print("; ".join(f"{d} {number(v)} x{n}" for d, v, n in gaps) or "none found")
    print("\n## Insets from a box to the boxes inside it (px, times)")
    print("; ".join(f"{number(v)} x{n}" for v, n in insets) or "none found")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as out:
            json.dump({"info": info, "scale": s, "colors": flats, "soft": soft, "boxes": boxes,
                       "text": lines, "gaps": gaps, "insets": insets}, out, indent=1)
        print(f"\nFull data: {args.json}")


def cut(rgb, args):
    h, w, _ = rgb.shape
    x, y = max(0, args.x), max(0, args.y)
    area = rgb[y:min(h, y + args.h), x:min(w, x + args.w)]
    if area.size == 0:
        sys.exit(f"That area is outside the {w}x{h} image.")
    return area


def crop(args):
    rgb, _ = load(args.image)
    area = Image.fromarray(cut(rgb, args).astype(np.uint8))
    area.resize((area.width * args.zoom, area.height * args.zoom), Image.NEAREST).save(args.out)
    print(f"{args.out}  {area.width}x{area.height} px at {args.zoom}x")


def probe(args):
    rgb, info = load(args.image)
    area = cut(rgb, args)
    values, counts = np.unique(pack(area), return_counts=True)
    order = np.argsort(-counts)[:10]
    print("colours:", ", ".join(f"{to_hex(values[i])} {counts[i] / counts.sum():.1%}" for i in order))
    background, foreground, coverage, support = ink(area, lossy=info["lossy"])
    if foreground is None:
        print("one flat colour, nothing drawn on it")
        return
    print(f"drawn colour {to_hex(foreground)} on {to_hex(background)}, contrast {contrast(foreground, background):.2f}, "
          f"seen in {support} pixels" + (" (few: approximate)" if support < 6 else ""))
    box = trim(coverage)
    print(f"ink box: x {args.x + box[0]} y {args.y + box[1]} size {number((box[2] - box[0]) / args.scale)}x{number((box[3] - box[1]) / args.scale)} px")
    rows = (coverage > 0.35).any(axis=1)
    edges = np.flatnonzero(np.diff(np.concatenate([[0], rows.astype(int), [0]])))
    lines = [(int(a), int(b)) for a, b in zip(edges[::2], edges[1::2]) if b - a >= 3]
    if len(lines) > 1:
        # The densest row jump marks the baseline, which does not move with descenders.
        base = []
        for a, b in lines:
            weight = (coverage[a:b] > 0.5).sum(axis=1).astype(float)
            drop = weight[:-1] - weight[1:] if len(weight) > 1 else weight
            base.append(a + int(drop.argmax()) + 1)
        steps = [round((q - p) / args.scale, 1) for p, q in zip(base, base[1:])]
        print(f"{len(lines)} lines, baseline to baseline: {', '.join(map(number, steps))} px (this is the line height)")


def font(args):
    """Render the same text in candidate fonts with Chrome and rank them by shape."""
    rgb, _ = load(args.image)
    _, foreground, coverage, _ = ink(cut(rgb, args))
    box = trim(coverage) if foreground is not None else None
    if box is None:
        sys.exit("No text found in that area.")
    target = coverage[box[1]:box[3], box[0]:box[2]]
    if target.shape[0] < 9 * args.scale:
        print("NOTE Small text: the ranking is weak. Use the largest line in this font.")
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web.mjs")
    with tempfile.TemporaryDirectory() as folder:
        command = [args.runtime, script, "fonts", args.text, "--fonts", args.fonts, "--weights", args.weights, "--out", folder]
        run = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", timeout=180)
        if run.returncode:
            sys.exit(f"Could not render fonts: {run.stderr.strip() or run.stdout.strip()}")
        results, items = [], json.loads(run.stdout)
        missing = sorted({i["font"] for i in items if not i["loaded"]})
        if missing:
            print(f"NOTE Not compared, because they could not be loaded: {', '.join(missing)}")
        for item in items:
            if not item["loaded"]:
                continue
            sample, _ = load(os.path.join(folder, item["file"]))
            _, _, drawn, _ = ink(sample, np.array([255, 255, 255]))
            if drawn is None:
                continue
            a, b, c, d = trim(drawn)
            glyphs = drawn[b:d, a:c]
            size = item["size"] * target.shape[0] / glyphs.shape[0]
            width = glyphs.shape[1] * target.shape[0] / glyphs.shape[0]
            stretch = target.shape[1] / width
            fitted = np.asarray(Image.fromarray((glyphs * 255).astype(np.uint8)).resize(
                (target.shape[1], target.shape[0]), Image.BOX), dtype=float) / 255
            overlap = np.minimum(fitted, target).sum() / max(1e-6, np.maximum(fitted, target).sum())
            letters = max(1, len(args.text) - 1)
            results.append({
                "font": item["font"], "weight": item["weight"], "size": size / args.scale,
                "tracking": (target.shape[1] - width) / letters / size,
                "score": float(overlap) * (1 - min(0.6, abs(1 - stretch) * 2)),
            })
    if not results:
        sys.exit("None of the candidate fonts could be loaded.")
    results.sort(key=lambda r: -r["score"])
    twins = [r["weight"] for r in results if r["font"] == results[0]["font"] and abs(r["score"] - results[0]["score"]) < 1e-6]
    if len(twins) > 1:
        print(f"NOTE {results[0]['font']} looks the same at weights {', '.join(map(str, sorted(twins)))} here, so the weight is one of these.")
    print("score  font  weight  size  letter-spacing")
    for r in results[:10]:
        print(f"{r['score']:.3f}  {r['font']}  {r['weight']}  {r['size']:.1f}px  {r['tracking']:+.3f}em")
    best = results[0]
    other = next((r for r in results if r["font"] != best["font"]), None)
    lead = best["score"] - (other["score"] if other else 0)
    if best["score"] < 0.6:
        print("VERDICT no candidate matches well; name the font as unknown or try others")
    elif lead < 0.04:
        print(f"VERDICT too close to call between {best['font']} and {other['font']}; look at distinctive letters")
    else:
        print(f"VERDICT {best['font']} is the best match among these candidates (a likeness, not proof)")


def compare(args):
    (a, _), (b, _) = load(args.reference), load(args.rebuild)
    if a.shape != b.shape:
        print(f"SIZE DIFFERS: reference {a.shape[1]}x{a.shape[0]}, rebuild {b.shape[1]}x{b.shape[0]}; comparing the shared area")
    h, w = min(a.shape[0], b.shape[0]), min(a.shape[1], b.shape[1])
    a, b = a[:h, :w], b[:h, :w]
    difference = np.linalg.norm(oklab(a) - oklab(b), axis=-1)
    visible = difference > 0.03
    print(f"visibly different pixels: {visible.mean():.2%}   average colour difference: {difference.mean() * 100:.2f} (under 2 is hard to see)")
    size = max(24, min(h, w) // 8)
    tiles = [(float(visible[y:y + size, x:x + size].mean()), x, y) for y in range(0, h, size) for x in range(0, w, size)]
    for share, x, y in [t for t in sorted(tiles, reverse=True)[:6] if t[0] > 0]:
        print(f"  {share:.1%} different in the {size}px tile at {x},{y}")
    if args.out:
        heat = np.stack([np.full((h, w), 255), 255 - np.clip(difference * 1500, 0, 255), 255 - np.clip(difference * 1500, 0, 255)], axis=-1)
        gap = np.full((h, 8, 3), 128)
        sheet = np.concatenate([a, gap, b, gap, heat], axis=1).astype(np.uint8)
        Image.fromarray(sheet).save(args.out)
        print(f"{args.out}: reference, rebuild, differences in red")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)

    def area(name):
        p = commands.add_parser(name)
        p.add_argument("image")
        for axis in "xywh":
            p.add_argument(axis, type=int)
        return p

    p = commands.add_parser("measure")
    p.add_argument("image")
    p.add_argument("--scale", type=float, default=1)
    p.add_argument("--json")
    p.set_defaults(run=measure)
    p = area("crop")
    p.add_argument("out")
    p.add_argument("--zoom", type=int, default=4)
    p.set_defaults(run=crop)
    p = area("probe")
    p.add_argument("--scale", type=float, default=1)
    p.set_defaults(run=probe)
    p = area("font")
    p.add_argument("text")
    p.add_argument("--fonts", default="Inter,Roboto,Open Sans,Lato,Montserrat,Poppins,DM Sans,Manrope,Work Sans,Plus Jakarta Sans,"
                                      "Nunito Sans,Source Sans 3,IBM Plex Sans,Figtree,Outfit,Geist,Arial,Segoe UI")
    p.add_argument("--weights", default="400,500,600,700")
    p.add_argument("--scale", type=float, default=1)
    p.add_argument("--runtime", default="node", help="node (22 or newer) or bun")
    p.set_defaults(run=font)
    p = commands.add_parser("compare")
    p.add_argument("reference")
    p.add_argument("rebuild")
    p.add_argument("out", nargs="?")
    p.set_defaults(run=compare)
    args = parser.parse_args()
    if getattr(args, "scale", 1) <= 0:
        parser.error("--scale must be above 0")
    args.run(args)


if __name__ == "__main__":
    main()
