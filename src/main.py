"""防霉提醒器：電腦端主程式。"""

from pathlib import Path

from analysis import (classify_humidity, estimate_minutes, humid_percent,
                      summarize)
from monitor import send_command, watch
from storage import find_csv_files, load_json, load_records, save_json

PROJECT_FOLDER = Path(__file__).resolve().parent.parent
DATA_FOLDER = PROJECT_FOLDER / "data"
CONFIG_PATH = Path(__file__).resolve().parent / "broker_config.json"

MENU = """
防霉提醒器
1. 即時監看並記錄
2. 查看統計
3. 送出指令
4. 試算多久會變潮濕
0. 離開"""


def ask_number(prompt, low, high):
    """重複詢問，直到輸入範圍內的數字。"""
    while True:
        text = input(f"{prompt}（{low}～{high}）：").strip()
        try:
            number = float(text)
        except ValueError:
            print("請輸入數字")
            continue
        if low <= number <= high:
            return number
        print(f"請輸入 {low} 到 {high} 之間的數字")


def show_statistics():
    """統計每天的溫濕度和潮濕比例，並存成 summary.json。"""
    paths = find_csv_files(DATA_FOLDER)
    if not paths:
        print("還沒有資料，請先執行功能 1")
        return
    limit = ask_number("潮濕門檻 %", 40, 90)
    report = {}
    for path in paths:
        records = load_records(path)
        report[path.stem] = {
            "humidity": summarize(records, "humidity"),
            "temperature": summarize(records, "temperature"),
            "humid_percent": humid_percent(records, limit),
        }
    for day, result in report.items():
        print(f"\n{day}")
        for name, unit, stats in [("濕度", "%", result["humidity"]),
                                  ("溫度", "°C", result["temperature"])]:
            if stats is None:
                print(f"  {name}：沒有有效資料")
            else:
                print(f"  {name}：平均 {stats['average']:.2f} {unit}，"
                      f"最高 {stats['max']:.1f}，最低 {stats['min']:.1f}，"
                      f"共 {stats['count']} 筆")
        if result["humid_percent"] is not None:
            print(f"  達到 {limit:.0f}% 的時間比例：{result['humid_percent']:.1f}%")
    if save_json(DATA_FOLDER / "summary.json", report):
        print("\n統計已存到 data/summary.json")


def run_watch():
    """詢問監看時間並開始記錄。"""
    config = load_json(CONFIG_PATH)
    if config is None:
        print("請先把 broker_config.example.json 複製成 broker_config.json 並填好")
        return
    minutes = ask_number("要監看幾分鐘", 0.1, 1440)
    records = watch(config, minutes * 60, DATA_FOLDER)
    print(f"共收到 {len(records)} 筆資料")


def run_command():
    """選擇指令並送給 ESP32。"""
    config = load_json(CONFIG_PATH)
    if config is None:
        return
    commands = {"1": "mute", "2": "reset"}
    choice = input("1. 切換靜音　2. 解除提醒　3. 調整門檻：").strip()
    if choice == "3":
        command = f"limit {ask_number('新的門檻 %', 40, 90):.0f}"
    elif choice in commands:
        command = commands[choice]
    else:
        print("沒有這個選項")
        return
    sent = send_command(config, command)
    print("指令已送到 Broker" if sent else "指令沒有送出")


def run_estimate():
    """不需要硬體，用手動輸入的數字試算。"""
    humidity = ask_number("目前濕度 %", 0, 100)
    limit = ask_number("潮濕門檻 %", 40, 90)
    rate = ask_number("每分鐘上升幾 %", 0, 50)
    minutes = estimate_minutes(humidity, limit, rate)
    print(f"目前狀態：{classify_humidity(humidity, limit)}")
    if minutes is None:
        print("濕度沒有上升，無法預估")
    else:
        print(f"預估 {minutes:.1f} 分鐘後達到門檻")


def main():
    """顯示選單，直到使用者選擇離開。"""
    actions = {"1": run_watch, "2": show_statistics,
               "3": run_command, "4": run_estimate}
    while True:
        print(MENU)
        choice = input("請選擇：").strip()
        if choice == "0":
            print("程式結束")
            break
        if choice in actions:
            actions[choice]()
        else:
            print("沒有這個選項")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\n程式結束")
