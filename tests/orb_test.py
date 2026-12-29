import io
from itertools import combinations
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageOps

MIN_POINTS = 25  # starting guess
orb = cv2.ORB_create(nfeatures=1000)
matcher = cv2.BFMatcher(cv2.NORM_HAMMING)

def load(path):
    with Image.open(path) as im:
        return ImageOps.exif_transpose(im).convert("RGB")

def features(img):
    gray = img.convert("L")
    gray.thumbnail((800, 800))
    return orb.detectAndCompute(np.array(gray), None)

def score(a, b):
    (kp_a, des_a), (kp_b, des_b) = a, b
    if des_a is None or des_b is None or min(len(des_a), len(des_b)) < 2:
        return 0
    pairs = matcher.knnMatch(des_a, des_b, k=2)
    good = [p[0] for p in pairs
            if len(p) == 2 and p[0].distance < 0.75 * p[1].distance]
    if len(good) < 8:
        return 0
    src = np.float32([kp_a[m.queryIdx].pt for m in good])
    dst = np.float32([kp_b[m.trainIdx].pt for m in good])
    _, mask = cv2.findHomography(src, dst, cv2.RANSAC, 5.0)
    return 0 if mask is None else int(mask.sum())

def jpeg(img, quality=95):
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality)
    return Image.open(buf)

def crop(im):
    w, h = im.size
    return im.crop((w // 20, h // 20, w * 19 // 20, h * 19 // 20))

EDITS = {
    "resize": lambda im: jpeg(im.resize((im.width // 2, im.height // 2))),
    "compress": lambda im: jpeg(im, 30),
    "crop": lambda im: jpeg(crop(im)),
    "rotate 5 deg": lambda im: jpeg(im.rotate(5)),
}

paths = [p for p in Path("photos/eval").iterdir()
         if p.suffix.lower() in {".jpg", ".jpeg", ".png"}]
originals = [features(load(p)) for p in paths]

edit_scores = {
    name: [score(f, features(edit(load(p))))
           for p, f in zip(paths, originals)]
    for name, edit in EDITS.items()
}
false_scores = [(score(originals[i], originals[j]),
                 paths[i].name, paths[j].name)
                for i, j in combinations(range(len(paths)), 2)]

for t in [25, 40, 60, 80, 120, 160]:
    found = ", ".join(f"{n} {sum(s >= t for s in v)}"
                      for n, v in edit_scores.items())
    false = sum(s >= t for s, _, _ in false_scores)
    print(f"cut-off {t}: {found}, false {false}")

print("Highest-scoring different photos:")
for s, a, b in sorted(false_scores, reverse=True)[:5]:
    print(a, b, s)