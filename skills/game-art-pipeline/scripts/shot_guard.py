"""Shared Stage 0 and candidate geometry contract. No model calls."""
import hashlib
from PIL import Image, ImageOps

FLOOR = {"intimate": .13, "dual": .095, "fullbody": .095, "wide": 0, "pov_headless": 0}


def same_frame(first, second):
    def decoded(path):
        with Image.open(path) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            return im.size, hashlib.sha256(im.tobytes()).digest()
    return decoded(first) == decoded(second)


def check_people(shot, count, heights, expected, noses=()):
    issues = []
    if count != expected or len(heights) != expected or (shot == "dual" and expected != 2):
        issues.append(f"PERSON_COUNT: expected {expected}, detector={count}, usable skeletons={len(heights)}")
    if expected > 1 and noses:
        if any(n is None for n in noses) or len({tuple(n) for n in noses if n}) != expected:
            issues.append("PERSON_ASSIGNMENT: missing or repeated head")
    for i, fh in enumerate(heights, 1):
        if shot != "pov_headless" and not (fh and 0 < fh <= 1):
            issues.append(f"FACE_MISSING: person {i}")
        elif (fh or 0) < FLOOR[shot]:
            issues.append(f"FACE_TOO_SMALL: person {i} {fh:.4f} < {FLOOR[shot]}")
    return issues
