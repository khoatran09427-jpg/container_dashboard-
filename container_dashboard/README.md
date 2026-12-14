# Web Dashboard giám sát container

## Cài đặt
1. Cài Python 3 (trên Windows nhớ chọn "Add python.exe to PATH") và Visual Studio Code kèm extension Python.
2. Giải nén, mở thư mục `container_dashboard` bằng VS Code, mở Terminal.
3. Tạo môi trường ảo và cài thư viện:

Windows (PowerShell):

    py -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    .venv\Scripts\python app.py

macOS / Linux:

    python3 -m venv .venv
    .venv/bin/python -m pip install -r requirements.txt
    .venv/bin/python app.py

4. Mở thêm một Terminal thứ hai và chạy bộ giả lập:
   `.venv\Scripts\python simulator.py` (Windows) hoặc `.venv/bin/python simulator.py`.
5. Mở http://127.0.0.1:5000

Lưu ý: `debug=True` chỉ dùng khi lập trình trên máy cá nhân. Khi mở cho thiết bị khác truy cập
(`host="0.0.0.0"`) thì phải tắt debug.

## Cấu hình TAG và mã QR
- Vào mục "Quản lý TAG", mật khẩu mặc định `admin123`.

### Quét QR bằng điện thoại (cùng Wi-Fi)
Tìm địa chỉ IPv4 của máy tính (Windows: `ipconfig`; macOS/Linux: `ifconfig` hoặc `ip a`),
ví dụ `192.168.1.10`. Dừng máy chủ (Ctrl+C) rồi chạy lại:

Windows (PowerShell):

    $env:HOST="0.0.0.0"; $env:ADMIN_PASSWORD="mat-khau-cua-ban"; $env:PUBLIC_URL="http://192.168.1.10:5000"
    .venv\Scripts\python app.py

macOS / Linux:

    HOST=0.0.0.0 ADMIN_PASSWORD=mat-khau-cua-ban PUBLIC_URL=http://192.168.1.10:5000 .venv/bin/python app.py

Chỉ dùng cách này trong mạng nội bộ tin cậy (kết nối không mã hóa).

## Cấu trúc
- `app.py`: máy chủ Flask, cơ sở dữ liệu SQLite (`data.db`, tự tạo), kiểm tra ngưỡng
- `simulator.py`: giả lập mạch cảm biến
- `templates/`, `static/`: giao diện

## Dữ liệu mạch cần gửi
`POST /api/readings`, header `X-API-Key: dev-key`, `Content-Type: application/json`

    {"tag": "TAG-A001", "temp": 4.5, "hum": 60.0, "door_open": false}

Khi nối ESP32: đặt biến môi trường `HOST=0.0.0.0` (debug tự tắt), đổi `API_KEY`,
và cho ESP32 gửi tới `http://<IP máy tính>:5000/api/readings` trong cùng mạng Wi-Fi.
