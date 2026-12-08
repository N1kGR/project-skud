import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import requests
import time
import threading
import os
import socket

# ================= НАСТРОЙКИ =================
PORT = "8080"
API_KEY = "skud_secret_key_2026_xyz" 
ADMIN_PASSWORD = "admin123" 
CONFIG_FILE = "config.txt"
UDP_PORT = 8081
# ============================================

class AdminApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Система СКУД - Админ-панель")
        self.root.geometry("950x650")
        self.root.configure(padx=15, pady=15)

        self.server_ip = self.load_config()

        # --- Панель настроек IP ---
        frame_ip = tk.Frame(root)
        frame_ip.pack(fill="x", pady=(0, 10))
        
        tk.Label(frame_ip, text="IP сервера:").pack(side="left", padx=5)
        self.entry_ip = tk.Entry(frame_ip, width=15)
        self.entry_ip.insert(0, self.server_ip)
        self.entry_ip.pack(side="left", padx=5)
        
        btn_find = tk.Button(frame_ip, text="Найти сервер", command=self.auto_find_server, bg="#9C27B0", fg="white")
        btn_find.pack(side="left", padx=5)

        btn_save_ip = tk.Button(frame_ip, text="Сохранить IP", command=self.save_ip, bg="#FF9800", fg="white")
        btn_save_ip.pack(side="left", padx=5)
        
        self.status_label = tk.Label(frame_ip, text="", anchor="w", fg="gray")
        self.status_label.pack(side="left", padx=10)

        # --- Список учеников ---
        frame_list = tk.LabelFrame(root, text="Список учеников", padx=5, pady=5)
        frame_list.pack(fill="both", expand=True, pady=(0, 10))
        
        columns = ("id", "card_uid", "name", "class", "active")
        self.tree = ttk.Treeview(frame_list, columns=columns, show="headings")
        self.tree.heading("id", text="ID")
        self.tree.heading("card_uid", text="UID Карты")
        self.tree.heading("name", text="ФИО Ученика")
        self.tree.heading("class", text="Класс")
        self.tree.heading("active", text="Доступ")
        self.tree.column("id", width=50, anchor="center")
        self.tree.column("card_uid", width=150, anchor="center")
        self.tree.column("name", width=250)
        self.tree.column("class", width=80, anchor="center")
        self.tree.column("active", width=80, anchor="center")
        
        scrollbar = ttk.Scrollbar(frame_list, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Привязка правой кнопки мыши к списку
        self.tree.bind("<Button-3>", self.show_context_menu)

        # --- Рамка добавления ---
        frame_add = tk.LabelFrame(root, text="Добавить нового ученика", padx=10, pady=10)
        frame_add.pack(fill="x", pady=5)

        tk.Label(frame_add, text="UID Карты:").grid(row=0, column=0, sticky="e", padx=5, pady=5)
        self.entry_uid = tk.Entry(frame_add, width=20)
        self.entry_uid.grid(row=0, column=1, padx=(5, 0), pady=5, sticky="ew")

        self.arrow_button = tk.Menubutton(frame_add, text="▼", width=2, relief="raised", font=("Arial", 8))
        self.arrow_button.grid(row=0, column=2, padx=(0, 5), pady=5, sticky="w")
        self.add_menu = tk.Menu(self.arrow_button, tearoff=0)
        self.arrow_button["menu"] = self.add_menu
        self.add_menu.add_command(label="Считать с датчика", command=self.start_reading_from_sensor)

        tk.Label(frame_add, text="ФИО:").grid(row=0, column=3, sticky="e", padx=5, pady=5)
        self.entry_name = tk.Entry(frame_add, width=30)
        self.entry_name.grid(row=0, column=4, padx=5, pady=5)

        tk.Label(frame_add, text="Класс:").grid(row=0, column=5, sticky="e", padx=5, pady=5)
        self.entry_class = tk.Entry(frame_add, width=10)
        self.entry_class.grid(row=0, column=6, padx=5, pady=5)

        btn_add = tk.Button(frame_add, text="Добавить", command=self.add_student_to_server, bg="#4CAF50", fg="white", font=("Arial", 10, "bold"))
        btn_add.grid(row=0, column=7, padx=15, pady=5)

        btn_refresh = tk.Button(frame_add, text="Обновить", command=self.load_students, bg="#2196F3", fg="white")
        btn_refresh.grid(row=0, column=8, padx=5, pady=5)

        self.load_students()

    # ================= КОНТЕКСТНОЕ МЕНЮ (ПРАВАЯ КНОПКА) =================
    def show_context_menu(self, event):
        # Определяем, на какую строку нажали
        item = self.tree.identify_row(event.y)
        if not item:
            return

        # Выделяем эту строку
        self.tree.selection_set(item)
        values = self.tree.item(item, "values")
        student_id = values[0]
        student_name = values[2]

        # Создаем меню
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="Изменить доступ", command=lambda: self.toggle_access(student_id))
        menu.add_separator()
        menu.add_command(label="Удалить ученика", command=lambda: self.delete_student(student_id, student_name))
        
        # Показываем меню в месте клика
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def toggle_access(self, student_id):
        """Меняет статус доступа (активен/заблокирован)"""
        try:
            res = requests.post(f"{self.get_base_url()}/student/{student_id}/toggle", headers={"X-API-Key": API_KEY})
            if res.status_code == 200:
                self.status_label.config(text="Доступ изменён.", fg="green")
                self.load_students()
            else:
                messagebox.showerror("Ошибка", "Не удалось изменить доступ.")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Нет связи с сервером: {e}")

    def delete_student(self, student_id, student_name):
        """Удаляет ученика с подтверждением"""
        confirm = messagebox.askyesno("Подтверждение", f"Вы уверены, что хотите удалить ученика {student_name}?")
        if confirm:
            try:
                res = requests.delete(f"{self.get_base_url()}/student/{student_id}", headers={"X-API-Key": API_KEY})
                if res.status_code == 200:
                    self.status_label.config(text=f"Ученик {student_name} удален.", fg="green")
                    self.load_students()
                else:
                    messagebox.showerror("Ошибка", "Не удалось удалить ученика.")
            except Exception as e:
                messagebox.showerror("Ошибка", f"Нет связи с сервером: {e}")
    # =====================================================================

    def load_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r") as f:
                    return f.read().strip()
            except:
                pass
        return "192.168.1.183"

    def save_ip(self):
        new_ip = self.entry_ip.get().strip()
        if not new_ip:
            messagebox.showwarning("Внимание", "Введите IP-адрес!")
            return
        with open(CONFIG_FILE, "w") as f:
            f.write(new_ip)
        self.server_ip = new_ip
        self.status_label.config(text=f"IP сохранён: {new_ip}", fg="green")
        self.load_students()

    def auto_find_server(self):
        self.status_label.config(text="Поиск сервера...", fg="blue")
        self.root.update()
        
        def search():
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            s.settimeout(3)
            try:
                s.sendto(b"SKUD_DISCOVER", ("255.255.255.255", UDP_PORT))
                data, addr = s.recvfrom(1024)
                if data == b"SKUD_SERVER_HERE":
                    found_ip = addr[0]
                    self.entry_ip.delete(0, tk.END)
                    self.entry_ip.insert(0, found_ip)
                    self.server_ip = found_ip
                    self.status_label.config(text=f"Сервер найден: {found_ip}", fg="green")
                    with open(CONFIG_FILE, "w") as f:
                        f.write(found_ip)
                    self.load_students()
                    return
            except Exception as e:
                self.status_label.config(text=f"Сервер не найден: {e}", fg="red")
            finally:
                s.close()
        
        threading.Thread(target=search, daemon=True).start()

    def get_base_url(self):
        return f"http://{self.server_ip}:{PORT}"

    def start_reading_from_sensor(self):
        pwd = simpledialog.askstring("Пароль", "Введите пароль администратора:", show="*")
        if not pwd:
            return
        
        self.status_label.config(text="Запрос на сервер (ожидание карты)...", fg="blue")
        self.root.update()

        try:
            res = requests.post(f"{self.get_base_url()}/start_register", json={"password": pwd}, headers={"X-API-Key": API_KEY})
            if res.status_code != 200:
                messagebox.showerror("Ошибка", "Неверный пароль!")
                self.status_label.config(text="Ошибка пароля.", fg="red")
                return
            
            def wait_for_card():
                for _ in range(30):
                    time.sleep(1)
                    try:
                        r = requests.get(f"{self.get_base_url()}/get_pending", headers={"X-API-Key": API_KEY})
                        data = r.json()
                        if data.get("status") == "ready":
                            uid = data.get("card_uid")
                            self.entry_uid.delete(0, tk.END)
                            self.entry_uid.insert(0, uid)
                            self.status_label.config(text=f"Карта считана: {uid}", fg="green")
                            return
                    except:
                        pass
                self.status_label.config(text="Время ожидания карты истекло.", fg="red")
            
            threading.Thread(target=wait_for_card, daemon=True).start()
            self.status_label.config(text="Поднесите карту к считывателю (30 сек)...", fg="blue")

        except Exception as e:
            messagebox.showerror("Ошибка", "Сервер недоступен. Проверьте IP.")

    def load_students(self):
        self.status_label.config(text="Загрузка...", fg="blue")
        try:
            response = requests.get(f"{self.get_base_url()}/students", headers={"X-API-Key": API_KEY}, timeout=5)
            if response.status_code == 200:
                students = response.json()
                for item in self.tree.get_children():
                    self.tree.delete(item)
                for s in students:
                    active_text = "Да" if s.get("active") == 1 else "Нет"
                    self.tree.insert("", "end", values=(s.get("id"), s.get("card_uid"), s.get("name"), s.get("class"), active_text))
                self.status_label.config(text=f"Загружено {len(students)} учеников.", fg="green")
        except Exception:
            self.status_label.config(text=f"Ошибка: Нет связи с {self.server_ip}.", fg="red")

    def add_student_to_server(self):
        uid = self.entry_uid.get().strip().upper()
        name = self.entry_name.get().strip()
        s_class = self.entry_class.get().strip()

        if not uid or not name:
            messagebox.showwarning("Внимание", "Заполните все поля (UID и ФИО)!")
            return

        data = {"card_uid": uid, "name": name, "class": s_class}

        try:
            response = requests.post(f"{self.get_base_url()}/register", headers={"X-API-Key": API_KEY}, json=data, timeout=5)
            if response.status_code in (200, 201):
                messagebox.showinfo("Успех", f"Ученик {name} добавлен!")
                self.entry_uid.delete(0, tk.END)
                self.entry_name.delete(0, tk.END)
                self.entry_class.delete(0, tk.END)
                self.load_students()
            else:
                try:
                    err = response.json().get("error", "Неизвестная ошибка")
                except:
                    err = response.text
                messagebox.showerror("Ошибка", f"Сервер отказал: {err}")
        except Exception:
            messagebox.showerror("Ошибка", "Нет связи с сервером. Проверьте IP.")

if __name__ == "__main__":
    root = tk.Tk()
    app = AdminApp(root)
    root.mainloop()