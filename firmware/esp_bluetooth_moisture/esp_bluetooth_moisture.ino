#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>
#include <BLE2902.h>

// Define service and characteristic UUIDs (must match Python code)
#define SERVICE_UUID        "4fafc201-1fb5-459e-8fcc-c5c9c331914b"
#define CHARACTERISTIC_UUID "beb5483e-36e1-4688-b7f5-ea07361b26a8"
#define moisture 13

int value = 0;
int current = 0;
BLECharacteristic *pCharacteristic;
bool deviceConnected = false;

class MyServerCallbacks : public BLEServerCallbacks {
  void onConnect(BLEServer* pServer) {
    deviceConnected = true;
    Serial.println("✅ Device connected");
  }

  void onDisconnect(BLEServer* pServer) {
    deviceConnected = false;
    Serial.println("❌ Device disconnected");
    pServer->getAdvertising()->start();  // Let the backend find the sensor again
  }
};

void setup() {
  Serial.begin(115200);
  pinMode(moisture, INPUT);

  // Initialize BLE
  BLEDevice::init("ESP32_BLE_Server");
  BLEServer *pServer = BLEDevice::createServer();
  pServer->setCallbacks(new MyServerCallbacks());

  // Create BLE Service
  BLEService *pService = pServer->createService(SERVICE_UUID);

  // Create a BLE Characteristic
  pCharacteristic = pService->createCharacteristic(
                      CHARACTERISTIC_UUID,
                      BLECharacteristic::PROPERTY_READ   |
                      BLECharacteristic::PROPERTY_NOTIFY
                    );

  // Enable notifications
  pCharacteristic->addDescriptor(new BLE2902());

  // Start the service
  pService->start();

  // Start advertising
  pServer->getAdvertising()->start();
  Serial.println("🔄 Waiting for client to connect...");
}

void loop() {
  value = analogRead(moisture);
  Serial.println(value);
  if (deviceConnected) {
    String msg = String(value);
    pCharacteristic->setValue(msg.c_str());  // Send message
    pCharacteristic->notify();               // Notify client (Python)
    Serial.println("📤 Sent: " + msg);
  }
  delay(1000);  // One reading a second
}
