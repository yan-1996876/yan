import sqlite3, sys
sys.stdout.reconfigure(encoding="utf-8")
c = sqlite3.connect(r"C:\Users\Administrator\.dsh\memory\mem.db")
print("cols:", [r[1] for r in c.execute("pragma table_info(mem)")])
print("count:", c.execute("select count(*) from mem").fetchone()[0])
