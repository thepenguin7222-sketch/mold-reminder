"""用 assert 檢查關鍵函式，不需要硬體。執行：uv run tests/test_functions.py"""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from analysis import (classify_humidity, estimate_minutes, humid_percent,
                      summarize)
from monitor import format_record, parse_payload
from storage import append_record, find_csv_files, load_records


def test_estimate():
    assert estimate_minutes(60, 70, 2) == 5
    assert estimate_minutes(75, 70, 2) == 0
    assert estimate_minutes(60, 70, 0) is None


def test_classify():
    assert classify_humidity(64) == "正常"
    assert classify_humidity(65) == "接近門檻"
    assert classify_humidity(70) == "潮濕"
    assert classify_humidity(None) == "讀取失敗"


def test_summarize():
    records = [{"humidity": "60"}, {"humidity": ""}, {"humidity": "80"}]
    assert summarize(records, "humidity") == {
        "count": 2, "average": 70.0, "max": 80.0, "min": 60.0}
    assert summarize([], "humidity") is None
    assert humid_percent(records, 70) == 50
    assert humid_percent([], 70) is None


def test_payload():
    assert parse_payload(b'{"humidity": 65}') == {"humidity": 65}
    assert parse_payload(b"not json") is None
    assert parse_payload(b"[1, 2]") is None
    assert "讀取失敗" in format_record({"humidity": None, "status": "異常"})


def test_storage():
    with tempfile.TemporaryDirectory() as folder:
        assert append_record(folder, {"humidity": 65, "light": None})
        assert append_record(folder, {"humidity": 66, "light": 900})
        deeper = Path(folder) / "backup" / "old"
        deeper.mkdir(parents=True)
        (deeper / "a.csv").write_text("time,humidity\n", encoding="utf-8")
        assert len(find_csv_files(folder)) == 2
        newest = [path for path in find_csv_files(folder) if path.name != "a.csv"][0]
        assert [row["humidity"] for row in load_records(newest)] == ["65", "66"]
    assert find_csv_files("不存在的資料夾") == []


if __name__ == "__main__":
    for test in [test_estimate, test_classify, test_summarize, test_payload, test_storage]:
        test()
        print(f"{test.__name__} 通過")
