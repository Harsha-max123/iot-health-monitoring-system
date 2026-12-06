"""Flask REST API for the IoT Based Health Monitoring System."""
import os
from functools import wraps
from flask import Flask, request, jsonify, session, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
from db import query
import mqtt_subscriber

load_dotenv()
app = Flask(__name__, static_folder="../frontend", static_url_path="")
app.secret_key = os.getenv("SECRET_KEY", "dev-secret")

ROLES = {"patient": ("patient", "patient_id"), "doctor": ("doctor", "doctor_id"),
         "admin": ("administrator", "admin_id")}

# ---------- helpers ----------
def role_required(*roles):
    def deco(fn):
        @wraps(fn)
        def wrapper(*a, **kw):
            if session.get("role") not in roles:
                return jsonify(error="Access denied"), 403
            return fn(*a, **kw)
        return wrapper
    return deco

def can_view_patient(pid):
    role, uid = session.get("role"), session.get("user_id")
    if role == "admin": return True
    if role == "patient": return uid == pid
    if role == "doctor":
        return query("SELECT 1 x FROM patient WHERE patient_id=%s AND doctor_id=%s", (pid, uid), one=True) is not None
    return False

def target_patient():
    pid = session["user_id"] if session.get("role") == "patient" else request.args.get("patient_id", type=int)
    return pid if pid and can_view_patient(pid) else None

@app.route("/")
def home():
    return send_from_directory(app.static_folder, "index.html")

