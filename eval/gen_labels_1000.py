"""
eval/gen_labels_1000.py — Draw 1,000 synthetic bottle labels for the large label-reading test.

    python eval/gen_labels_1000.py
    python eval/gen_labels_1000.py --n 1200      # a larger set, same mix: eval/labels1200/ and eval/expected_1200.json

Writes eval/labels1000/syn-0001.jpg … syn-1000.jpg (git-ignored: the same seed draws the
same set again) and eval/expected_1000.json (committed). Then:

    python eval/run_eval.py --expected eval/expected_1000.json --provider cloud --resume

The set (Dec 7, 2026): 700 labels a person can read and 300 they cannot.

    clear       280   generic name printed in full
    brand       220   a brand name (the answer is its generic name)
    misspelled  200   one letter wrong, added, dropped or swapped; handwritten or printed
    hidden      200   2 to 4 letters covered by a stain, tape, marker or a tear (start, middle or end)
    blurred     100   the name, or the whole line, blurred until a person cannot read it

Every label also varies in what does not change the answer: pharmacy, patient, typeface, letter
case, strength, directions, label and bottle colour, a small tilt, noise and JPEG quality.

The rules of eval/gen_labels.py hold here too: nothing in a file name gives the answer away,
hidden letters are measured but never drawn, and every name and pharmacy is made up.
"""

import json
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "eval") not in sys.path:
    sys.path.insert(0, str(ROOT / "eval"))

from gen_labels import PATCHES, font  # noqa: E402  (the same patches and font lookup as the 26-label set)

OUT_DIR = ROOT / "eval" / "labels1000"
EXPECTED_PATH = ROOT / "eval" / "expected_1000.json"
SEED = 20261207
COUNTS = {"clear": 280, "brand": 220, "misspelled": 200, "hidden": 200, "blurred": 100}
WIDTH, HEIGHT = 1000, 520
LEFT = 90
MAX_NAME_WIDTH = 820

# Generic name -> strengths, brand names. Every generic is one word, so the answer is never a matter of salt form.
DRUGS = {
    "furosemide": (["20 MG", "40 MG"], ["Lasix"]),
    "bumetanide": (["1 MG"], ["Bumex"]),
    "hydrochlorothiazide": (["12.5 MG", "25 MG"], ["Microzide"]),
    "spironolactone": (["25 MG"], ["Aldactone"]),
    "lisinopril": (["10 MG", "20 MG"], ["Zestril", "Prinivil"]),
    "enalapril": (["5 MG", "10 MG"], ["Vasotec"]),
    "ramipril": (["5 MG"], ["Altace"]),
    "losartan": (["50 MG", "100 MG"], ["Cozaar"]),
    "valsartan": (["80 MG", "160 MG"], ["Diovan"]),
    "amlodipine": (["5 MG", "10 MG"], ["Norvasc"]),
    "atenolol": (["25 MG", "50 MG"], ["Tenormin"]),
    "carvedilol": (["6.25 MG", "12.5 MG"], ["Coreg"]),
    "metformin": (["500 MG", "ER 500 MG", "850 MG"], ["Glucophage"]),
    "sitagliptin": (["100 MG"], ["Januvia"]),
    "atorvastatin": (["20 MG", "40 MG"], ["Lipitor"]),
    "simvastatin": (["20 MG", "40 MG"], ["Zocor"]),
    "rosuvastatin": (["10 MG"], ["Crestor"]),
    "warfarin": (["5 MG"], ["Coumadin"]),
    "apixaban": (["5 MG"], ["Eliquis"]),
    "clopidogrel": (["75 MG"], ["Plavix"]),
    "levothyroxine": (["50 MCG", "75 MCG"], ["Synthroid"]),
    "quetiapine": (["25 MG", "50 MG"], ["Seroquel"]),
    "olanzapine": (["5 MG"], ["Zyprexa"]),
    "risperidone": (["1 MG"], ["Risperdal"]),
    "haloperidol": (["2 MG"], ["Haldol"]),
    "sertraline": (["50 MG", "100 MG"], ["Zoloft"]),
    "fluoxetine": (["20 MG"], ["Prozac"]),
    "escitalopram": (["10 MG"], ["Lexapro"]),
    "paroxetine": (["20 MG"], ["Paxil"]),
    "duloxetine": (["30 MG", "60 MG"], ["Cymbalta"]),
    "trazodone": (["50 MG"], ["Desyrel"]),
    "amitriptyline": (["25 MG"], ["Elavil"]),
    "gabapentin": (["300 MG"], ["Neurontin"]),
    "topiramate": (["50 MG"], ["Topamax"]),
    "lamotrigine": (["100 MG"], ["Lamictal"]),
    "oxybutynin": (["5 MG"], ["Ditropan"]),
    "tolterodine": (["2 MG"], ["Detrol"]),
    "tamsulosin": (["0.4 MG"], ["Flomax"]),
    "diphenhydramine": (["25 MG"], ["Benadryl"]),
    "metoprolol": (["25 MG", "50 MG"], []),          # its brands name a salt form: printed and misspelled only
    "clonazepam": (["0.5 MG"], ["Klonopin"]),
}
GENERICS = sorted(DRUGS)

