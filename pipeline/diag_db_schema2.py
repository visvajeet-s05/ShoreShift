import sqlite3

c = sqlite3.connect("data/shoreshift.sqlite")
print(list(c.execute("select sql from sqlite_master where name='study_areas'")))
