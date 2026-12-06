CREATE DATABASE IF NOT EXISTS health_monitor;
USE health_monitor;

CREATE TABLE administrator (
  admin_id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(100) NOT NULL,
  email VARCHAR(100) NOT NULL UNIQUE,
  password VARCHAR(255) NOT NULL
);
CREATE TABLE doctor (
  doctor_id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(100) NOT NULL,
  email VARCHAR(100) NOT NULL UNIQUE,
  password VARCHAR(255) NOT NULL,
  specialization VARCHAR(100),
  phone VARCHAR(15)
);
CREATE TABLE patient (
  patient_id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(100) NOT NULL,
  age INT, gender VARCHAR(10),
  email VARCHAR(100) NOT NULL UNIQUE,
  password VARCHAR(255) NOT NULL,
  phone VARCHAR(15), emergency_contact VARCHAR(15),
  doctor_id INT NULL,
  registration_date DATE DEFAULT (CURRENT_DATE),
  FOREIGN KEY (doctor_id) REFERENCES doctor(doctor_id)
);
CREATE TABLE device (
  device_id INT AUTO_INCREMENT PRIMARY KEY,
  device_code VARCHAR(50) NOT NULL UNIQUE,
  patient_id INT NULL,
  device_type VARCHAR(50) DEFAULT 'ESP32-HealthNode',
  status VARCHAR(20) DEFAULT 'Offline',
  last_sync DATETIME NULL,
  FOREIGN KEY (patient_id) REFERENCES patient(patient_id)
);
CREATE TABLE health_reading (
  reading_id INT AUTO_INCREMENT PRIMARY KEY,
  device_id INT NOT NULL,
  heart_rate INT, spo2 INT, temperature DECIMAL(4,1),
  reading_time DATETIME DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (device_id) REFERENCES device(device_id)
);
CREATE TABLE alert (
  alert_id INT AUTO_INCREMENT PRIMARY KEY,
  reading_id INT NOT NULL,
  alert_type VARCHAR(50), severity VARCHAR(20),
  message VARCHAR(255),
  alert_time DATETIME DEFAULT CURRENT_TIMESTAMP,
  status VARCHAR(20) DEFAULT 'New',
  FOREIGN KEY (reading_id) REFERENCES health_reading(reading_id)
);
CREATE TABLE alert_threshold (
  threshold_id INT AUTO_INCREMENT PRIMARY KEY,
  parameter VARCHAR(30) NOT NULL UNIQUE,
  min_value DECIMAL(5,1), max_value DECIMAL(5,1),
  set_by INT NULL,
  FOREIGN KEY (set_by) REFERENCES administrator(admin_id)
);
-- extra table for the "Add Medical Remarks" use case
CREATE TABLE remark (
  remark_id INT AUTO_INCREMENT PRIMARY KEY,
  patient_id INT NOT NULL, doctor_id INT NOT NULL,
  text VARCHAR(500) NOT NULL,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (patient_id) REFERENCES patient(patient_id),
  FOREIGN KEY (doctor_id) REFERENCES doctor(doctor_id)
);

-- default thresholds (from the report)
INSERT INTO alert_threshold (parameter, min_value, max_value) VALUES
 ('Heart Rate', 50, 120), ('SpO2', 92, 100), ('Temperature', 35.0, 38.0);

-- sample data: create a device (patients register via the app)
INSERT INTO device (device_code) VALUES ('ESP32-001');
