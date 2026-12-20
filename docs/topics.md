# MQTT Topic 規劃表

Broker：`broker.hivemq.com`，連接埠 1883，公開服務，不需要帳密。

| Topic | 方向 | Payload 範例 | QoS | Retain | 說明 |
|---|---|---|---|---|---|
| course/115-1/D1576126/data | ESP32 → Broker | `{"temperature":26,"humidity":72,"light":2000,"dark":false,"minutes_left":null,"status":"濕度偏高，觀察中","state":"watch","limit":70,"muted":false,"alert_count":0,"humid_minutes":0.1}` | 0 | 否 | 展示模式約每 2 秒一筆，平常約每 10 秒一筆 |
| course/115-1/D1576126/status | ESP32 → Broker | `online`、`offline` | 1 | 是 | offline 由遺囑訊息（LWT）發布 |
| course/115-1/D1576126/cmd | Node-RED、Python → ESP32 | `mute`、`reset`、`limit 75` | 1 | 否 | 切換靜音、解除提醒、調整門檻 |

## 選擇理由

- data 用 QoS 0：漏掉一筆，下一筆很快就會補上，不需要重送。
- data 不用 retain：避免新開的儀表板把舊濕度當成現在的濕度。
- status 用 QoS 1 和 retain：連線狀態不常變，不能漏掉，新開的儀表板也要立刻看到。
- cmd 用 QoS 1：指令不能漏掉。
- cmd 不用 retain：否則 ESP32 每次重新連線都會再收到舊的 mute，靜音狀態就會被切換。

QoS 1 可能重複送達。reset 和 limit 重複執行結果相同；mute 若重複會切換兩次，可從儀表板的「聲音」欄確認。

## 失效處理

| 狀況 | 程式的處理 |
|---|---|
| Wi-Fi 連不上 | 等 20 秒後改為離線運作，燈號和提示音照常 |
| Broker 連不上或中途斷線 | 每 30 秒重試一次，儀表板顯示 offline |
| DHT11 讀到 None | 這次不判斷，保留原本狀態，顯示讀取失敗 |
| 指令格式錯誤或門檻超出 40～90 | 忽略並顯示原因 |
| 電腦端收到格式錯誤的資料 | 略過該筆並提示 |
