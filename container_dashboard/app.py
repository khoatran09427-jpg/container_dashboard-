import hmac
import math
import os
import secrets
import sqlite3
import time
from contextlib import closing
from functools import wraps
from pathlib import Path

from flask import (Flask, Response, abort, flash, jsonify, redirect,
                   render_template, request, session, url_for)
from reportlab.graphics import renderSVG
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing

app = Flask(__name__)
DB_PATH = Path(__file__).with_name("data.db")
API_KEY = os.environ.get("API_KEY", "khoa2026xyz")
OFFLINE_AFTER = 60  # số giây không có dữ liệu thì coi là mất tín hiệu
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "123456abc")
PUBLIC_URL = os.environ.get("PUBLIC_URL", "").rstrip("/")  # địa chỉ ghi vào mã QR
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

SCHEMA = """
CREATE TABLE IF NOT EXISTS containers (
    tag TEXT PRIMARY KEY, name TEXT NOT NULL,
    temp_min REAL NOT NULL, temp_max REAL NOT NULL, hum_max REAL NOT NULL);
CREATE TABLE IF NOT EXISTS readings (
    id INTEGER PRIMARY KEY, tag TEXT NOT NULL REFERENCES containers(tag),
    temp REAL NOT NULL, hum REAL NOT NULL, door_open INTEGER NOT NULL, ts REAL NOT NULL);
CREATE INDEX IF NOT EXISTS idx_readings_tag ON readings(tag, id);
CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY, tag TEXT NOT NULL REFERENCES containers(tag),
    kind TEXT NOT NULL, message TEXT NOT NULL, started REAL NOT NULL, ended REAL);
"""

SAMPLE = [
    ("TAG-A001", "CONT-001", 2, 8, 75),
    ("TAG-A002", "CONT-002", 2, 8, 75),
    ("TAG-A003", "CONT-003", 15, 30, 70),
    ("TAG-A004", "CONT-004", -22, -15, 70),
]


def connect():
    db = sqlite3.connect(DB_PATH, timeout=15)
    db.row_factory = sqlite3.Row
    return db


def init_db():
    with closing(connect()) as db, db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript(SCHEMA)
        db.executemany("INSERT OR IGNORE INTO containers VALUES (?,?,?,?,?)", SAMPLE)


def update_alerts(db, c, temp, hum, door_open, now):
    """Chỉ ghi lịch sử khi cảnh báo bắt đầu hoặc kết thúc."""
    checks = {
        "temp_high": (temp > c["temp_max"], f"Nhiệt độ cao: {temp} °C (tối đa {c['temp_max']:g} °C)"),
        "temp_low": (temp < c["temp_min"], f"Nhiệt độ thấp: {temp} °C (tối thiểu {c['temp_min']:g} °C)"),
        "hum_high": (hum > c["hum_max"], f"Độ ẩm cao: {hum} % (tối đa {c['hum_max']:g} %)"),
        "door": (door_open, "Cửa container bị mở"),
    }
    for kind, (active, message) in checks.items():
        row = db.execute("SELECT id FROM alerts WHERE tag=? AND kind=? AND ended IS NULL",
                         (c["tag"], kind)).fetchone()
        if active and not row:
            db.execute("INSERT INTO alerts (tag, kind, message, started) VALUES (?,?,?,?)",
                       (c["tag"], kind, message, now))
        elif not active and row:
            db.execute("UPDATE alerts SET ended=? WHERE id=?", (now, row["id"]))


@app.post("/api/readings")
def add_reading():
    """Nơi bộ giả lập (sau này là ESP32) gửi dữ liệu về."""
    if request.headers.get("X-API-Key") != API_KEY:
        return jsonify(error="Sai API key"), 401
    data = request.get_json(silent=True)
    try:
        tag = str(data["tag"])
        temp = round(float(data["temp"]), 1)
        hum = round(float(data["hum"]), 1)
        door_open = data["door_open"]
        if not (math.isfinite(temp) and math.isfinite(hum) and door_open in (True, False)):
            raise ValueError
    except (TypeError, KeyError, ValueError):
        return jsonify(error="Dữ liệu không hợp lệ"), 400

    now = time.time()
    with closing(connect()) as db, db:
        c = db.execute("SELECT * FROM containers WHERE tag=?", (tag,)).fetchone()
        if not c:
            return jsonify(error="TAG chưa đăng ký"), 404
        db.execute("INSERT INTO readings (tag, temp, hum, door_open, ts) VALUES (?,?,?,?,?)",
                   (tag, temp, hum, int(door_open), now))
        update_alerts(db, c, temp, hum, door_open, now)
    return jsonify(ok=True), 201


