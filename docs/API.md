# REST API Reference

Base URL: `http://localhost:5000`. Session-cookie authentication; role-based access
(`patient`, `doctor`, `admin`). All bodies are JSON.

| Method | Endpoint | Role | Description |
|---|---|---|---|
| POST | `/api/register` | public | Register a patient (`name, email, password, age, gender, phone, emergency_contact`) |
| POST | `/api/login` | public | Login (`email, password, role`) |
| POST | `/api/logout` | any | Logout |
| POST | `/api/devices/link` | patient | Link a device (`device_code`) |
| GET | `/api/latest` | patient/doctor/admin | Latest vitals (`?patient_id=` for doctor/admin) |
| GET | `/api/history` | patient/doctor/admin | History (`from`, `to`, `limit`, `patient_id`) |
| GET | `/api/alerts` | patient/doctor/admin | Recent alerts |
| POST | `/api/alerts/<id>/ack` | patient/doctor | Acknowledge an alert |
| GET | `/api/device-status` | patient/doctor/admin | Device online/offline and last sync |
| GET | `/api/report/<patient_id>` | patient/doctor/admin | Health summary report |
| GET | `/api/doctor/patients` | doctor | Assigned patients |
| GET/POST | `/api/doctor/remarks` | doctor | List / add medical remarks |
| GET/PUT | `/api/admin/thresholds` | admin | View / update alert thresholds |
| POST | `/api/admin/doctors` | admin | Add a doctor |
| POST | `/api/admin/devices` | admin | Register a device |
| POST | `/api/admin/assign` | admin | Assign patient to doctor (`patient_id, doctor_id`) |

## MQTT API

| Topic | Direction | Payload |
|---|---|---|
| `health/<device_code>/vitals` | Device -> Server | `{"device_code":"ESP32-001","heart_rate":78,"spo2":97,"temperature":36.8}` |
| `health/<device_code>/alert` | Server -> Device | `BUZZER_ON` |

## Example
```bash
curl -c c.txt -X POST localhost:5000/api/login -H "Content-Type: application/json" \
  -d '{"email":"p@mail.com","password":"1234","role":"patient"}'
curl -b c.txt localhost:5000/api/latest
```
