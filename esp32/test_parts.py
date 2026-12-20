# 零件測試：不需要 Wi-Fi，在 Thonny 按執行
import time
import dht
from machine import ADC, PWM, Pin

red = Pin(23, Pin.OUT, value=0)
green = Pin(22, Pin.OUT, value=0)
buzzer_pin = Pin(19, Pin.OUT, value=1)
sensor = dht.DHT11(Pin(4))
light_power = Pin(26, Pin.OUT, value=1)     # 固定輸出 3.3V 給光敏電阻
light = ADC(Pin(35))
light.atten(ADC.ATTN_11DB)

print("1. 紅燈")
red.value(1); time.sleep(1); red.value(0)
print("2. 綠燈")
green.value(1); time.sleep(1); green.value(0)
print("3. 黃燈（紅加綠）")
red.value(1); green.value(1); time.sleep(1); red.value(0); green.value(0)
print("4. 蜂鳴器響兩聲")
for _ in range(2):
    buzzer = PWM(buzzer_pin, freq=2000, duty=512)
    time.sleep(0.2)
    buzzer.deinit()
    buzzer_pin.init(Pin.OUT, value=1)
    time.sleep(0.2)

print("5. 對 DHT11 哈氣，再用手遮光敏電阻。按 Ctrl+C 停止")
while True:
    try:
        sensor.measure()
        room = "溫度 {} 度，濕度 {}%".format(sensor.temperature(), sensor.humidity())
    except OSError:
        room = "DHT11 讀取失敗"
    print(room, "，光線", light.read())
    time.sleep(2)
