"""計算功能：統計、預估剩餘時間、狀態判斷。"""


def to_number(text):
    """把文字轉成浮點數；空白或無法轉換時回傳 None。"""
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def summarize(records, field):
    """計算某個欄位的筆數、平均、最大和最小值；沒有資料回傳 None。"""
    values = []
    for record in records:
        value = to_number(record.get(field))
        if value is not None:
            values.append(value)
    if not values:
        return None
    return {
        "count": len(values),
        "average": round(sum(values) / len(values), 2),
        "max": max(values),
        "min": min(values),
    }


def humid_percent(records, limit):
    """計算濕度達到門檻的筆數占幾 %；沒有資料回傳 None。"""
    values = [to_number(record.get("humidity")) for record in records]
    values = [value for value in values if value is not None]
    if not values:
        return None
    humid_count = sum(1 for value in values if value >= limit)
    return round(humid_count * 100 / len(values), 1)


def estimate_minutes(humidity, limit, rate):
    """預估幾分鐘後到達潮濕門檻。

    公式：（門檻 − 目前濕度）÷ 上升速度
    濕度沒有上升時無法預估，回傳 None。
    """
    if rate <= 0:
        return None
    return max(0, limit - humidity) / rate


def classify_humidity(humidity, limit=70):
    """依濕度回傳狀態文字。"""
    if humidity is None:
        return "讀取失敗"
    if humidity >= limit:
        return "潮濕"
    if humidity >= limit - 5:
        return "接近門檻"
    return "正常"
