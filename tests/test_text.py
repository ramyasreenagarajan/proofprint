
import sys
sys.path.append("backend")
from text_matcher import overlap

first = ("Our college team met on Monday to plan the annual science fair. "
         "Each student will present one project to a panel of three judges.")
second = ("The library will stay open late during exam week, and students "
          "must carry their identity cards at all times.")
original = first + " " + second

cases = {
    "full copy": original,
    "one paragraph": second,
    "capitals and punctuation": original.upper().replace(".", "!"),
    "a few words changed": original.replace("Monday", "Friday")
                                   .replace("late", "longer"),
    "unrelated": "Rain is expected across the hills this weekend, so "
                 "carry an umbrella if you plan to travel.",
}

for name, text in cases.items():
    print(f"{name}: {overlap(original, text):.0%}")