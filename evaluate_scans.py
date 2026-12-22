"""Paired synthetic OCR evaluation. No personal data, real IDs or remote calls."""

import argparse
import hashlib
import json
import statistics
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path
from time import perf_counter

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from services.neural_ocr import read_scan
from services.ocr_service import OcrError
from services.validation_service import parse_flexible_date

CUTOFF = date(2026, 12, 22)
NAMES = (
    "Mira Rao",
    "Alex Morgan",
    "Jane Lee",
    "Omar Khan",
    "Nora Bell",
    "Jay Kumar",
    "Priya Roy",
    "Leo Chen",
    "Sara Paul",
    "Dan Kim",
    "Asha Patel",
    "Ravi Sen",
)
VARIANTS = (
    "plain",
    "cw",
    "ccw",
    "inverted",
    "blur",
    "washed",
    "tiny",
    "dim",
    "skew",
    "jpeg",
)
LABELS = (
    "Expiry Date",
    "Valid Until",
    "Expiration Date",
    "Expires on",
    "Date of Expiry",
    "Valid through",
)


def make_case(index, variant, path):
    size = 12 if variant == "tiny" else 27
    font = ImageFont.truetype("DejaVuSans.ttf", size)
    background, ink = {"dim": (64, 14), "washed": (255, 245)}.get(variant, (255, 20))
    page = Image.new("L", (720, 300), background)
    expiry = date(2022 + index % 2 * 9, index + 1, 14 + index)
    birth = date(1980 + index, 12 - index, 26 - index)
    expected = {
        "full_name": NAMES[index],
        "dob": str(birth),
        "expiry_date": str(expiry),
    }
    lines = [
        "SYNTHETIC TEST",
        f"Full Name: {NAMES[index]}",
        f"Date of Birth: {birth}",
        f"{LABELS[index // 2]}: {expiry}",
    ]
    if index % 3 == 1:
        lines[2], lines[3] = lines[3], lines[2]
    ImageDraw.Draw(page).multiline_text(
        (28, 38), "\n".join(lines), font=font, fill=ink, spacing=16
    )
    if variant == "blur":
        page = page.filter(ImageFilter.GaussianBlur(2.6))
    angle = {"cw": -90, "ccw": 90, "inverted": 180, "skew": 6}.get(variant)
    if angle:
        page = page.rotate(angle, expand=True, fillcolor=background)
    page.save(path, format="JPEG" if variant == "jpeg" else "PNG", quality=15)
    return expected


def make_holdout(index, variant, path):
    """Different names, typography, date notation and line positions."""
    names = (
        "Uma Das",
        "Sana Gill",
        "Ari Stone",
        "Jay Roy",
        "Ian Moss",
        "Nina Shah",
        "Devi Raj",
        "Ali Park",
        "Rosa Diaz",
        "Mel Reed",
        "Kai Lin",
        "Avni Lal",
    )
    font = ImageFont.truetype(variant + ".ttf", 24)
    page = Image.new("RGB", (790, 340), "#eeefe9")
    draw = ImageDraw.Draw(page)
    expiry = date(2021 + 10 * (index % 2), 12 - index, 15 + index).strftime("%d/%m/%Y")
    dob = date(1982 + index, index + 1, 16 + index).strftime("%d.%m.%Y")
    lines = [
        "TRAINING SAMPLE",
        f"Expires On: {expiry}",
        f"Name: {names[index]}",
        f"DOB: {dob}",
    ]
    for j, line in enumerate(lines):
        draw.text((55 + 19 * j, 26 + 61 * j), line, font=font, fill="#283d56")
    page.save(path)
    return {"full_name": names[index], "dob": dob, "expiry_date": expiry}


def evaluate(pair):
    index, variant = pair
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / ("sample.jpg" if variant == "jpeg" else "sample.png")
        generator = make_case if variant in VARIANTS else make_holdout
        expected = generator(index, variant, path)
        start = perf_counter()
        try:
            scan = read_scan(path, "Passport")
        except OcrError as error:
            if error.status_code != 422:
                raise
            scan = {}
        elapsed = round(1000 * (perf_counter() - start))
        actual = scan.get("extracted_fields", {})
        observed = parse_flexible_date(actual.get("expiry_date"))
        expired = parse_flexible_date(expected["expiry_date"]).date() < CUTOFF
        outcome = "unread"
        if observed:
            if observed.date() < CUTOFF:
                outcome = "TP" if expired else "FP"
            else:
                outcome = "FN" if expired else "TN"
        return {
            "case": f"{variant}-{index}",
            "variant": variant,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "expected": expected,
            "observed": actual,
            "outcome": outcome,
            "ms": elapsed,
            "text": scan.get("raw_text", ""),
            "rotation": scan.get("rotation_cw", 0),
        }


def summarize(rows):
    return {
        "n": len(rows),
        "median_ms": statistics.median(r["ms"] for r in rows),
        "outcomes": dict(Counter(r["outcome"] for r in rows)),
        "exact": {
            k: sum(r["expected"][k] == r["observed"].get(k) for r in rows)
            for k in ("full_name", "dob", "expiry_date")
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--holdout", action="store_true")
    args = parser.parse_args()
    variants = (
        ("DejaVuSerif", "DejaVuSansMono", "DejaVuSans-Bold", "DejaVuSerif-Italic")
        if args.holdout
        else VARIANTS
    )
    cases = [(i, v) for v in variants for i in range(len(NAMES))]
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows = []
        for row in pool.map(evaluate, cases):
            rows.append(row)
            if len(rows) % 12 == 0:
                print(row["variant"], summarize(rows[-12:]), flush=True)
    print(summarize(rows))
    args.output.write_text(
        json.dumps(
            {"cutoff": str(CUTOFF), "summary": summarize(rows), "rows": rows}, indent=2
        )
    )