@app.get("/api/containers")
def list_containers():
    now = time.time()
    result = []
    with closing(connect()) as db:
        for c in db.execute("SELECT * FROM containers ORDER BY name").fetchall():
            r = db.execute("SELECT * FROM readings WHERE tag=? ORDER BY id DESC LIMIT 1",
                           (c["tag"],)).fetchone()
            alerts = db.execute("SELECT message FROM alerts WHERE tag=? AND ended IS NULL",
                                (c["tag"],)).fetchall()
            result.append({
                "id": c["name"], "tag": c["tag"],
                "temp": r["temp"] if r else None,
                "hum": r["hum"] if r else None,
                "door_open": bool(r["door_open"]) if r else None,
                "online": bool(r) and now - r["ts"] <= OFFLINE_AFTER,
                "alerts": [a["message"] for a in alerts],
            })
    return jsonify(containers=result)


@app.get("/api/alerts")
def alert_history():
    with closing(connect()) as db:
        rows = db.execute(
            "SELECT c.name, a.message, a.started, a.ended FROM alerts a "
            "JOIN containers c USING (tag) ORDER BY a.id DESC LIMIT 20").fetchall()
    return jsonify(alerts=[dict(r) for r in rows])


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def check_csrf():
    # /api/readings dùng API key nên không cần mã CSRF
    if request.method == "POST" and request.path != "/api/readings":
        sent = request.form.get("csrf", "")
        if not hmac.compare_digest(sent.encode(), session.get("csrf", "").encode() or b"-"):
            abort(400)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if hmac.compare_digest(request.form.get("password", "").encode(), ADMIN_PASSWORD.encode()):
            session["admin"] = True
            target = request.args.get("next", "")
            # chỉ chuyển hướng tới trang nội bộ
            if not target.startswith("/") or target.startswith("//") or "\\" in target:
                target = url_for("tags")
            return redirect(target)
        time.sleep(1)  # làm chậm việc đoán mật khẩu
        flash("Sai mật khẩu")
    return render_template("login.html")


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


def get_container(db, tag):
    c = db.execute("SELECT * FROM containers WHERE tag=?", (tag,)).fetchone()
    if not c:
        abort(404)
    return c


@app.get("/tags")
@login_required
def tags():
    with closing(connect()) as db:
        rows = db.execute("SELECT * FROM containers ORDER BY name").fetchall()
    return render_template("tags.html", containers=rows)


@app.route("/tags/<tag>", methods=["GET", "POST"])
@login_required
def edit_tag(tag):
    with closing(connect()) as db:
        c = get_container(db, tag)
        if request.method == "POST":
            try:
                name = request.form["name"].strip()
                temp_min, temp_max, hum_max = (
                    float(request.form[k]) for k in ("temp_min", "temp_max", "hum_max"))
                if not (0 < len(name) <= 50
                        and all(map(math.isfinite, (temp_min, temp_max, hum_max)))
                        and temp_min < temp_max and 0 <= hum_max <= 100):
                    raise ValueError
            except (KeyError, ValueError):
                flash("Giá trị không hợp lệ (nhiệt độ min phải nhỏ hơn max, độ ẩm từ 0 đến 100).")
            else:
                with db:
                    db.execute("UPDATE containers SET name=?, temp_min=?, temp_max=?, hum_max=? "
                               "WHERE tag=?", (name, temp_min, temp_max, hum_max, tag))
                    # đóng cảnh báo cũ; lần đọc cảm biến sau sẽ xét theo ngưỡng mới
                    db.execute("UPDATE alerts SET ended=? WHERE tag=? AND ended IS NULL "
                               "AND kind != 'door'", (time.time(), tag))
                flash("Đã lưu")
                return redirect(url_for("edit_tag", tag=tag))
    return render_template("edit_tag.html", c=c)


@app.get("/tags/<tag>/qr.svg")
@login_required
def tag_qr(tag):
    with closing(connect()) as db:
        get_container(db, tag)
    base = PUBLIC_URL or request.host_url.rstrip("/")
    widget = QrCodeWidget(base + url_for("edit_tag", tag=tag), barLevel="M")
    x0, y0, x1, y1 = widget.getBounds()
    size = 240
    drawing = Drawing(size, size, transform=[size / (x1 - x0), 0, 0, size / (y1 - y0), 0, 0])
    drawing.add(widget)
    return Response(renderSVG.drawToString(drawing), mimetype="image/svg+xml")


@app.get("/")
def index():
    return render_template("index.html")


init_db()

if __name__ == "__main__":
    host = os.environ.get("HOST", "127.0.0.1")
    if host != "127.0.0.1" and ADMIN_PASSWORD == "admin123":
        raise SystemExit("Hãy đặt ADMIN_PASSWORD khác trước khi mở cho thiết bị khác.")
    app.run(host=host, debug=host == "127.0.0.1")
