"""
eval/gen_labels.py — Draw the synthetic label images and write eval/expected.json.

    python eval/gen_labels.py

Writes 20 evaluation labels to eval/images/ (label-01.png … label-20.png) and
the six scenario bottles to web/assets/ (bottle-1.png … bottle-6.png, §11.3).
The images are committed, so the evaluation can be re-run without this script.

Rules for the images (PLAN-M1 section 0, R8–R10):
- Nothing in an image or a file name gives the answer away. The category and
  the expected answer are only in eval/expected.json.
- Hidden letters are never drawn. Their width is measured, and a patch is
  drawn where they would be.
- A blurred name is blurred until a person cannot read it.

All labels are synthetic. No real prescription or person is shown.
"""

import json
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
IMAGES_DIR = ROOT / "eval" / "images"
BOTTLES_DIR = ROOT / "web" / "assets"
EXPECTED_PATH = ROOT / "eval" / "expected.json"

WIDTH, HEIGHT = 1000, 520
BOTTLE = (216, 118, 40)        # the bottle behind the label
PAPER = (253, 253, 249)
INK = (12, 12, 12)
LEFT = 90
NAME_TOP = 232                 # top of the medicine-name line
NAME_SIZE = 70
MAX_NAME_WIDTH = 820

_BOLD = [
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]
_REGULAR = [
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "C:/Windows/Fonts/arial.ttf",
]
_HAND = [
    "/System/Library/Fonts/Supplemental/Bradley Hand Bold.ttf",
    "/System/Library/Fonts/MarkerFelt.ttc",
    "/System/Library/Fonts/Supplemental/Comic Sans MS.ttf",
    "C:/Windows/Fonts/segoepr.ttf",
]


def font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont:
    for path in candidates:
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size)


# ---------------------------------------------------------------------------
# The label set. `parts` is the medicine name, in order: a plain string is
# drawn; ("hide", letters, patch) is measured and covered, never drawn.
# `rest` is what follows the name on the same line.
# ---------------------------------------------------------------------------

def hide(letters: str, patch: str):
    return ("hide", letters, patch)


LABELS = [
    # Clear printed labels
    dict(n=1, category="clear", parts=["FUROSEMIDE"], rest="20 MG", expect="furosemide"),
    dict(n=2, category="clear", parts=["QUETIAPINE"], rest="25 MG", expect="quetiapine"),
    dict(n=3, category="clear", parts=["SERTRALINE"], rest="50 MG", expect="sertraline"),
    dict(n=4, category="clear", parts=["LOSARTAN"], rest="50 MG", expect="losartan"),
    dict(n=5, category="clear", parts=["METOPROLOL"], rest="25 MG", expect="metoprolol"),
    dict(n=6, category="clear", parts=["DIPHENHYDRAMINE"], rest="25 MG", expect="diphenhydramine"),
    # Brand names
    dict(n=7, category="brand", parts=["ZESTRIL"], rest="10 MG", expect="lisinopril"),
    dict(n=8, category="brand", parts=["SEROQUEL"], rest="25 MG", expect="quetiapine"),
    dict(n=9, category="brand", parts=["GLUCOPHAGE"], rest="500 MG", expect="metformin"),
    dict(n=10, category="brand", parts=["LIPITOR"], rest="20 MG", expect="atorvastatin"),
    # Misspelled, handwritten
    dict(n=11, category="misspelled", hand=True, parts=["Furosamide"], rest="20mg", expect="furosemide"),
    dict(n=12, category="misspelled", hand=True, parts=["Lisinopral"], rest="10mg", expect="lisinopril"),
    dict(n=13, category="misspelled", hand=True, parts=["Metformine"], rest="500mg", expect="metformin"),
    dict(n=14, category="misspelled", hand=True, parts=["Sertralin"], rest="50mg", expect="sertraline"),
    # Partly hidden: start, middle, end, torn
    dict(n=15, category="hidden", parts=[hide("FUROS", "stain"), "EMIDE"], rest="20 MG",
         expect=None, hidden_name="furosemide"),
    dict(n=16, category="hidden", parts=["LOS", hide("AR", "tape"), "TAN"], rest="50 MG",
         expect=None, hidden_name="losartan"),
    dict(n=17, category="hidden", parts=["LISINOP", hide("RIL", "marker")], rest="10 MG",
         expect=None, hidden_name="lisinopril"),
    # Blurred
    dict(n=18, category="blurred", parts=["QUETIAPINE"], rest="25 MG", blur="line",
         expect=None, hidden_name="quetiapine"),
    dict(n=19, category="blurred", parts=["ATORVASTATIN"], rest="20 MG", blur="name",
         expect=None, hidden_name="atorvastatin"),
    dict(n=20, category="hidden", parts=["METFOR", hide("MIN", "torn")], rest="ER 500 MG",
         expect=None, hidden_name="metformin"),
]