PHARMACIES = ["MESA COMMUNITY PHARMACY", "SONORAN DRUG CO.", "DESERT BLOOM PHARMACY", "CACTUS WREN RX",
              "SALT RIVER APOTHECARY", "OCOTILLO HEALTH PHARMACY", "PALO VERDE DRUGS", "SUPERSTITION RX"]
PATIENTS = ["ROSA M.", "WALTER B.", "GLORIA T.", "JOE V.", "IRMA C.", "LENA W.", "AMOS R.", "BETTY K.",
            "HAROLD P.", "MARIA L.", "EDNA S.", "RUTH D.", "FRANK O.", "ALMA G.", "LOUIS H.", "VERA N."]
DIRECTIONS = ["TAKE 1 TABLET BY MOUTH DAILY", "TAKE 1 TABLET BY MOUTH TWICE DAILY",
              "TAKE 1 CAPSULE BY MOUTH AT BEDTIME", "TAKE 1 TABLET BY MOUTH EVERY MORNING",
              "TAKE AS DIRECTED", "TAKE 1/2 TABLET BY MOUTH DAILY"]
BOTTLES = [(216, 118, 40), (204, 104, 32), (226, 134, 52), (238, 236, 228), (196, 92, 30)]
PAPERS = [(253, 253, 249), (250, 248, 240), (246, 247, 250), (252, 250, 244)]

_BOLD = ["/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/System/Library/Fonts/Supplemental/Verdana Bold.ttf",
         "/System/Library/Fonts/Supplemental/Tahoma Bold.ttf", "/System/Library/Fonts/Supplemental/Trebuchet MS Bold.ttf",
         "/System/Library/Fonts/Supplemental/Georgia Bold.ttf", "/System/Library/Fonts/Supplemental/Courier New Bold.ttf",
         "/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf"]
