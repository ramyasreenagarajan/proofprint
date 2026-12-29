from itertools import combinations
import cv2
import numpy as np
from orb_test import EDITS, load, matcher, orb, paths

def features(img):
    img = img.convert("L")
    img.thumbnail((800, 800))
    gray = np.array(img)
    kp, des = orb.detectAndCompute(gray, None)
    return kp, des, gray

def score(a, b):
    (kp_a, des_a, ga), (kp_b, des_b, gb) = a, b
    if des_a is None or des_b is None or min(len(des_a), len(des_b)) < 2:
        return 0.0
    pairs = matcher.knnMatch(des_a, des_b, k=2)
    good = [p[0] for p in pairs
            if len(p) == 2 and p[0].distance < 0.75 * p[1].distance]
    if len(good) < 25:
        return 0.0
    src = np.float32([kp_a[m.queryIdx].pt for m in good])
    dst = np.float32([kp_b[m.trainIdx].pt for m in good])
    H, mask = cv2.findHomography(src, dst, cv2.RANSAC, 5.0)
    if H is None or mask.sum() < 25:
        return 0.0

    size_a, size_b = ga.shape[::-1], gb.shape[::-1]
    warped = cv2.warpPerspective(ga, H, size_b)
    valid = cv2.warpPerspective(np.full_like(ga, 255), H, size_b)
    back = cv2.warpPerspective(np.full_like(gb, 255), H, size_a,
                               flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
    if min((valid > 250).mean(), (back > 250).mean()) < 0.6:
        return 0.0

    x = cv2.GaussianBlur(warped, (5, 5), 0).astype(float)
    y = cv2.GaussianBlur(gb, (5, 5), 0).astype(float)
    results = []
    for rows in np.array_split(np.arange(gb.shape[0]), 10):
        for cols in np.array_split(np.arange(gb.shape[1]), 10):
            area = np.ix_(rows, cols)
            if (valid[area] > 250).mean() < 0.95:
                continue
            if max(x[area].std(), y[area].std()) < 10:
                continue  # skip plain blocks
            results.append(np.abs(x[area] - y[area]).mean() < 20)
    return float(np.mean(results)) if len(results) >= 5 else 0.0

originals = [features(load(p)) for p in paths]
edit_scores = {n: [score(f, features(e(load(p))))
                   for p, f in zip(paths, originals)]
               for n, e in EDITS.items()}
false_scores = [score(a, b) for a, b in combinations(originals, 2)]

for t in [0.5, 0.6, 0.7, 0.8, 0.9]:
    found = ", ".join(f"{n} {sum(s >= t for s in v)}"
                      for n, v in edit_scores.items())
    print(f"agreement {t}: {found}, false {sum(s >= t for s in false_scores)}")