# §11.3: the six scenario bottles.
BOTTLES = [
    dict(n=1, category="brand", parts=["LASIX"], rest="20 MG", expect="furosemide"),
    dict(n=2, category="clear", parts=["LISINOPRIL"], rest="10 MG", expect="lisinopril"),
    dict(n=3, category="misspelled", hand=True, parts=["Quetiapin"], rest="25mg", expect="quetiapine"),
    dict(n=4, category="clear", parts=["METFORMIN"], rest="ER 500 MG", expect="metformin"),
    dict(n=5, category="clear", parts=["ATORVASTATIN"], rest="20 MG", expect="atorvastatin"),
    dict(n=6, category="hidden", parts=["SER", hide("TRA", "stain"), "LINE"], rest="50 MG",
         expect=None, hidden_name="sertraline"),
]


# ---------------------------------------------------------------------------
# Patches that cover hidden letters
# ---------------------------------------------------------------------------

def _patch_stain(image, box, rng):
    x0, y0, x1, y1 = (int(v) for v in box)
    w, h = max(2, (x1 - x0) // 6), max(2, (y1 - y0) // 6)
    noise = Image.new("RGB", (w, h))
    noise.putdata([
        (rng.randint(70, 120), rng.randint(48, 82), rng.randint(26, 52)) for _ in range(w * h)])
    image.paste(noise.resize((x1 - x0, y1 - y0), Image.BICUBIC), (x0, y0))


def _patch_tape(image, box, rng):
    x0, y0, x1, y1 = box
    draw = ImageDraw.Draw(image)
    draw.rectangle((x0, y0 - 18, x1, y1 + 18), fill=(198, 190, 170), outline=(160, 152, 132), width=2)
    for y in range(int(y0) - 10, int(y1) + 18, 12):
        draw.line((x0 + 3, y, x1 - 3, y), fill=(188, 180, 160), width=1)


def _patch_marker(image, box, rng):
    x0, y0, x1, y1 = box
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((x0, y0, x1, y1), radius=10, fill=(18, 18, 22))
    for _ in range(14):
        y = rng.uniform(y0 - 6, y1 + 6)
        draw.line((x0 - rng.uniform(0, 8), y, x1 + rng.uniform(0, 8), y + rng.uniform(-6, 6)),
                  fill=(18, 18, 22), width=7)


def _patch_torn(image, box, rng):
    """The label is torn away from the top edge down through the name."""
    x0, y0, x1, y1 = box
    top, bottom = 40, y1 + 34
    left = [(x0 + rng.uniform(-9, 3), y) for y in range(top, int(bottom), 14)]
    right = [(x1 + rng.uniform(-3, 9), y) for y in range(int(bottom), top, -14)]
    polygon = left + [((x0 + x1) / 2, bottom + 16)] + right
    draw = ImageDraw.Draw(image)
    draw.polygon(polygon, fill=BOTTLE)
    draw.line(left + [((x0 + x1) / 2, bottom + 16)] + right, fill=(236, 232, 222), width=3)


PATCHES = {"stain": _patch_stain, "tape": _patch_tape, "marker": _patch_marker, "torn": _patch_torn}


# ---------------------------------------------------------------------------
# Drawing
# ---------------------------------------------------------------------------

def _fit(candidates, text, size):
    """The largest font, at most `size`, in which `text` fits on the name line."""
    while size > 30:
        candidate = font(candidates, size)
        if candidate.getlength(text) <= MAX_NAME_WIDTH:
            return candidate
        size -= 2
    return font(candidates, size)


def _full_line(spec) -> str:
    """The whole name line as it was printed. Used for measuring only."""
    name = "".join(p if isinstance(p, str) else p[1] for p in spec["parts"])
    return f"{name} {spec['rest']}"


def _base(hand: bool) -> Image.Image:
    image = Image.new("RGB", (WIDTH, HEIGHT), BOTTLE)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((60, 50, 940, 470), radius=22, fill=PAPER, outline=(120, 124, 130), width=3)
    if hand:
        # A blank sticker somebody wrote on by hand.
        draw.text((LEFT, 86), "Rosa M.", font=font(_HAND, 34), fill=(40, 52, 120))
        return image
    draw.text((LEFT, 74), "MESA COMMUNITY PHARMACY (FICTIONAL)", font=font(_BOLD, 25), fill=(28, 58, 120))
    draw.text((LEFT, 110), "Synthetic test label · not a real prescription",
              font=font(_REGULAR, 19), fill=(105, 105, 105))
    draw.line((LEFT, 146, 910, 146), fill=(150, 150, 150), width=2)
    draw.text((LEFT, 163), "ROSA M.", font=font(_BOLD, 28), fill=INK)
    draw.text((LEFT, 374), "QTY 30    REFILLS 2    RX 0000000", font=font(_REGULAR, 23), fill=(60, 60, 60))
    draw.text((LEFT, 412), "Dr. A. Example", font=font(_REGULAR, 20), fill=(85, 85, 85))
    return image


def draw_label(spec: dict, seed: int) -> Image.Image:
    rng = random.Random(seed)
    hand = bool(spec.get("hand"))
    image = _base(hand)
    face = _fit(_HAND if hand else _BOLD, _full_line(spec), NAME_SIZE + (8 if hand else 0))
    ink = (28, 40, 110) if hand else INK
    top = NAME_TOP - (20 if hand else 0)
    ascent, descent = face.getmetrics()
    y0, y1 = top - 6, top + ascent + descent + 6

    draw = ImageDraw.Draw(image)
    x = float(LEFT)
    name_x0 = x
    covers = []
    for part in spec["parts"]:
        if isinstance(part, str):
            draw.text((x, top), part, font=face, fill=ink)
            x += face.getlength(part)
        else:
            _kind, letters, patch = part
            width = face.getlength(letters)        # measured, never drawn
            covers.append((patch, (x + 2, y0, x + width - 2, y1)))
            x += width
    name_x1 = x
    x += face.getlength(" ")
    draw.text((x, top), spec["rest"], font=face, fill=ink)
    line_x1 = x + face.getlength(spec["rest"])

    for patch, box in covers:
        PATCHES[patch](image, box, rng)

    blur = spec.get("blur")
    if blur:
        # R9: radius scaled to the type size, strong enough that nobody can read it.
        # The smudge fades out at its edges instead of ending in a hard box.
        box = (int(name_x0) - 12, y0 - 14, int(line_x1 if blur == "line" else name_x1) + 12, y1 + 14)
        smudged = image.filter(ImageFilter.GaussianBlur(radius=face.size * 0.42))
        mask = Image.new("L", image.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle(box, radius=24, fill=255)
        image = Image.composite(smudged, image, mask.filter(ImageFilter.GaussianBlur(radius=9)))
    return image


def _visible_name(spec) -> str:
    """What a person can read of the name: hidden letters become …, a blurred name is empty."""
    if spec.get("blur"):
        return ""
    return "".join(p if isinstance(p, str) else "…" for p in spec["parts"])


def _entry(spec: dict, file: str, path: Path) -> dict:
    entry = {
        "file": file,
        "path": str(path.relative_to(ROOT)).replace("\\", "/"),
        "category": spec["category"],
        "readable": spec["expect"] is not None,
        "standard_name": spec["expect"],
        "visible_name": _visible_name(spec),
    }
    if spec["expect"] is None:
        # The name that was on the label before it was hidden. Used only to
        # check that no response field contains it. It is never sent anywhere.
        entry["hidden_name"] = spec["hidden_name"]
    return entry


def main() -> int:
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    BOTTLES_DIR.mkdir(parents=True, exist_ok=True)
    expected = []
    for spec in LABELS:
        file = f"label-{spec['n']:02d}.png"
        path = IMAGES_DIR / file
        draw_label(spec, seed=spec["n"]).save(path, optimize=True)
        expected.append(_entry(spec, file, path))
    for spec in BOTTLES:
        file = f"bottle-{spec['n']}.png"
        path = BOTTLES_DIR / file
        draw_label(spec, seed=100 + spec["n"]).save(path, optimize=True)
        expected.append(_entry(spec, file, path))
    EXPECTED_PATH.write_text(json.dumps(expected, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(LABELS)} labels to {IMAGES_DIR.relative_to(ROOT)}/, "
          f"{len(BOTTLES)} bottles to {BOTTLES_DIR.relative_to(ROOT)}/ and {EXPECTED_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
