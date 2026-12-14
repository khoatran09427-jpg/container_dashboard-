#include <ELECHOUSE_CC1101_SRC_DRV.h>

const unsigned long SAMPLE_US = 5250; // Khớp 21 ms/bit của STM32
const int BIT_SAMPLES = 4;
const int TOTAL_SAMPLES = 48 * BIT_SAMPLES; // 192 mẫu = 6 byte

int8_t ringBuf[TOTAL_SAMPLES];
int writeIdx = 0;

int tryDecode(bool isUp, uint8_t pkt[6]) {
  int minV = 0, maxV = -120;
  for (int i = 0; i < 32; i++) {
    int8_t v = ringBuf[(writeIdx + i) % TOTAL_SAMPLES];
    if (v < minV) minV = v;
    if (v > maxV) maxV = v;
  }

  int span = maxV - minV;
  if (span < 1) return 0;

  // Biên độ nhỏ (1 dBm) thì bám sát nền; biên độ lớn (>=2 dBm) thì lấy ngưỡng giữa
  float thresh;
  if (span == 1) {
    thresh = isUp ? (minV + 0.5f) : (maxV - 0.5f);
  } else {
    thresh = (minV + maxV) / 2.0f;
  }

  for (int b = 0; b < 6; b++) pkt[b] = 0;
  for (int bitIdx = 0; bitIdx < 48; bitIdx++) {
    int base = bitIdx * BIT_SAMPLES;
    int8_t s1 = ringBuf[(writeIdx + base + 1) % TOTAL_SAMPLES];
    int8_t s2 = ringBuf[(writeIdx + base + 2) % TOTAL_SAMPLES];
    float avg = (s1 + s2) / 2.0f;

    bool bit1 = isUp ? (avg > thresh) : (avg < thresh);
    if (bit1) {
      pkt[bitIdx / 8] |= (1 << (7 - (bitIdx % 8)));
    }
  }

  if (pkt[0] != 0xAA) return 0;
  if (pkt[1] < 1 || pkt[1] > 10) return 0;

  uint8_t calcCrc = pkt[1] ^ pkt[2] ^ pkt[3] ^ pkt[4];
  return (pkt[5] == calcCrc) ? 2 : 0;
}

void setup() {
  Serial.begin(115200);
  ELECHOUSE_cc1101.Init();
  ELECHOUSE_cc1101.setMHZ(433.92);
  ELECHOUSE_cc1101.SetRx();
  delay(200);

  memset(ringBuf, -100, sizeof(ringBuf));
  Serial.println("San sang gui DATA cho MATLAB...");
}

void loop() {
  static unsigned long nextSample = micros();
  static unsigned long lastPrint = 0;
  static unsigned long lastStatus = 0;

  if ((long)(micros() - nextSample) < 0) return;
  nextSample += SAMPLE_US;

  int r = ELECHOUSE_cc1101.getRssi();
  if (r <= -120 || r >= 0) return;

  ringBuf[writeIdx] = (int8_t)r;
  writeIdx = (writeIdx + 1) % TOTAL_SAMPLES;

  if (millis() - lastPrint > 500) {
    uint8_t pkt[6];
    int resUp = tryDecode(true, pkt);
    int resDown = (resUp == 0) ? tryDecode(false, pkt) : 0;

    if (resUp == 2 || resDown == 2) {
      Serial.printf("DATA,%d,%d,%d,%d,%d\n",
                    pkt[1], (int8_t)pkt[2], pkt[3], pkt[4], r);
      lastPrint = millis();
      lastStatus = millis();
      memset(ringBuf, r, sizeof(ringBuf));
    }
  }

  if (millis() - lastStatus > 5000) {
    Serial.printf("Dang nghe song... RSSI hien tai: %d dBm\n", r);
    lastStatus = millis();
  }
}