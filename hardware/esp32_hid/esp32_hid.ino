/*
  BC Hacks FSAE EV – Steering-wheel HID (ESP32, Arduino core 2.x or 3.x)
  Driven by hid_bridge.py, which runs team_submission.step() at 10 Hz.

  Serial (115200 baud), one line per 100 ms:   S<cue>,<warn>,<budget_x10>\n
     cue     0 = PUSH, 1 = LIFT & COAST
     warn    0 = normal, 1 = caution (low SoC / voltage near floor / over budget), 2 = critical
     budget  projected minus required finishing SoC, tenths of a percent

  Display (10 x WS2812 in a row across the wheel):
     LEDs 1-8  solid BLUE bar = LIFT. Instantly on, instantly off (the bridge already clears it on
               any brake pressure or a corner tighter than 40 m). Nothing else ever uses these LEDs,
               so the driver only has to answer one question at a glance: "is the bar blue?"
     LEDs 0,9  status corners: GREEN = on budget, AMBER = caution, RED slow breathing = critical.
               Status changes are rate-limited (hold >= 2 s) so voltage noise can't strobe them.
  Audio (piezo or into the driver's radio):
     one short high chirp when LIFT starts (max one per 1.2 s), and one low double-beep the first
     time warn reaches critical. No repeating alarms.
  Fail-safe: no valid line for 500 ms -> bar off, corners dim white ("no data").
  BOOT button (GPIO0) with no laptop: plays a demo sequence for the pre-flight check.

  Library: Adafruit NeoPixel. Change the pins to match the provided peripherals.
*/
#include <Adafruit_NeoPixel.h>

#define LED_PIN     5
#define NUM_LEDS    10
#define BUZZER_PIN  18
#define DEMO_BTN    0
#define BRIGHTNESS  90

Adafruit_NeoPixel strip(NUM_LEDS, LED_PIN, NEO_GRB + NEO_KHZ800);
const uint32_t BLUE  = Adafruit_NeoPixel::Color(20, 90, 255);
const uint32_t GREEN = Adafruit_NeoPixel::Color(0, 170, 50);
const uint32_t AMBER = Adafruit_NeoPixel::Color(255, 120, 0);
const uint32_t DIMW  = Adafruit_NeoPixel::Color(12, 12, 12);

int cue = 0, warnIn = 0, budget = 0;
int warnShown = 0;
unsigned long warnChangedAt = 0, lastMsg = 0, lastChirp = 0;
int prevCue = 0;
bool criticalAnnounced = false;
char buf[32]; uint8_t len = 0;

void parseLine(const char* s) {
  if (s[0] != 'S') return;
  int c, w, b;
  if (sscanf(s + 1, "%d,%d,%d", &c, &w, &b) == 3) {
    cue = c ? 1 : 0; warnIn = constrain(w, 0, 2); budget = b;
    lastMsg = millis();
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
  strip.clear();
  if (!live) {
    strip.setPixelColor(0, DIMW); strip.setPixelColor(NUM_LEDS - 1, DIMW);
    strip.show(); prevCue = 0; return;
  }
  // status corners: escalate immediately, de-escalate only after 2 s
  if (warnIn > warnShown || (warnIn < warnShown && now - warnChangedAt > 2000)) {
    warnShown = warnIn; warnChangedAt = now;
  }
  if (warnIn >= warnShown) warnChangedAt = now;
  uint32_t corner;
  if (warnShown == 2) {
    float k = 0.25 + 0.75 * (0.5 + 0.5 * sin(now / 1000.0 * 2 * PI * 0.8));  // 0.8 Hz breathing
    corner = Adafruit_NeoPixel::Color((uint8_t)(255 * k), 0, 0);
  } else if (warnShown == 1) {
    corner = AMBER;
  } else {
    corner = budget >= 0 ? GREEN : AMBER;
  }
  strip.setPixelColor(0, corner); strip.setPixelColor(NUM_LEDS - 1, corner);

  if (cue) for (int k = 1; k <= 8; k++) strip.setPixelColor(k, BLUE);
  strip.show();

  if (cue && !prevCue && now - lastChirp > 1200) { tone(BUZZER_PIN, 1800, 120); lastChirp = now; }
  if (warnShown == 2 && !criticalAnnounced) {
    tone(BUZZER_PIN, 600, 150); delay(200); tone(BUZZER_PIN, 600, 150);
    criticalAnnounced = true;
  }
  prevCue = cue;
}

void demo() {
  const int seq[][3] = {{0,0,20},{1,0,20},{0,0,20},{1,1,-5},{0,1,-5},{1,2,-20},{0,2,-20},{0,0,0}};
  for (auto& s : seq) {
    unsigned long t0 = millis();
    while (millis() - t0 < 1500) {
      cue = s[0]; warnIn = s[1]; budget = s[2]; lastMsg = millis(); render(); delay(20);
    }
  }
  lastMsg = 0; criticalAnnounced = false;
}

void setup() {
  Serial.begin(115200);
  pinMode(DEMO_BTN, INPUT_PULLUP);
  strip.begin(); strip.setBrightness(BRIGHTNESS);
  for (int k = 0; k < NUM_LEDS; k++) { strip.setPixelColor(k, BLUE); strip.show(); delay(35); }  // self-test
  delay(150); strip.clear(); strip.show();
  tone(BUZZER_PIN, 1500, 80);
}

void loop() {
  readSerial();
  if (digitalRead(DEMO_BTN) == LOW && millis() - lastMsg > 1000) demo();
  render();
  delay(10);
}
