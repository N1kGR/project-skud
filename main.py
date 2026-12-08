import network
import urequests
import time
from machine import Pin, SPI, PWM
import NFC_PN532 as nfc

# --- НАСТРОЙКИ ---
WIFI_SSID = "POCO M5s"
WIFI_PASS = "ghostrider nik"
SERVER_IP = "10.168.119.131"
API_KEY = "skud_secret_key_2026_xyz"
# -----------------

# Настройка серво (пин 13)
servo = PWM(Pin(13), freq=50)
servo.duty(77)  # Начальное положение (закрыто)

def open_lock():
    print("Открываю штангу...")
    servo.duty(115)     # Поворот
    time.sleep(5)       # Ждем ровно 5 секунд
    print("Закрываю штангу...")
    servo.duty(77)      # Возврат
    time.sleep(1)       # Пауза, чтобы серва успела доехать

# ==========================================
# ШАГ 1: ИНИЦИАЛИЗАЦИЯ PN532 (один раз)
# ==========================================
print("--- ИНИЦИАЛИЗАЦИЯ PN532 ---")
spi = SPI(1, baudrate=1000000, polarity=0, phase=0, sck=Pin(18), mosi=Pin(23), miso=Pin(19))
cs = Pin(5, Pin.OUT)
cs.on()

pn532 = nfc.PN532(spi, cs)
pn532.SAM_configuration()
print("Датчик готов.")

# ==========================================
# ШАГ 2: ПОДКЛЮЧЕНИЕ К WI-FI (с переподключением)
# ==========================================
def connect_wifi():
    print("Подключение к Wi-Fi...")
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        wlan.connect(WIFI_SSID, WIFI_PASS)
        timeout = 15
        while not wlan.isconnected() and timeout > 0:
            print(".", end="")
            time.sleep(1)
            timeout -= 1
    if wlan.isconnected():
        print("\nWi-Fi подключен! IP:", wlan.ifconfig()[0])
        return True
    else:
        print("\nОШИБКА: Не удалось подключиться к Wi-Fi")
        return False

connect_wifi()

# ==========================================
# ШАГ 3: ОСНОВНОЙ ЦИКЛ
# ==========================================
print("\nОжидание карты...")

while True:
    try:
        uid = pn532.read_passive_target(timeout=500)
        
        if uid is not None:
            uid_str = "".join(["%02X" % b for b in uid])
            print("Найдена карта. UID:", uid_str)
            
            # Проверяем, не отвалился ли Wi-Fi
            wlan = network.WLAN(network.STA_IF)
            if not wlan.isconnected():
                print("Wi-Fi разорван, переподключение...")
                connect_wifi()
            
            url = "http://" + SERVER_IP + ":8080/scan"
            payload = '{"card_uid": "' + uid_str + '"}'
            headers = {
                "Content-Type": "application/json",
                "X-API-Key": API_KEY
            }
            
            print("Отправка на сервер...")
            try:
                response = urequests.post(url, data=payload, headers=headers)
                print("Ответ сервера:", response.text)
                
                # Если сервер сказал OPEN — открываем
                if '"status":"OPEN"' in response.text:
                    open_lock()
                else:
                    print("Доступ запрещён.")
                
                response.close()
            except Exception as e:
                print("Ошибка отправки:", e)
            
            time.sleep(2) # Пауза после обработки карты
    
    except Exception as e:
        print("Критическая ошибка в цикле:", e)
        time.sleep(2) # Не даём циклу крутиться слишком быстро при ошибке
    
    time.sleep(0.1)