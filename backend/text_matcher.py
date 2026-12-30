import re

def pieces(text, size=5):
    words = re.findall(r"\w+", text.lower())
    return {" ".join(words[i:i + size])
            for i in range(len(words) - size + 1)}

def overlap(original, copy):
    """Share of the copy's pieces that appear in the original."""
    a, b = pieces(original), pieces(copy)
    return len(a & b) / len(b) if b else 0.0
