"""Alert Engine: compares readings with thresholds and raises an alert only
after several consecutive abnormal readings (default 3) to avoid false alarms."""
import os, smtplib
from email.message import EmailMessage
from collections import defaultdict
from db import query

LIMIT = int(os.getenv("CONSECUTIVE_LIMIT", 3))
_counters = defaultdict(int)  # (device_id, parameter) -> consecutive abnormal count
PARAMS = {"Heart Rate": "heart_rate", "SpO2": "spo2", "Temperature": "temperature"}

def get_thresholds():
    return {r["parameter"]: r for r in query("SELECT * FROM alert_threshold")}

def is_out_of_range(value, th):
    return value < float(th["min_value"]) or value > float(th["max_value"])

def severity_for(param, value):
    if param == "SpO2" and value < 90: return "Critical"
    if param == "Heart Rate" and (value < 40 or value > 140): return "Critical"
    if param == "Temperature" and (value > 39.5 or value < 34): return "Critical"
    return "Warning"

def check_reading(device, reading_id, reading, publish_alert):
    """Create alerts for abnormal readings; publish_alert(device_code) sounds the buzzer."""
    created = []
    thresholds = get_thresholds()
    for param, key in PARAMS.items():
        th, value = thresholds.get(param), reading.get(key)
        if th is None or value is None:
            continue
        k = (device["device_id"], param)
        _counters[k] = _counters[k] + 1 if is_out_of_range(value, th) else 0
        if _counters[k] == LIMIT:  # fire once when the limit is reached
            sev = severity_for(param, value)
            msg = f"{param} out of range: {value} (limit {th['min_value']}-{th['max_value']})"
            alert_id = query(
                "INSERT INTO alert (reading_id, alert_type, severity, message) VALUES (%s,%s,%s,%s)",
                (reading_id, f"Abnormal {param}", sev, msg), commit=True)
            created.append({"alert_id": alert_id, "severity": sev, "message": msg})
            notify_users(device, msg)
            publish_alert(device["device_code"])
    return created

def notify_users(device, message):
    """Email the patient and doctor (the dashboard reads alerts from the DB)."""
    row = query("""SELECT p.name pname, p.email pemail, d.email demail
                   FROM patient p LEFT JOIN doctor d ON p.doctor_id=d.doctor_id
                   WHERE p.patient_id=%s""", (device["patient_id"],), one=True)
    host = os.getenv("SMTP_HOST")
    if not row or not host:
        print("[ALERT]", message)
        return
    msg = EmailMessage()
    msg["Subject"] = f"Health Alert: {row['pname']}"
    msg["From"] = os.getenv("SMTP_USER")
    msg["To"] = ", ".join(e for e in (row["pemail"], row["demail"]) if e)
    msg.set_content(message)
    try:
        with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", 587))) as s:
            s.starttls()
            s.login(os.getenv("SMTP_USER"), os.getenv("SMTP_PASSWORD"))
            s.send_message(msg)
    except Exception as e:
        print("Email failed:", e)
