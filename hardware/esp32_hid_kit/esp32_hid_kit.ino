/*
  FSAE EV lift-and-coast HID – firmware for the hackathon kit
  (ESP32-S3 DevKitC-style board, 1 blue LED, 1 clear/white LED, piezo buzzer, onboard RGB LED)

  Same serial protocol as the race page and hid_bridge.py (115200 baud, 10 Hz):
      S<cue>,<warn>,<budget_x10>\n
      cue  0/1        warn 0 ok / 1 caution / 2 critical        budget = projected - required SoC (x10)

  What the driver sees / hears
    BLUE LED      solid = LIFT & COAST. Off = push. Nothing else ever uses this LED.
    WHITE LED     battery warning lamp: off = fine, steady = caution, slow breathing = critical.
    ONBOARD RGB   status colour for the judges: green ok / amber caution / red critical / dim white = no data.
    BUZZER        one short chirp when a lift starts; one double-beep the first time it goes critical.
  Fail-safe: no valid line for 500 ms -> blue off (never shows a stale cue).
  BOOT button (no laptop connected): plays a demo sequence.
  On power-up: blue, then white, then RGB flash + beep = wiring self-test.

  Wiring (all on the LEFT header of an ESP32-S3 DevKitC):
    GPIO4 -> resistor -> BLUE LED long leg ; BLUE short leg  -> GND
    GPIO5 -> resistor -> WHITE LED long leg; WHITE short leg -> GND
    GPIO6 -> buzzer +  (red wire)          ; buzzer - (black) -> GND
*/
#include <Arduino.h>

#define PIN_LIFT    4
#define PIN_WARN    5
#define PIN_BUZZ    6
#define PIN_BOOT    0
#define BUZZER_IS_ACTIVE 0   // 1 if your buzzer beeps by itself when given 3.3 V (see setup notes)

#ifdef RGB_BUILTIN
  #define PIN_RGB RGB_BUILTIN
#else
  #define PIN_RGB 48         // most S3 DevKitC clones; some use 38
#endif

static void rgb(uint8_t r, uint8_t g, uint8_t b) {
#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
  rgbLedWrite(PIN_RGB, r, g, b);
#else
  neopixelWrite(PIN_RGB, r, g, b);
#endif
}

static void beep(int freq, int ms) {
#if BUZZER_IS_ACTIVE
  digitalWrite(PIN_BUZZ, HIGH); delay(ms); digitalWrite(PIN_BUZZ, LOW);
#else
  tone(PIN_BUZZ, freq, ms);
#endif
}

int cue = 0, warnIn = 0, budget = 0, warnShown = 0, prevCue = 0;
unsigned long lastMsg = 0, warnChangedAt = 0, lastChirp = 0;
bool criticalAnnounced = false;
char buf[32]; uint8_t len = 0;

void parseLine(const char* s) {
  if (s[0] != 'S') return;
  int c, w, b;
  if (sscanf(s + 1, "%d,%d,%d", &c, &w, &b) == 3) {
    cue = c ? 1 : 0; warnIn = constrain(w, 0, 2); budget = b; lastMsg = millis();
  }
}

void readSerial() {
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n' || ch == '\r') { buf[len] = 0; if (len) parseLine(buf); len = 0; }
    else if (len < sizeof(buf) - 1) buf[len++] = ch;
  }
}

void render() {
  unsigned long now = millis();
  bool live = lastMsg && now - lastMsg < 500;
  if (!live) {
    digitalWrite(PIN_LIFT, LOW); analogWrite(PIN_WARN, 0); rgb(6, 6, 6);
    prevCue = 0; return;
  }
  // warning: escalate immediately, de-escalate only after 2 s (noise can't make it flicker)
  if (warnIn > warnShown) { warnShown = warnIn; warnChangedAt = now; }
  else if (warnIn < warnShown && now - warnChangedAt > 2000) { warnShown = warnIn; warnChangedAt = now; }
  else if (warnIn == warnShown) warnChangedAt = now;

  digitalWrite(PIN_LIFT, cue ? HIGH : LOW);

  if (warnShown == 2) {
    float k = 0.5 + 0.5 * sin(now / 1000.0 * 2 * PI * 0.8);          // 0.8 Hz breathing
    analogWrite(PIN_WARN, (int)(20 + 235 * k));
    rgb((uint8_t)(10 + 60 * k), 0, 0);
  } else if (warnShown == 1) {
    analogWrite(PIN_WARN, 255); rgb(40, 18, 0);
  } else {
    analogWrite(PIN_WARN, 0);
    if (budget >= 0) rgb(0, 30, 6); else rgb(40, 18, 0);
  }

  if (cue && !prevCue && now - lastChirp > 1200) { beep(1800, 120); lastChirp = now; }
  if (warnShown == 2 && !criticalAnnounced) { beep(600, 150); delay(200); beep(600, 150); criticalAnnounced = true; }
  prevCue = cue;
}

void demo() {
  const int seq[][3] = {{0,0,20},{1,0,20},{0,0,20},{1,1,-5},{0,1,-5},{1,2,-20},{0,2,-20},{0,0,0}};
  for (auto& s : seq) {
    unsigned long t0 = millis();
    while (millis() - t0 < 1500) { cue = s[0]; warnIn = s[1]; budget = s[2]; lastMsg = millis(); render(); delay(20); }
  }
  lastMsg = 0; criticalAnnounced = false; warnShown = 0;
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_LIFT, OUTPUT); pinMode(PIN_WARN, OUTPUT); pinMode(PIN_BUZZ, OUTPUT);
  pinMode(PIN_BOOT, INPUT_PULLUP);
  // wiring self-test
  digitalWrite(PIN_LIFT, HIGH); delay(400); digitalWrite(PIN_LIFT, LOW);
  analogWrite(PIN_WARN, 255);   delay(400); analogWrite(PIN_WARN, 0);
  rgb(0, 40, 0); beep(1500, 100); delay(300); rgb(0, 0, 0);
  Serial.println("HID ready. Send S1,0,0 to light LIFT (clears after 0.5 s without data).");
}

void loop() {
  readSerial();
  if (digitalRead(PIN_BOOT) == LOW && millis() - lastMsg > 1000) demo();
  render();
  delay(10);
}
