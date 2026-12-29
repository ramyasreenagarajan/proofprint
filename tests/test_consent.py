import os, sys, tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.append(str(Path("backend").resolve()))
photos = Path("photos").resolve()
import main

os.chdir(tempfile.mkdtemp())  # keeps your real database untouched

def upload(name):
    return SimpleNamespace(filename=name, file=open(photos / name, "rb"))

def view_allowed():
    return main.check(upload("small.jpg"))["matches"][0]["allowed"]["view"]

def set_view(token, value):
    main.consent(token, view=value, repost=False,
                 ai_edit=False, ai_training=False)

def expect(label, wanted):
    got = view_allowed()
    print("PASS" if got == wanted else "FAIL", "-", label, "-> view =", got)

first, second = main.register(upload("original.jpg"), people=2)["tokens"]
expect("nobody has answered", False)
set_view(first, True)
expect("one of two agrees", False)
set_view(second, True)
expect("both agree", True)
set_view(first, False)
expect("one withdraws", False)