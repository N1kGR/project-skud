import sqlite3

DB_PATH = r"C:\skud\skud.db"

# Твои реальные UID с карт
new_uids = [
    "04C4AC38D82A81",
    "04CFAC38D82A81",
    "04C5AC38D82A81",
    "04C6AC38D82A81"
]

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

# Получаем ID первых 4 учеников, чтобы заменить их UID
cur.execute("SELECT id FROM students ORDER BY id LIMIT 4")
ids = [row[0] for row in cur.fetchall()]

if len(ids) < 4:
    print("В базе меньше 4 учеников!")
else:
    for i in range(4):
        cur.execute("UPDATE students SET card_uid = ? WHERE id = ?", (new_uids[i], ids[i]))
        print(f"Ученик ID {ids[i]} теперь имеет карту {new_uids[i]}")

conn.commit()
conn.close()
print("Готово! База обновлена.")