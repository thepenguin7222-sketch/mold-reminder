# 租屋處防霉提醒器
# ESP32 + MicroPython + MQTT + Node-RED
# 使用前：在 Thonny 的 Tools → Manage packages 安裝 umqtt.simple

import json
import time

import dht
import machine
import network
import ubinascii
from machine import ADC, PWM, Pin
from umqtt.simple import MQTTClient

# ---------- 1. 網路設定 ----------
# 帳密放在 wifi_config.py，該檔已列入 .gitignore，不會上傳到 GitHub
try:
    import wifi_config as config
except ImportError:
    config = None
    print("找不到 wifi_config.py，改為離線運作")

topic_base = "course/115-1/D1576126"
topic_data = topic_base + "/data"       # 感測資料（JSON）
topic_status = topic_base + "/status"   # online / offline
topic_cmd = topic_base + "/cmd"         # 接收 mute / reset / limit 75

# ---------- 2. 判斷設定 ----------
DEMO = True                 # True：展示用，時間縮短；False：平常使用

humid_limit = 70            # 潮濕門檻（%），可從儀表板調整
recover_gap = 5             # 要降到門檻以下幾 % 才算改善，避免在門檻附近一直切換
hold_seconds = 10 if DEMO else 1800      # 潮濕持續多久才提醒
track_seconds = 60 if DEMO else 3600     # 提醒後追蹤多久
min_drop = 3                # 追蹤期間至少要下降幾 %，否則再次提醒
beep_seconds = 10 if DEMO else 600       # 每隔多久響一次

dark_limit = 1000           # 光線低於此值當成關燈睡覺，只亮燈不發聲（0～4095）

sample_seconds = 2 if DEMO else 120      # 多久記錄一筆濕度來預估
sample_count = 15 if DEMO else 30        # 用最近幾筆來預估
min_rate = 1 if DEMO else 0.03           # 上升低於此速度（%/分鐘）視為沒上升
loop_seconds = 2 if DEMO else 10         # 多久判斷一次，DHT11 最快 1 秒

# ---------- 3. 腳位 ----------
led_r = Pin(23, Pin.OUT, value=0)
led_g = Pin(22, Pin.OUT, value=0)
buzzer_pin = Pin(19, Pin.OUT, value=1)   # 低電位觸發，保持 1 才安靜
sensor = dht.DHT11(Pin(4))
light_power = Pin(26, Pin.OUT, value=1)  # 固定輸出 3.3V 給光敏電阻
light_adc = ADC(Pin(35))
light_adc.atten(ADC.ATTN_11DB)

# ---------- 4. 系統狀態 ----------
station = network.WLAN(network.STA_IF)
mqtt_client = None
last_mqtt_try = None
command = None              # 最近收到的遠端指令

state = "normal"            # normal、watch、alert、no_improve
humid_start = None          # 這次從什麼時候開始潮濕
alert_start = None          # 這次從什麼時候開始提醒
alert_humidity = None       # 開始提醒時的濕度
last_beep = None
muted = False
alert_count = 0
humid_seconds = 0           # 潮濕的累計秒數
last_step = None
history = []                # 最近的濕度：(秒, 濕度)
data = {}


# ---------- 5. 感測與預估 ----------
def read_light():
    """連讀 10 次取平均，數字越大越亮。"""
    total = 0
    for _ in range(10):
        total += light_adc.read()
        time.sleep_ms(5)
    return total // 10


def read_sensors():
    """讀取溫濕度和光線；DHT11 失敗時存成 None，程式繼續執行。"""
    try:
        sensor.measure()
        data["temperature"] = sensor.temperature()
        data["humidity"] = sensor.humidity()
    except OSError:
        data["temperature"] = None
        data["humidity"] = None
    data["light"] = read_light()
    data["dark"] = data["light"] < dark_limit


def add_history(humidity):
    """每隔 sample_seconds 記錄一筆濕度，只保留最近 sample_count 筆。"""
    now = time.time()
    if not history or now - history[-1][0] >= sample_seconds:
        history.append((now, humidity))
        if len(history) > sample_count:
            history.pop(0)


