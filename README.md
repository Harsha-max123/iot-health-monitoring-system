# IoT Based Health Monitoring System

Software Engineering PBL project - II Year B.Tech, CSE & CSE(AI), VVIT University (2026-27).
Supervisor: Dr. Mahammad Firose Shaik.

**Team:** Motati Harsha Vardhan Reddy (2025DAMBT11145)(Team Leader), Mudavath Lavanya Bai (2025DAMBT11146),
Mude Sathya Naik (2025DAMBT11147), Mudraboyina Raga Ranjitha (2025DAMBT11148), Mula Praveen Kumar (2025DAMBT11149)

An ESP32 reads heart rate, SpO2 (MAX30102) and body temperature (DS18B20), shows them on an OLED, and
publishes them over MQTT. A Flask server stores them in MySQL, raises alerts after 3 consecutive abnormal
readings, sounds the device buzzer, emails the patient/doctor and serves a web dashboard.

> Academic prototype - not a certified medical device.

## Repository structure
```
docs/        Project report (PDF), presentation (PPT), API reference
firmware/    ESP32 Arduino code
backend/     Flask REST API, MQTT subscriber, alert engine
database/    MySQL schema
frontend/    HTML/CSS/JS dashboard (Chart.js)
tests/       MQTT device simulator
```

## Run it
1. Install MySQL and Mosquitto. `mysql -u root -p < database/schema.sql`
2. `cd backend && pip install -r requirements.txt && cp .env.example .env` (edit values)
3. `python create_admin.py "Admin" admin@mail.com admin123`
4. `python app.py`  -> open http://localhost:5000
5. Register a patient, log in, link device `ESP32-001`.
6. No hardware? `python tests/simulate_device.py ESP32-001 abnormal` to trigger alerts.
7. Hardware: edit Wi-Fi/MQTT settings in `firmware/health_monitor/health_monitor.ino`, upload with Arduino IDE.

## Docs
- [REST + MQTT API](docs/API.md)
- [Project report](docs/IoT_Health_Monitoring_System_PBL_Report.pdf)
- [Presentation](docs/IoT_Health_Monitoring_System_PPT.pptx)
