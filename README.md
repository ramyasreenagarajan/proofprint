# proofprint

Records consent for files and finds copies of them. Early prototype: images only, and no consent features yet.

## Results (20 photos, pHash, threshold 10)

| Edit | Found |
|---|---|
| Resize 50% | 20/20 |
| JPEG quality 30 | 20/20 |
| Crop 5% per side | 4/20 |
| Rotate 5 degrees | 0/20 |

False matches: 2 of 190 pairs.

Experiment: ORB with a block check found 20/20 for all four edits, but gave 14 false matches in 190 pairs, so it is not used yet.

## Run it

pip install -r requirements.txt
uvicorn main:app --reload --app-dir backend