def get_rate():
    """用最近的濕度找出最接近的直線，斜率就是每分鐘上升幾 %。"""
    n = len(history)
    if n < 5:
        return None
    start = history[0][0]
    times = [(second - start) / 60 for second, _ in history]
    values = [humidity for _, humidity in history]
    mean_time = sum(times) / n
    mean_value = sum(values) / n
    top = 0
    bottom = 0
    for minute, value in zip(times, values):
        top += (minute - mean_time) * (value - mean_value)
        bottom += (minute - mean_time) ** 2
    return top / bottom


def get_minutes_left(humidity):
    """（門檻 − 目前濕度）÷ 上升速度；沒有在上升就回傳 None。"""
    if len(history) >= 3 and history[-1][1] < history[-3][1]:
        return None                     # 最近已經在下降，不用舊的上升資料預估
    rate = get_rate()
    if humidity >= humid_limit or rate is None or rate < min_rate:
        return None
    return round((humid_limit - humidity) / rate, 1)


# ---------- 6. 輸出 ----------
def set_led(red, green):
    """只用紅和綠兩色，同時亮就是黃色。"""
    led_r.value(red)
    led_g.value(green)


def beep(times):
    """發出提示音；靜音或關燈睡覺時不響。"""
    if muted or data["dark"]:
        return
    for _ in range(times):
        buzzer = PWM(buzzer_pin, freq=2000, duty=512)
        time.sleep(0.15)
        buzzer.deinit()
        buzzer_pin.init(Pin.OUT, value=1)
        time.sleep(0.15)


def blink_red():
    """紅燈快閃，表示提醒後沒有改善。"""
    for _ in range(4):
        set_led(1, 0)
        time.sleep(0.15)
        set_led(0, 0)
        time.sleep(0.15)
    set_led(1, 0)


# ---------- 7. Wi-Fi 與 MQTT ----------
def connect_wifi():
    """最多等 20 秒；連不上就離線運作，本地提醒不受影響。"""
    if config is None:
        return
    station.active(False)
    time.sleep(1)
    station.active(True)
    try:
        station.connect(config.WIFI_SSID, config.WIFI_PASSWORD)
        for _ in range(20):
            if station.isconnected():
                print("Wi-Fi 已連線", station.ifconfig()[0])
                return
            time.sleep(1)
    except OSError:
        pass
    print("Wi-Fi 連線失敗，先離線運作")


def on_message(topic, message):
    """收到 MQTT 指令時由 umqtt 呼叫，先記下來，由主迴圈處理。"""
    global command
    command = message.decode()
    print("收到指令：", command)


def connect_mqtt():
    """沒連上也不影響本地提醒，每 30 秒再試一次。"""
    global mqtt_client, last_mqtt_try
    if config is None or mqtt_client is not None or not station.isconnected():
        return
    if last_mqtt_try is not None and time.time() - last_mqtt_try < 30:
        return
    last_mqtt_try = time.time()
    try:
        client = MQTTClient(
            ubinascii.hexlify(machine.unique_id()), config.BROKER_ADDR,
            port=config.BROKER_PORT, user=config.MQTT_USER or None,
            password=config.MQTT_PASSWORD or None, keepalive=60)
        client.set_callback(on_message)
        # 裝置突然斷線時，broker 會代替它發布 offline
        client.set_last_will(topic_status, "offline", retain=True, qos=1)
        client.connect()
        client.subscribe(topic_cmd, qos=1)
        client.publish(topic_status, "online", retain=True, qos=1)
        mqtt_client = client
        print("MQTT 已連線")
    except Exception as error:
        print("MQTT 連線失敗：", error)


def mqtt_lost():
    """記錄斷線，主迴圈會再重連。"""
    global mqtt_client
    mqtt_client = None
    print("MQTT 斷線，稍後重連")


def publish_data(status):
    """把這次的讀值整理成 JSON，印在 Thonny 並發布到 MQTT。"""
    data["status"] = status
    data["state"] = state
    data["limit"] = humid_limit
    data["muted"] = muted
    data["alert_count"] = alert_count
    data["humid_minutes"] = round(humid_seconds / 60, 1)
    text = json.dumps(data)
    print(text)
    if mqtt_client is not None:
        try:
            mqtt_client.publish(topic_data, text.encode())
        except OSError:
            mqtt_lost()


