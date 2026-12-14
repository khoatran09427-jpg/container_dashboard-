"""Giả lập mạch cảm biến: gửi dữ liệu về máy chủ mỗi 3 giây."""
import json
import os
import random
import time
import urllib.request

URL = "http://127.0.0.1:5000/api/readings"
API_KEY = os.environ.get("API_KEY", "dev-key")

state = {  # tag: [nhiệt độ, độ ẩm, cửa mở]
    "TAG-A001": [4.5, 60.0, False],
    "TAG-A002": [9.2, 68.0, False],
    "TAG-A003": [22.0, 55.0, True],
    "TAG-A004": [-18.0, 50.0, False],
}

while True:
    for tag, s in state.items():
        s[0] += random.uniform(-0.3, 0.3)
        s[1] = min(100, max(0, s[1] + random.uniform(-1, 1)))
        if random.random() < 0.03:
            s[2] = not s[2]
        body = json.dumps({"tag": tag, "temp": round(s[0], 1),
                           "hum": round(s[1], 1), "door_open": s[2]}).encode()
        req = urllib.request.Request(URL, body, {"Content-Type": "application/json",
                                                 "X-API-Key": API_KEY})
        try:
            urllib.request.urlopen(req, timeout=5).close()
        except OSError as e:
            print("Không gửi được:", e)
    print("Đã gửi dữ liệu")
    time.sleep(3)
