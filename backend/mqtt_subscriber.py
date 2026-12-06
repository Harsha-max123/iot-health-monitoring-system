"""Server Subscriber Module: receives vitals from the ESP32 over MQTT,
validates them, stores them and triggers the alert engine."""
import os, json
import paho.mqtt.client as mqtt
from db import query
from alert_engine import check_reading

VITALS_TOPIC = "health/+/vitals"
client = mqtt.Client()

def valid(p):
    try:
        return (30 <= p["heart_rate"] <= 220 and 50 <= p["spo2"] <= 100
                and 30.0 <= p["temperature"] <= 45.0)
    except (KeyError, TypeError):
        return False

def publish_alert(device_code):
    client.publish(f"health/{device_code}/alert", "BUZZER_ON")

def on_connect(c, userdata, flags, rc):
    print("MQTT connected, rc =", rc)
    c.subscribe(VITALS_TOPIC)

def on_message(c, userdata, msg):
    try:
        p = json.loads(msg.payload.decode())
    except ValueError:
        return print("Invalid JSON discarded")
    if not valid(p):
        return print("Invalid reading discarded:", p)
    device = query("SELECT * FROM device WHERE device_code=%s", (p.get("device_code"),), one=True)
    if not device or not device["patient_id"]:
        return print("Unknown or unlinked device:", p.get("device_code"))
    rid = query("INSERT INTO health_reading (device_id, heart_rate, spo2, temperature) VALUES (%s,%s,%s,%s)",
                (device["device_id"], p["heart_rate"], p["spo2"], p["temperature"]), commit=True)
    query("UPDATE device SET status='Online', last_sync=NOW() WHERE device_id=%s", (device["device_id"],), commit=True)
    check_reading(device, rid, p, publish_alert)

def start():
    if os.getenv("MQTT_USER"):
        client.username_pw_set(os.getenv("MQTT_USER"), os.getenv("MQTT_PASSWORD"))
    client.on_connect, client.on_message = on_connect, on_message
    client.connect(os.getenv("MQTT_HOST", "localhost"), int(os.getenv("MQTT_PORT", 1883)))
    client.loop_start()

def mark_stale_devices_offline():
    query("UPDATE device SET status='Offline' WHERE last_sync < NOW() - INTERVAL 60 SECOND", commit=True)
