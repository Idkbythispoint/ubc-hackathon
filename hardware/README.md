# ESP32 steering-wheel unit

Firmware for the driver display, written during the hackathon and tested on an ESP32 board. It is shown live on stage.

- `esp32_hid_kit/esp32_hid_kit.ino`: firmware for the hackathon kit (ESP32-S3 board, blue LED = lift, white LED = battery warning, buzzer, onboard RGB status).
- `esp32_hid/esp32_hid.ino`: variant for a row of 10 WS2812 LEDs across a wheel.

Both read one serial line every 100 ms at 115200 baud: `S<cue>,<warn>,<budget_x10>`. The 3D race viewer (`web/index.html`) sends these lines over Web Serial from Chrome or Edge. The header of `esp32_hid.ino` also names a `hid_bridge.py` sender; that script is not in this repo, and the race viewer is the sender we use.