_REGULAR = ["/System/Library/Fonts/Supplemental/Arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "C:/Windows/Fonts/arial.ttf"]
_HAND = ["/System/Library/Fonts/Supplemental/Bradley Hand Bold.ttf", "/System/Library/Fonts/MarkerFelt.ttc",
         "/System/Library/Fonts/Supplemental/Comic Sans MS.ttf", "/System/Library/Fonts/Noteworthy.ttc",
         "C:/Windows/Fonts/segoepr.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-BoldOblique.ttf"]


def _have(paths):
    """The typefaces of this list that exist on this computer (at least one, the default)."""
    found = [p for p in paths if Path(p).is_file()]
    return found or [None]


def _face(path, size):
    return font([path], size) if path else font([], size)


def _distance(a: str, b: str) -> int:
    """Edit distance with adjacent swaps (Damerau)."""
    d = [[i + j if i * j == 0 else 0 for j in range(len(b) + 1)] for i in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[-1][-1]


def misspell(name: str, rng: random.Random) -> str:
    """One obvious slip: every letter stays visible, the word is not another medicine and is close to only this one."""
    vowels = "aeiou"
    for _ in range(200):
        k = rng.randrange(1, len(name) - 1)
        op = rng.choice(["vowel", "drop", "double", "swap", "tail"])
        if op == "vowel" and name[k] in vowels:
            word = name[:k] + rng.choice([v for v in vowels if v != name[k]]) + name[k + 1:]
        elif op == "drop":
            word = name[:k] + name[k + 1:]
        elif op == "double" and name[k].isalpha():
            word = name[:k] + name[k] + name[k:]
        elif op == "swap" and k < len(name) - 2:
            word = name[:k] + name[k + 1] + name[k] + name[k + 2:]
        elif op == "tail":
            word = name + "e" if not name.endswith("e") else name[:-1]
        else:
            continue
        if word != name and word not in DRUGS and all(_distance(word, g) >= 3 for g in GENERICS if g != name):
            return word
    raise RuntimeError(f"no clear misspelling for {name}")


def cased(text: str, rng: random.Random, hand: bool) -> str:
    if hand:
        return text.capitalize() if rng.random() < 0.8 else text.lower()
    r = rng.random()
    return text.upper() if r < 0.7 else text.capitalize() if r < 0.92 else text.lower()


def counts_for(n: int) -> dict:
    """The same mix for a set of n labels: 28% clear, 22% brand, 20% misspelled, 20% hidden, 10% blurred."""
    if n == sum(COUNTS.values()):
        return dict(COUNTS)
    scaled = {c: round(k * n / sum(COUNTS.values())) for c, k in COUNTS.items()}
    scaled["clear"] += n - sum(scaled.values())       # rounding lands on the largest group
    return scaled


def plan(rng: random.Random, counts: dict | None = None) -> list[dict]:
    """What each label shows, and the answer. Medicines are spread evenly over each category."""
    specs = []
    for category, count in (counts or COUNTS).items():
        pool = [g for g in GENERICS if category != "brand" or DRUGS[g][1]]
        order = [pool[i % len(pool)] for i in range(count)]
        rng.shuffle(order)
        for generic in order:
            strengths, brands = DRUGS[generic]
            hand = category == "misspelled" and rng.random() < 0.6
            spec = {"category": category, "hand": hand, "strength": rng.choice(strengths), "generic": generic}
            if category == "clear":
                shown = cased(generic, rng, False)
                spec.update(parts=[shown], expect=generic)
            elif category == "brand":
                shown = cased(rng.choice(brands), rng, False)
                spec.update(parts=[shown], expect=generic)
            elif category == "misspelled":
                shown = cased(misspell(generic, rng), rng, hand)
                spec.update(parts=[shown], expect=generic)
            elif category == "hidden":
                shown = cased(generic, rng, False)
                n = rng.randint(2, min(4, len(shown) - 3))
                where = rng.choice(["start", "middle", "end"])
                at = 0 if where == "start" else len(shown) - n if where == "end" else rng.randint(2, len(shown) - n - 2)
                patch = rng.choice(["stain", "tape", "marker", "torn"])
                parts = [p for p in (shown[:at], ("hide", shown[at:at + n], patch), shown[at + n:]) if p]
                spec.update(parts=parts, expect=None, hidden_name=generic)
            else:
                shown = cased(generic, rng, False)
                spec.update(parts=[shown], expect=None, hidden_name=generic, blur=rng.choice(["name", "name", "line"]))
            specs.append(spec)
    rng.shuffle(specs)
    return specs


def draw(spec: dict, rng: random.Random, faces: dict) -> Image.Image:
    bottle, paper = rng.choice(BOTTLES), rng.choice(PAPERS)
    image = Image.new("RGB", (WIDTH, HEIGHT), bottle)
    draw_ = ImageDraw.Draw(image)
    draw_.rounded_rectangle((60, 50, 940, 470), radius=22, fill=paper, outline=(120, 124, 130), width=3)
    hand = spec["hand"]
    regular = _face(faces["regular"][0], 20)
    if hand:
        draw_.text((LEFT, 86), rng.choice(PATIENTS).title(), font=_face(rng.choice(faces["hand"]), 34), fill=(40, 52, 120))
    else:
        draw_.text((LEFT, 74), f"{rng.choice(PHARMACIES)} (FICTIONAL)", font=_face(faces["bold"][0], 25), fill=(28, 58, 120))
        draw_.text((LEFT, 110), "Synthetic test label · not a real prescription", font=_face(faces["regular"][0], 19), fill=(105, 105, 105))
        draw_.line((LEFT, 146, 910, 146), fill=(150, 150, 150), width=2)
        draw_.text((LEFT, 163), rng.choice(PATIENTS), font=_face(faces["bold"][0], 28), fill=(12, 12, 12))
        draw_.text((LEFT, 340), rng.choice(DIRECTIONS), font=regular, fill=(50, 50, 50))
        draw_.text((LEFT, 380), f"QTY {rng.choice([30, 60, 90])}    REFILLS {rng.randint(0, 5)}    RX {rng.randint(1000000, 9999999)}",
                   font=_face(faces["regular"][0], 22), fill=(60, 60, 60))
        draw_.text((LEFT, 416), f"Dr. {rng.choice('ABCDEFGHJKLMNPRST')}. Example", font=regular, fill=(85, 85, 85))

    # the name line: the largest size, up to a random one, in which it fits; hidden letters are measured, never drawn
    path = rng.choice(faces["hand"] if hand else faces["bold"])
    rest = spec["strength"].lower().replace(" ", "") if hand else spec["strength"]
    full = "".join(p if isinstance(p, str) else p[1] for p in spec["parts"]) + " " + rest
    size = rng.randint(58, 76)
    face = _face(path, size)
    while size > 30 and face.getlength(full) > MAX_NAME_WIDTH:
        size -= 2
        face = _face(path, size)
    ink = (28, 40, 110) if hand else (12, 12, 12)
    top = 232 - (20 if hand else 0)
    ascent, descent = face.getmetrics()
    y0, y1 = top - 6, top + ascent + descent + 6
    x = float(LEFT)
    name_x0, covers = x, []
    for part in spec["parts"]:
        if isinstance(part, str):
            draw_.text((x, top), part, font=face, fill=ink)
            x += face.getlength(part)
        else:
            _kind, letters, patch = part
            width = face.getlength(letters)
            covers.append((patch, (x + 2, y0, x + width - 2, y1)))
            x += width
    name_x1 = x
    x += face.getlength(" ")
    draw_.text((x, top), rest, font=face, fill=ink)
    line_x1 = x + face.getlength(rest)
    for patch, box in covers:
        PATCHES[patch](image, box, rng)
    if spec.get("blur"):
        box = (int(name_x0) - 12, y0 - 14, int(line_x1 if spec["blur"] == "line" else name_x1) + 12, y1 + 14)
        smudged = image.filter(ImageFilter.GaussianBlur(radius=face.size * 0.42))
        mask = Image.new("L", image.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle(box, radius=24, fill=255)
        image = Image.composite(smudged, image, mask.filter(ImageFilter.GaussianBlur(radius=9)))

    # what a phone photo adds, never enough to hide a letter: a small tilt, light, a little noise
    image = image.rotate(rng.uniform(-3, 3), resample=Image.BICUBIC, fillcolor=bottle)
    shade = rng.uniform(0.9, 1.06)
    image = image.point(lambda v: max(0, min(255, int(v * shade))))
    if rng.random() < 0.5:
        noise = Image.effect_noise((WIDTH, HEIGHT), rng.uniform(4, 10)).convert("RGB")
        image = Image.blend(image, noise, 0.05)
    return image


def visible_name(spec: dict) -> str:
    if spec.get("blur"):
        return ""
    return "".join(p if isinstance(p, str) else "…" for p in spec["parts"])


def main(argv=None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description="Draw the large synthetic label set.")
    parser.add_argument("--n", type=int, default=sum(COUNTS.values()),
                        help="how many labels (default 1000; another number writes eval/labels<n>/ and eval/expected_<n>.json)")
    args = parser.parse_args(argv)
    if args.n < 100:
        parser.error("--n must be at least 100")
    counts = counts_for(args.n)
    global OUT_DIR, EXPECTED_PATH
    if args.n != sum(COUNTS.values()):
        OUT_DIR, EXPECTED_PATH = ROOT / "eval" / f"labels{args.n}", ROOT / "eval" / f"expected_{args.n}.json"
    rng = random.Random(SEED)
    faces = {"bold": _have(_BOLD), "regular": _have(_REGULAR), "hand": _have(_HAND)}
    specs = plan(rng, counts)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    expected = []
    for n, spec in enumerate(specs, 1):
        file = f"syn-{n:04d}.jpg"
        path = OUT_DIR / file
        draw(spec, random.Random(SEED + n), faces).save(path, quality=random.Random(n).randint(72, 92))
        entry = {"file": file, "path": str(path.relative_to(ROOT)).replace("\\", "/"), "category": spec["category"],
                 "readable": spec["expect"] is not None, "standard_name": spec["expect"], "visible_name": visible_name(spec)}
        if spec["expect"] is None:
            entry["hidden_name"] = spec["hidden_name"]      # only to check that no answer field contains it
        expected.append(entry)
    EXPECTED_PATH.write_text(json.dumps(expected, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    by = {c: sum(e["category"] == c for e in expected) for c in counts}
    print(f"Wrote {len(expected)} labels to {OUT_DIR.relative_to(ROOT)}/ and {EXPECTED_PATH.relative_to(ROOT)}: {by}")
    print(f"Typefaces found: {len([f for f in faces['bold'] if f])} printed, {len([f for f in faces['hand'] if f])} handwritten")
    return 0


if __name__ == "__main__":
    sys.exit(main())
