import sqlite3

conn = sqlite3.connect("app.db")
cursor = conn.cursor()

cursor.execute("SELECT * FROM saved_selections")
print(cursor.fetchall())

conn.close()