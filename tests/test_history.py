import sqlite3, sys
sys.path.append("backend")
import history

def make():
    con = sqlite3.connect(":memory:")
    for view in (True, False, True):
        history.record(con, "person1", [view, False, False, False])
    return con

def expect(label, con, intact):
    got = history.verify(con)["intact"]
    print("PASS" if got == intact else "FAIL", "-", label)

expect("untouched history is intact", make(), True)

con = make()
con.execute("UPDATE history SET choices='[1]' WHERE id=2")
expect("edited entry is detected", con, False)

con = make()
con.execute("DELETE FROM history WHERE id=2")
expect("removed middle entry is detected", con, False)

con = make()
con.execute("DELETE FROM history WHERE id=3")
expect("removed newest entry goes unnoticed (known limit)", con, True)