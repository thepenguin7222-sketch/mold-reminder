"""MQTT 連線：接收 ESP32 的資料，並送出遠端指令。"""

import json
import time

import paho.mqtt.client as mqtt

from analysis import classify_humidity
from storage import append_record

TOPIC_BASE = "course/115-1/D1576126"
TOPIC_DATA = f"{TOPIC_BASE}/data"
TOPIC_STATUS = f"{TOPIC_BASE}/status"
TOPIC_CMD = f"{TOPIC_BASE}/cmd"


def parse_payload(payload):
    """把收到的位元組轉成 dict；格式不對時回傳 None。"""
    try:
        record = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    return record if isinstance(record, dict) else None


def format_record(record):
    """把一筆讀數排成一行文字。"""
    humidity = record.get("humidity")
    if humidity is None:
        return f"溫濕度讀取失敗｜{record.get('status')}"
    limit = record.get("limit", 70)
    minutes = record.get("minutes_left")
    minutes_text = "" if minutes is None else f"｜約 {minutes:.1f} 分鐘後到門檻"
    return (f"濕度 {humidity:.0f}%（{classify_humidity(humidity, limit)}）"
            f"｜溫度 {record.get('temperature')} °C{minutes_text}"
            f"｜{record.get('status')}")


def connect(config):
    """連線到 Broker，成功回傳 client，失敗回傳 None。"""
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    if config.get("username"):
        client.username_pw_set(config["username"], config.get("password"))
    try:
        client.connect(config["host"], int(config.get("port", 1883)), keepalive=60)
    except (OSError, KeyError, ValueError) as error:
        print(f"連不上 Broker：{error}")
        return None
    return client


def watch(config, seconds, data_folder):
    """即時顯示並記錄資料，時間到就停止，回傳收到的所有讀數。"""
    records = []

    def on_connect(client, userdata, flags, reason_code, properties):
        # 寫在這裡，斷線重連後才會重新訂閱
        if reason_code.is_failure:
            print(f"Broker 拒絕連線：{reason_code}")
            return
        client.subscribe([(TOPIC_DATA, 0), (TOPIC_STATUS, 1)])
        print("已連線，等待資料。按 Ctrl+C 可提早結束")

    def on_message(client, userdata, message):
        if message.topic == TOPIC_STATUS:
            print(f"裝置狀態：{message.payload.decode('utf-8', 'replace')}")
            return
        record = parse_payload(message.payload)
        if record is None:
            print("收到格式錯誤的資料，略過")
            return
        records.append(record)
        append_record(data_folder, record)
        print(format_record(record))

    client = connect(config)
    if client is None:
        return records
    client.on_connect = on_connect
    client.on_message = on_message
    client.loop_start()
    try:
        time.sleep(seconds)
    except KeyboardInterrupt:
        print("提早結束")
    finally:
        client.loop_stop()
        client.disconnect()
    return records


def send_command(config, command):
    """送出 mute、reset 或 limit，成功送達 Broker 回傳 True。"""
    client = connect(config)
    if client is None:
        return False
    client.loop_start()
    try:
        # QoS 1：指令不能漏掉。不用 retain，避免裝置重新連線後又執行一次
        result = client.publish(TOPIC_CMD, command, qos=1, retain=False)
        result.wait_for_publish(timeout=5)
        return result.is_published()
    except (RuntimeError, ValueError) as error:
        print(f"指令送出失敗：{error}")
        return False
    finally:
        client.loop_stop()
        client.disconnect()
