# 租屋處防霉提醒器

房間潮濕太久就提醒，提醒後追蹤濕度有沒有真的下降。

115-1 基礎程式設計（一）期末專題　人工智慧二　D1576126　陳樺

GitHub：https://github.com/thepenguin7222-sketch/mold-reminder

## 1. 情境與使用者故事

租屋處通風不好時容易潮濕，衣服和書放久會發霉。一般濕度計要自己去看，等聞到霉味通常已經太晚。

> 身為在外租屋的大學生，我希望房間潮濕太久時收到提醒，並知道處理後有沒有改善，因為濕度過高會讓東西發霉、產生壁癌，也可能影響身體。

## 2. 硬體清單

| 元件 | 型號 | 數量 |
|---|---|---|
| ESP32 開發板 | 30 腳 | 1 |
| 溫濕度感測器 | DHT11 模組 | 1 |
| 光敏電阻 | | 1 |
| RGB LED | 共陰極 | 1 |
| 無源蜂鳴器 | MH-FMD | 1 |
| 電阻 | 220Ω × 2、10kΩ × 1 | 3 |
| 麵包板 | | 2 |
| 公對公杜邦線 | | 8 |

### 接線表

| 元件 | 元件腳位 | ESP32 腳位 | 電壓 | 備註 |
|---|---|---|---|---|
| DHT11 | DATA | GPIO4 | 3.3V | VCC 接 3V3 |
| 光敏電阻 | 第一腳 | GPIO26 | 3.3V | GPIO26 固定輸出 3.3V |
| 光敏電阻 | 第二腳 | GPIO35 | 3.3V | 再經 10kΩ 接 GND |
| RGB LED | 紅 | GPIO23 | 3.3V | 串 220Ω |
| RGB LED | 綠 | GPIO22 | 3.3V | 串 220Ω，最長腳接 GND |
| 蜂鳴器 | I/O | GPIO19 | 3.3V | VCC 接 3V3，低電位觸發 |

![接線圖](docs/wiring.png)

## 3. 系統架構圖與裝置爆炸圖

![系統與網路架構圖](docs/architecture.png)

![裝置爆炸圖](docs/exploded_view.png)

## 4. MQTT Topic

| Topic | 方向 | QoS | Retain |
|---|---|---|---|
| course/115-1/D1576126/data | ESP32 → Broker | 0 | 否 |
| course/115-1/D1576126/status | ESP32 → Broker | 1 | 是 |
| course/115-1/D1576126/cmd | Node-RED、Python → ESP32 | 1 | 否 |

Payload 範例、選擇理由和斷線處理見 [docs/topics.md](docs/topics.md)。

## 5. 安裝與執行

### 電腦端

需要先安裝 [uv](https://docs.astral.sh/uv/)。以下指令都在專案根目錄執行。

```
uv sync
cp src/broker_config.example.json src/broker_config.json
uv run src/main.py
```

設定檔預設使用公開的 `broker.hivemq.com`，不需要帳密；要換成其他 Broker，修改 `src/broker_config.json` 再執行最後一行。沒有硬體或 Broker 時，選單 4 的試算仍可使用。

執行測試：

```
uv run tests/test_functions.py
```

### ESP32

1. 在 Thonny 的 Tools → Manage packages 安裝 `umqtt.simple`。
2. 執行 `esp32/test_parts.py`，確認燈、蜂鳴器和感測器正常。
3. 把 `esp32/wifi_config.example.py` 複製成 `wifi_config.py`，填入 Wi-Fi 名稱和密碼，Broker 預設為 `broker.hivemq.com`。
4. 把 `wifi_config.py` 和 `esp32/main.py` 存到 ESP32，重新啟動。

`main.py` 的 `DEMO = True` 是展示模式，潮濕 10 秒就提醒；平常使用改成 `False`，潮濕 30 分鐘才提醒。

### Node-RED

1. 在「節點管理」安裝 `node-red-dashboard`。
2. 匯入 `node-red/flow.json`。
3. 按 Deploy。Broker 已設為 `broker.hivemq.com`，要和 ESP32 使用同一個。
4. 開啟 `http://localhost:1880/ui`。

### 執行畫面

![實機照片](docs/board.jpg)

![Node-RED 流程](docs/flow.jpg)

![儀表板](docs/dashboard.jpg)

## 6. 檔案說明

| 檔案 | 內容 |
|---|---|
| src/main.py | 選單和輸入檢查 |
| src/monitor.py | MQTT 連線、接收資料、送出指令 |
| src/analysis.py | 統計、預估、狀態判斷 |
| src/storage.py | csv、json 讀寫，遞迴尋找資料檔 |
| esp32/main.py | 感測、判斷、提醒、MQTT |
| esp32/test_parts.py | 零件測試 |
| node-red/flow.json | 儀表板 |
| tests/test_functions.py | 關鍵函式測試 |

## 7. 已知問題與未來工作

- DHT11 的濕度誤差約 ±5%，適合看趨勢，不適合精密量測。未來可換 DHT22。
- 只能提醒，不能自動開除濕機。未來可加繼電器或智慧插座。
- 只量一個位置，衣櫃裡可能更潮濕。未來可增加節點，用萬用字元 `+` 同時監看。
- 目前使用公開 Broker，任何人都能看到訊息或送出指令，所以不傳個人資料。未來可改用有帳密和 TLS 加密的 Broker。

## 8. 參考資料與 AI 使用聲明

- 周永振，基礎程式設計（一）ESP32、MQTT、Node-RED 課程講義
- MicroPython 文件：https://docs.micropython.org
- Eclipse Paho Python Client：https://pypi.org/project/paho-mqtt/
- Node-RED 文件：https://nodered.org/docs

### AI 使用聲明

**工具：** Claude

**用途：** 討論題目，產生程式、接線圖、架構圖、文件和投影片的初稿，並協助排除連線問題。

**我的修改：**

1. 確認手邊零件後，把題目從需要母對公線和 20kΩ 電阻的除濕機水箱，改成現有零件做得到的防霉提醒器。
2. 自己完成接線，並修正兩處錯誤：220Ω 兩腳插在同一側、10kΩ 接到 VIN。
3. 量測光敏電阻，遮住約 471～561、平常約 2430，據此把夜間門檻從 500 改成 1000。
4. 重設 ESP32、Node-RED 和電腦端的連線，改用同一個公開 Broker，並調整熱點讓板子連得上。
5. 修改投影片內容並完成最後審閱。

**我的驗證：** 在實機完成 T1～T9 測試，並確認儀表板和電腦端都能收到資料、送出指令。
