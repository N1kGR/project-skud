# -*- coding: utf-8 -*-
from flask import Flask, request, jsonify
import sqlite3
import re
import socket
import threading
import time
from datetime import datetime

DB_PATH = r"C:\skud\skud.db"
HOST = "0.0.0.0"
HTTP_PORT = 8080
UDP_PORT = 8081
API_KEY = "skud_secret_key_2026_xyz"
HMAC_SECRET = b"hmac_super_secret_2026"  # Должен совпадать с secrets.py на ESP32
ADMIN_PASSWORD = "admin123"

app = Flask(__name__)
app.config["JSON_AS_ASCII"] = False

pending_uid = None
last_scan_time = {}  # {uid: (timestamp, count)}

# ================= БАЗА ДАННЫХ =================
def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            card_uid TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            class TEXT,
            active INTEGER DEFAULT 1,
            created TEXT
        )
    """)
    cur.execute("SELECT COUNT(*) FROM students")
    if cur.fetchone()[0] == 0:
        test_data = [
            ("04A1B2C3", "Иванов Иван", "5А"), ("04A1B2C4", "Петров Пётр", "5А"),
            ("04A1B2C5", "Сидорова Анна", "6Б"), ("04A1B2C6", "Кузнецов Максим", "6Б"),
            ("04A1B2C7", "Смирнова Оля", "7А"), ("04A1B2C8", "Волков Дима", "7А"),
            ("04A1B2C9", "Морозова Катя", "8В"), ("04A1B2CA", "Новиков Артём", "8В"),
            ("04A1B2CB", "Фёдорова Лиза", "9А"), ("04A1B2CC", "Соколов Кирилл", "9А"),
        ]
        now = datetime.now().isoformat(timespec="seconds")
        cur.executemany("INSERT INTO students (card_uid, name, class, created) VALUES (?, ?, ?, ?)", [(u, n, c, now) for u, n, c in test_data])
        print(f"[DB] Заведено {len(test_data)} тестовых учеников.")
    conn.commit()
    conn.close()

# ================= UDP DISCOVERY С ПОДПИСЬЮ =================
def udp_listener():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((HOST, UDP_PORT))
    print(f"[UDP] Слушаю порт {UDP_PORT}...")
    while True:
        try:
            data, addr = sock.recvfrom(1024)
            if data.decode() == "SKUD_DISCOVER":
                # Просто отвечаем секретным словом
                response = b"SKUD_SERVER_HERE:secret_word_2026"
                sock.sendto(response, addr)
                print(f"[UDP] Ответил на запрос от {addr}")
        except Exception as e:
            print(f"[UDP] Ошибка: {e}")

# ================= ЭНДПОИНТЫ ДЛЯ ESP32 =================
@app.route("/scan", methods=["POST"])
def scan():
    global pending_uid
    if request.headers.get("X-API-Key") != API_KEY:
        return jsonify({"status": "DENY", "reason": "unauthorized"}), 403

    data = request.get_json(silent=True) or {}
    uid = (data.get("card_uid") or "").strip().upper()

    # Rate-limit: не больше 3 запросов за 10 секунд
    now = time.time()
    if uid in last_scan_time:
        ts, count = last_scan_time[uid]
        if now - ts < 10:
            if count >= 3:
                print(f"[RATE] Слишком много запросов для {uid}")
                return jsonify({"status": "DENY", "reason": "too many requests"}), 429
            last_scan_time[uid] = (ts, count + 1)
        else:
            last_scan_time[uid] = (now, 1)
    else:
        last_scan_time[uid] = (now, 1)

    if pending_uid == "WAIT":
        pending_uid = uid
        print(f"[REG] Получена карта с ESP32: {uid}")
        return jsonify({"status": "OK", "message": "UID received"}), 200

    if not uid or not re.fullmatch(r"[0-9A-F]{8,16}", uid):
        return jsonify({"status": "DENY", "reason": "bad uid format"}), 400

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT name, class, active FROM students WHERE card_uid = ?", (uid,))
    row = cur.fetchone()
    conn.close()

    if row and row[2]:
        print(f"[SCAN] {uid} → OPEN ({row[0]}, {row[1]})")
        return jsonify({"status": "OPEN", "name": row[0], "class": row[1]})
    else:
        print(f"[SCAN] {uid} → DENY")
        return jsonify({"status": "DENY", "reason": "not found"}), 200

# ================= ЭНДПОИНТЫ ДЛЯ АДМИНКИ =================
@app.route("/students", methods=["GET"])
def list_students():
    if request.headers.get("X-API-Key") != API_KEY:
        return jsonify({"error": "unauthorized"}), 403
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT id, card_uid, name, class, active FROM students ORDER BY id")
    rows = cur.fetchall()
    conn.close()
    return jsonify([{"id": r[0], "card_uid": r[1], "name": r[2], "class": r[3], "active": r[4]} for r in rows])

@app.route("/register", methods=["POST"])
def register():
    if request.headers.get("X-API-Key") != API_KEY:
        return jsonify({"error": "unauthorized"}), 403
    
    data = request.get_json(silent=True) or {}
    uid = (data.get("card_uid") or "").strip().upper()
    name = (data.get("name") or "").strip()
    cls = (data.get("class") or "").strip()

    if not uid or not name:
        return jsonify({"error": "нужны card_uid и name"}), 400

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    try:
        cur.execute("INSERT INTO students (card_uid, name, class, created) VALUES (?, ?, ?, ?)", (uid, name, cls, datetime.now().isoformat(timespec="seconds")))
        conn.commit()
        print(f"[REG] {uid} → {name} ({cls})")
        return jsonify({"status": "ok"})
    except sqlite3.IntegrityError:
        return jsonify({"error": "такой UID уже есть"}), 409
    finally:
        conn.close()

@app.route("/student/<int:student_id>", methods=["DELETE"])
def delete_student(student_id):
    if request.headers.get("X-API-Key") != API_KEY:
        return jsonify({"error": "unauthorized"}), 403
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("DELETE FROM students WHERE id = ?", (student_id,))
    conn.commit()
    conn.close()
    print(f"[DEL] Удален ученик с ID {student_id}")
    return jsonify({"status": "ok"})

@app.route("/student/<int:student_id>/toggle", methods=["POST"])
def toggle_access(student_id):
    if request.headers.get("X-API-Key") != API_KEY:
        return jsonify({"error": "unauthorized"}), 403
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("UPDATE students SET active = 1 - active WHERE id = ?", (student_id,))
    conn.commit()
    conn.close()
    print(f"[TOGGLE] Изменен доступ для ID {student_id}")
    return jsonify({"status": "ok"})

@app.route("/start_register", methods=["POST"])
def start_register():
    global pending_uid
    data = request.get_json(silent=True) or {}
    if data.get("password") != ADMIN_PASSWORD:
        return jsonify({"error": "Неверный пароль"}), 401
    pending_uid = "WAIT"
    print("[REG] Сервер переключен в режим ожидания карты.")
    return jsonify({"status": "ok", "message": "Waiting for card"})

@app.route("/get_pending", methods=["GET"])
def get_pending():
    global pending_uid
    if pending_uid == "WAIT" or pending_uid is None:
        return jsonify({"status": "waiting"})
    uid = pending_uid
    pending_uid = None
    return jsonify({"status": "ready", "card_uid": uid})

if __name__ == "__main__":
    init_db()
    threading.Thread(target=udp_listener, daemon=True).start()
    print(f"[SRV] Сервер запущен на http://{HOST}:{HTTP_PORT}")
    app.run(host=HOST, port=HTTP_PORT, debug=False)