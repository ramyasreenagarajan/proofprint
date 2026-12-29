import io, sys
from itertools import combinations
from pathlib import Path
from PIL import Image, ImageOps

sys.path.append("backend")
from matcher import fingerprint, distance

def save(img, quality=95):
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality)
    buf.seek(0)
    return buf

def crop(im):
    w, h = im.size
    return save(im.crop((w // 20, h // 20, w * 19 // 20, h * 19 // 20)))

EDITS = {
    "resize": lambda im: save(im.resize((im.width // 2, im.height // 2))),
    "compress": lambda im: save(im, 30),
    "crop": crop,
    "rotate 5 deg": lambda im: save(im.rotate(5)),
}

paths = [p for p in Path("photos/eval").iterdir()
         if p.suffix.lower() in {".jpg", ".jpeg", ".png"}]
originals = [fingerprint(p) for p in paths]

for name, edit in EDITS.items():
    found = 0
    for p, h in zip(paths, originals):
        with Image.open(p) as im:
            copy = edit(ImageOps.exif_transpose(im).convert("RGB"))
        found += distance(h, fingerprint(copy)) <= 10
    print(f"{name}: {found}/{len(paths)} found")

pairs = list(combinations(originals, 2))
false = sum(distance(a, b) <= 10 for a, b in pairs)
print(f"false matches: {false}/{len(pairs)} pairs")

for a, b in combinations(paths, 2):
    d = distance(fingerprint(a), fingerprint(b))
    if d <= 10:
        print("false match:", a.name, b.name, d)