def wait(seconds):
    """等待時繼續收指令，並定時 ping 讓 broker 知道裝置還在。"""
    start = time.ticks_ms()
    last_ping = start
    while time.ticks_diff(time.ticks_ms(), start) < seconds * 1000:
        if mqtt_client is not None:
            try:
                mqtt_client.check_msg()
                if time.ticks_diff(time.ticks_ms(), last_ping) > 20000:
                    mqtt_client.ping()
                    last_ping = time.ticks_ms()
            except OSError:
                mqtt_lost()
        time.sleep_ms(100)


# ---------- 8. 判斷 ----------
def handle_command():
    """處理遠端指令：mute 切換靜音、reset 重新開始、limit 數字 調整門檻。"""
    global command, muted, humid_limit
    current = command
    command = None
    if current is None:
        return
    if current == "mute":
        muted = not muted
    elif current == "reset":
        reset_state()
    elif current.startswith("limit "):
        try:
            value = int(current[6:])
        except ValueError:
            print("門檻格式錯誤")
            return
        if 40 <= value <= 90:
            humid_limit = value
            reset_state()
        else:
            print("門檻要在 40 到 90 之間")
    else:
        print("不認識的指令")


def reset_state():
    """回到正常狀態，重新開始計時。"""
    global state, humid_start, alert_start, alert_humidity, last_beep
    state = "normal"
    humid_start = None
    alert_start = None
    alert_humidity = None
    last_beep = None


def update_state(humidity, now):
    """依濕度和時間決定狀態，回傳要顯示的文字。"""
    global state, humid_start, alert_start, alert_humidity, alert_count
    if state in ("alert", "no_improve"):
        if humidity <= humid_limit - recover_gap:
            reset_state()
            return "濕度已改善"
        if state == "alert" and now - alert_start >= track_seconds:
            if alert_humidity - humidity < min_drop:
                state = "no_improve"
            else:                       # 有在下降，用現在的濕度再追蹤一輪
                alert_start = now
                alert_humidity = humidity
        if state == "no_improve":
            return "提醒後濕度沒有下降，請檢查門窗或除濕機水箱"
        return "潮濕太久，請除濕或通風"

    if humidity < humid_limit:
        state = "normal"
        humid_start = None
        return "正常"
    if humid_start is None:
        humid_start = now
    if now - humid_start >= hold_seconds:
        state = "alert"
        alert_start = now
        alert_humidity = humidity
        alert_count += 1
        return "潮濕太久，請除濕或通風"
    state = "watch"
    return "濕度偏高，觀察中"


def show_state(now):
    """依狀態控制燈號和聲音。"""
    global last_beep
    if state == "normal":
        set_led(0, 1)                   # 綠燈
    elif state == "watch":
        set_led(1, 1)                   # 黃燈
    else:
        set_led(1, 0)                   # 紅燈
        if last_beep is None or now - last_beep >= beep_seconds:
            last_beep = now
            beep(3 if state == "no_improve" else 2)
        if state == "no_improve":
            blink_red()


def control_step():
    """感測 → 判斷 → 動作"""
    global humid_seconds, last_step
    handle_command()
    read_sensors()
    now = time.time()
    humidity = data["humidity"]
    data["minutes_left"] = None
    if humidity is None:
        last_step = now
        publish_data("DHT11 讀取失敗")
        return

    add_history(humidity)
    data["minutes_left"] = get_minutes_left(humidity)
    if humidity >= humid_limit and last_step is not None:
        humid_seconds += now - last_step
    last_step = now
    status = update_state(humidity, now)
    show_state(now)
    publish_data(status)


# ---------- 9. 主程式 ----------
def main():
    """連線後不斷重複控制流程；結束時關閉燈和聲音。"""
    try:
        connect_wifi()
        while True:
            connect_mqtt()
            control_step()
            wait(loop_seconds)
    except KeyboardInterrupt:
        print("使用者中斷")
    finally:
        set_led(0, 0)
        buzzer_pin.value(1)
        print("系統已停止")


if __name__ == "__main__":
    main()
