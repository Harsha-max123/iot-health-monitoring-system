/*
 * IoT Based Health Monitoring System - ESP32 firmware
 * Sensors: MAX30102 (HR + SpO2, I2C), DS18B20 (temp, 1-Wire), SSD1306 OLED, buzzer
 * Libraries: PubSubClient, SparkFun MAX3010x, OneWire, DallasTemperature, Adafruit SSD1306
 * Pins: I2C SDA=21 SCL=22 | DS18B20=GPIO4 | Buzzer=GPIO25
 * NOTE: prototype only - not a certified medical device.
 */
#include <WiFi.h>
#include <PubSubClient.h>
#include <Wire.h>
#include <MAX30105.h>
#include <spo2_algorithm.h>
#include <OneWire.h>
#include <DallasTemperature.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

const char* WIFI_SSID   = "YOUR_WIFI";
const char* WIFI_PASS   = "YOUR_PASSWORD";
const char* MQTT_HOST   = "192.168.1.10";   // PC running Mosquitto + Flask
const int   MQTT_PORT   = 1883;
const char* DEVICE_CODE = "ESP32-001";

#define ONE_WIRE_PIN 4
#define BUZZER_PIN   25
#define SAMPLE_INTERVAL_MS 10000

WiFiClient wifi;
PubSubClient mqtt(wifi);
MAX30105 particle;
OneWire oneWire(ONE_WIRE_PIN);
DallasTemperature tempSensor(&oneWire);
Adafruit_SSD1306 oled(128, 64, &Wire, -1);

uint32_t irBuf[100], redBuf[100];
String vitalsTopic, alertTopic;
unsigned long lastSample = 0;

void oledMsg(const String& l1, const String& l2 = "", const String& l3 = "", const String& l4 = "") {
  oled.clearDisplay(); oled.setTextSize(1); oled.setTextColor(WHITE);
  oled.setCursor(0, 0);  oled.println(l1);
  oled.setCursor(0, 16); oled.println(l2);
  oled.setCursor(0, 32); oled.println(l3);
  oled.setCursor(0, 48); oled.println(l4);
  oled.display();
}

void beep(int ms) { digitalWrite(BUZZER_PIN, HIGH); delay(ms); digitalWrite(BUZZER_PIN, LOW); }

// Alert command from the server -> sound the buzzer
void onMessage(char* topic, byte* payload, unsigned int len) {
  String msg;
  for (unsigned int i = 0; i < len; i++) msg += (char)payload[i];
  if (String(topic) == alertTopic && msg == "BUZZER_ON") {
    for (int i = 0; i < 5; i++) { beep(300); delay(200); }
  }
}

void connectWiFi() {
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED) { oledMsg("Connecting Wi-Fi..."); delay(500); }
}

void connectMqtt() {                       // automatic reconnection
  while (!mqtt.connected()) {
    if (WiFi.status() != WL_CONNECTED) connectWiFi();
    if (mqtt.connect(DEVICE_CODE)) mqtt.subscribe(alertTopic.c_str());
    else { oledMsg("MQTT retry..."); delay(2000); }
  }
}

// Collect 100 samples from the MAX30102 and compute HR + SpO2
bool readHeartAndSpo2(int32_t& hr, int32_t& spo2) {
  int8_t hrValid, spo2Valid;
  for (int i = 0; i < 100; i++) {
    while (!particle.available()) particle.check();
    redBuf[i] = particle.getRed();
    irBuf[i]  = particle.getIR();
    particle.nextSample();
  }
  if (irBuf[99] < 50000) return false;     // no finger on the sensor
  maxim_heart_rate_and_oxygen_saturation(irBuf, 100, redBuf, &spo2, &spo2Valid, &hr, &hrValid);
  return hrValid && spo2Valid && hr > 30 && hr < 220 && spo2 >= 50 && spo2 <= 100;
}

void setup() {
  Serial.begin(115200);
  pinMode(BUZZER_PIN, OUTPUT);
  Wire.begin(21, 22);
  oled.begin(SSD1306_SWITCHCAPVCC, 0x3C);
  tempSensor.begin();
  if (!particle.begin(Wire, I2C_SPEED_FAST)) oledMsg("MAX30102 not found");
  particle.setup(60, 4, 2, 100, 411, 4096);
  vitalsTopic = String("health/") + DEVICE_CODE + "/vitals";
  alertTopic  = String("health/") + DEVICE_CODE + "/alert";
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setCallback(onMessage);
  connectWiFi();
  connectMqtt();
}

void loop() {
  if (!mqtt.connected()) connectMqtt();
  mqtt.loop();
  if (millis() - lastSample < SAMPLE_INTERVAL_MS) return;
  lastSample = millis();

  int32_t hr, spo2;
  tempSensor.requestTemperatures();
  float temp = tempSensor.getTempCByIndex(0);

  if (!readHeartAndSpo2(hr, spo2) || temp < 30 || temp > 45) {
    oledMsg("Check sensor", "placement");   // invalid reading is discarded
    return;
  }
  char payload[128];
  snprintf(payload, sizeof(payload),
           "{\"device_code\":\"%s\",\"heart_rate\":%d,\"spo2\":%d,\"temperature\":%.1f}",
           DEVICE_CODE, (int)hr, (int)spo2, temp);
  mqtt.publish(vitalsTopic.c_str(), payload);
  oledMsg("HR: " + String(hr) + " bpm", "SpO2: " + String(spo2) + " %",
          "Temp: " + String(temp, 1) + " C", "Wi-Fi OK | MQTT OK");
  Serial.println(payload);
}
