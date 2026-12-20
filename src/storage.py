"""資料的儲存與讀取：感測資料存 csv，設定與統計存 json。"""

import csv
import json
from datetime import datetime
from pathlib import Path

FIELDS = ["time", "temperature", "humidity", "light", "minutes_left",
          "status", "limit", "alert_count", "humid_minutes"]


def load_json(path):
    """讀取 json 檔；檔案不存在或格式錯誤時回傳 None。"""
    try:
        with open(path, encoding="utf-8") as file:
            return json.load(file)
    except (OSError, json.JSONDecodeError) as error:
        print(f"無法讀取 {path}：{error}")
        return None


def save_json(path, content):
    """把 dict 存成 json 檔，成功回傳 True。"""
    try:
        with open(path, "w", encoding="utf-8") as file:
            json.dump(content, file, ensure_ascii=False, indent=2)
        return True
    except OSError as error:
        print(f"無法寫入 {path}：{error}")
        return False


def append_record(data_folder, record):
    """把一筆讀數加到當天的 csv，例如 data/2026-12/2026-12-21.csv。"""
    now = datetime.now()
    folder = Path(data_folder) / now.strftime("%Y-%m")
    path = folder / now.strftime("%Y-%m-%d.csv")
    row = {"time": now.strftime("%Y-%m-%d %H:%M:%S")}
    for field in FIELDS[1:]:
        row[field] = record.get(field)
    try:
        folder.mkdir(parents=True, exist_ok=True)
        is_new_file = not path.exists()
        with open(path, "a", newline="", encoding="utf-8-sig") as file:
            writer = csv.DictWriter(file, fieldnames=FIELDS)
            if is_new_file:
                writer.writeheader()
            writer.writerow(row)
        return True
    except OSError as error:
        print(f"無法寫入 {path}：{error}")
        return False


def find_csv_files(folder):
    """遞迴找出資料夾和所有子資料夾裡的 csv。

    資料按月份分資料夾，之後也可能再多一層，
    所以遇到資料夾就呼叫自己，不用先知道有幾層。
    終止條件：資料夾裡沒有子資料夾時，不再往下呼叫。
    """
    found = []
    try:
        items = sorted(Path(folder).iterdir())
    except OSError:
        return found
    for item in items:
        if item.is_dir():
            found.extend(find_csv_files(item))
        elif item.suffix == ".csv":
            found.append(item)
    return found


def load_records(path):
    """讀取一個 csv，回傳由 dict 組成的 list。"""
    try:
        with open(path, newline="", encoding="utf-8-sig") as file:
            return list(csv.DictReader(file))
    except (OSError, csv.Error) as error:
        print(f"無法讀取 {path}：{error}")
        return []
