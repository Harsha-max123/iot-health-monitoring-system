"""Simulates the ESP32 by publishing test vitals to MQTT.
Usage: python simulate_device.py ESP32-001 [normal|abnormal]"""
import sys, json, time, random
import paho.mqtt.client as mqtt

code = sys.argv[1] if len(sys.argv) > 1 else "ESP32-001"
mode = sys.argv[2] if len(sys.argv) > 2 else "normal"
c = mqtt.Client(); c.connect("localhost", 1883); c.loop_start()
for _ in range(10):
    p = {"device_code": code,
         "heart_rate": random.randint(65, 90) if mode == "normal" else random.randint(130, 150),
         "spo2": random.randint(96, 99) if mode == "normal" else random.randint(85, 90),
         "temperature": round(random.uniform(36.4, 37.0), 1) if mode == "normal" else 38.6}
    c.publish(f"health/{code}/vitals", json.dumps(p)); print("sent", p); time.sleep(2)
