import sys
import imagehash
from PIL import Image, ImageOps

def fingerprint(source):
    with Image.open(source) as img:
        img = ImageOps.exif_transpose(img).convert("RGB")
        return str(imagehash.phash(img))

def distance(a, b):
    return imagehash.hex_to_hash(a) - imagehash.hex_to_hash(b)

if __name__ == "__main__":
    first = fingerprint(sys.argv[1])
    second = fingerprint(sys.argv[2])
    print("First: ", first)
    print("Second:", second)
    print("Distance:", distance(first, second))