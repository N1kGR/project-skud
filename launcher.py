import subprocess
import time
import os
import sys
import tkinter as tk
from tkinter import messagebox

# --- НАСТРОЙКИ ---
SERVER_EXE = "server.exe"
ADMIN_EXE = "admin_app.exe"
# -----------------

def get_base_path():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))

def show_error(msg):
    root = tk.Tk()
    root.withdraw() # Скрываем главное окно
    messagebox.showerror("Ошибка", msg)
    root.destroy()

def main():
    base_path = get_base_path()
    server_path = os.path.join(base_path, SERVER_EXE)
    admin_path = os.path.join(base_path, ADMIN_EXE)

    # Проверяем, что файлы на месте
    if not os.path.exists(server_path):
        show_error(f"Файл {SERVER_EXE} не найден в {base_path}")
        return
    if not os.path.exists(admin_path):
        show_error(f"Файл {ADMIN_EXE} не найден в {base_path}")
        return

    # Запускаем сервер в отдельном окне
    subprocess.Popen([server_path], creationflags=subprocess.CREATE_NEW_CONSOLE)

    # Даём серверу время запуститься
    time.sleep(3)

    # Запускаем админку (без лишнего окна консоли)
    subprocess.Popen([admin_path])

if __name__ == "__main__":
    main()