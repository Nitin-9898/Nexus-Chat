import sqlite3
conn = sqlite3.connect('chat.db')
c = conn.cursor()
c.execute('SELECT * FROM messages LIMIT 10')
for row in c.fetchall():
    print(row)
conn.close()