# ---------- auth ----------
@app.post("/api/register")
def register():
    d = request.json or {}
    if not all(d.get(k) for k in ("name", "email", "password")):
        return jsonify(error="name, email and password are required"), 400
    if query("SELECT 1 x FROM patient WHERE email=%s", (d["email"],), one=True):
        return jsonify(error="Email already registered"), 409
    pid = query("""INSERT INTO patient (name, age, gender, email, password, phone, emergency_contact)
                   VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                (d["name"], d.get("age"), d.get("gender"), d["email"],
                 generate_password_hash(d["password"]), d.get("phone"), d.get("emergency_contact")), commit=True)
    return jsonify(message="Registered", patient_id=pid), 201

@app.post("/api/login")
def login():
    d = request.json or {}
    role = d.get("role", "patient")
    if role not in ROLES: return jsonify(error="Invalid role"), 400
    table, idcol = ROLES[role]
    user = query(f"SELECT * FROM {table} WHERE email=%s", (d.get("email"),), one=True)
    if not user or not check_password_hash(user["password"], d.get("password", "")):
        return jsonify(error="Invalid credentials"), 401
    session.update(role=role, user_id=user[idcol], name=user["name"])
    return jsonify(message="Logged in", role=role, name=user["name"], user_id=user[idcol])

@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify(message="Logged out")

# ---------- patient / shared ----------
@app.post("/api/devices/link")
@role_required("patient")
def link_device():
    code = (request.json or {}).get("device_code")
    dev = query("SELECT * FROM device WHERE device_code=%s", (code,), one=True)
    if not dev: return jsonify(error="Device not found"), 404
    if dev["patient_id"] and dev["patient_id"] != session["user_id"]:
        return jsonify(error="Device already linked"), 409
    query("UPDATE device SET patient_id=%s WHERE device_id=%s", (session["user_id"], dev["device_id"]), commit=True)
    return jsonify(message="Device linked")

@app.get("/api/latest")
@role_required("patient", "doctor", "admin")
def latest():
    pid = target_patient()
    if not pid: return jsonify(error="Access denied or patient_id missing"), 403
    row = query("""SELECT r.heart_rate, r.spo2, r.temperature, r.reading_time, d.status, d.last_sync
                   FROM health_reading r JOIN device d ON r.device_id=d.device_id
                   WHERE d.patient_id=%s ORDER BY r.reading_time DESC LIMIT 1""", (pid,), one=True)
    return jsonify(row or {})

@app.get("/api/history")
@role_required("patient", "doctor", "admin")
def history():
    pid = target_patient()
    if not pid: return jsonify(error="Access denied or patient_id missing"), 403
    start, end = request.args.get("from", "1970-01-01"), request.args.get("to", "2999-12-31")
    limit = min(request.args.get("limit", 100, type=int), 1000)
    rows = query("""SELECT r.reading_id, r.heart_rate, r.spo2, r.temperature, r.reading_time
                    FROM health_reading r JOIN device d ON r.device_id=d.device_id
                    WHERE d.patient_id=%s AND r.reading_time BETWEEN %s AND %s
                    ORDER BY r.reading_time DESC LIMIT %s""", (pid, start, end, limit))
    return jsonify(rows)

@app.get("/api/alerts")
@role_required("patient", "doctor", "admin")
def alerts():
    pid = target_patient()
    if not pid: return jsonify(error="Access denied or patient_id missing"), 403
    return jsonify(query("""SELECT a.* FROM alert a JOIN health_reading r ON a.reading_id=r.reading_id
                            JOIN device d ON r.device_id=d.device_id
                            WHERE d.patient_id=%s ORDER BY a.alert_time DESC LIMIT 50""", (pid,)))

@app.post("/api/alerts/<int:alert_id>/ack")
@role_required("patient", "doctor")
def ack_alert(alert_id):
    query("UPDATE alert SET status='Acknowledged' WHERE alert_id=%s", (alert_id,), commit=True)
    return jsonify(message="Acknowledged")

@app.get("/api/device-status")
@role_required("patient", "doctor", "admin")
def device_status():
    mqtt_subscriber.mark_stale_devices_offline()
    pid = target_patient()
    if not pid: return jsonify(error="Access denied"), 403
    return jsonify(query("SELECT device_code, status, last_sync FROM device WHERE patient_id=%s", (pid,)))

@app.get("/api/report/<int:pid>")
@role_required("doctor", "admin", "patient")
def report(pid):
    if not can_view_patient(pid): return jsonify(error="Access denied"), 403
    stats = query("""SELECT COUNT(*) readings, ROUND(AVG(r.heart_rate),1) avg_hr, ROUND(AVG(r.spo2),1) avg_spo2,
                     ROUND(AVG(r.temperature),1) avg_temp, MIN(r.spo2) min_spo2, MAX(r.heart_rate) max_hr
                     FROM health_reading r JOIN device d ON r.device_id=d.device_id WHERE d.patient_id=%s""", (pid,), one=True)
    n = query("""SELECT COUNT(*) n FROM alert a JOIN health_reading r ON a.reading_id=r.reading_id
                 JOIN device d ON r.device_id=d.device_id WHERE d.patient_id=%s""", (pid,), one=True)["n"]
    return jsonify(patient_id=pid, summary=stats, total_alerts=n)

# ---------- doctor ----------
@app.get("/api/doctor/patients")
@role_required("doctor")
def doctor_patients():
    return jsonify(query("SELECT patient_id, name, age, gender FROM patient WHERE doctor_id=%s", (session["user_id"],)))

@app.route("/api/doctor/remarks", methods=["GET", "POST"])
@role_required("doctor")
def remarks():
    if request.method == "POST":
        d = request.json or {}
        if not can_view_patient(d.get("patient_id")): return jsonify(error="Access denied"), 403
        query("INSERT INTO remark (patient_id, doctor_id, text) VALUES (%s,%s,%s)",
              (d["patient_id"], session["user_id"], d["text"]), commit=True)
        return jsonify(message="Remark added"), 201
    pid = request.args.get("patient_id", type=int)
    if not can_view_patient(pid): return jsonify(error="Access denied"), 403
    return jsonify(query("SELECT * FROM remark WHERE patient_id=%s ORDER BY created_at DESC", (pid,)))

# ---------- admin ----------
@app.route("/api/admin/thresholds", methods=["GET", "PUT"])
@role_required("admin")
def thresholds():
    if request.method == "PUT":
        d = request.json or {}
        query("UPDATE alert_threshold SET min_value=%s, max_value=%s, set_by=%s WHERE parameter=%s",
              (d["min_value"], d["max_value"], session["user_id"], d["parameter"]), commit=True)
        return jsonify(message="Threshold updated")
    return jsonify(query("SELECT * FROM alert_threshold"))

@app.post("/api/admin/doctors")
@role_required("admin")
def add_doctor():
    d = request.json or {}
    did = query("INSERT INTO doctor (name,email,password,specialization,phone) VALUES (%s,%s,%s,%s,%s)",
                (d["name"], d["email"], generate_password_hash(d["password"]),
                 d.get("specialization"), d.get("phone")), commit=True)
    return jsonify(message="Doctor added", doctor_id=did), 201

@app.post("/api/admin/devices")
@role_required("admin")
def add_device():
    d = request.json or {}
    did = query("INSERT INTO device (device_code, device_type) VALUES (%s,%s)",
                (d["device_code"], d.get("device_type", "ESP32-HealthNode")), commit=True)
    return jsonify(message="Device added", device_id=did), 201

@app.post("/api/admin/assign")
@role_required("admin")
def assign():
    d = request.json or {}
    query("UPDATE patient SET doctor_id=%s WHERE patient_id=%s", (d["doctor_id"], d["patient_id"]), commit=True)
    return jsonify(message="Patient assigned to doctor")

if __name__ == "__main__":
    mqtt_subscriber.start()
    app.run(host="0.0.0.0", port=5000, debug=False)
