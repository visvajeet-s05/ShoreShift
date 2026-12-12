import sqlite3

c = sqlite3.connect("data/shoreshift.sqlite")
for (n,) in c.execute("select name from sqlite_master where type='table' order by name"):
    cols = [r[1] for r in c.execute(f"PRAGMA table_info({n})")]
    print("==", n)
    print("  ", ", ".join(cols))
