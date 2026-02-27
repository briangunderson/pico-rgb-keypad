# Pico RGB Keypad - Home Assistant Security Dashboard

## Overview
MicroPython application for the **Pimoroni Pico RGB Keypad Base** with a **Raspberry Pi Pico W**.
Displays real-time Home Assistant entity states on 16 RGB buttons and provides quick-action controls.

**Status**: v1.0 - Working initial build

## Hardware
- Pimoroni Pico RGB Keypad Base (4x4 APA102 RGB buttons)
- Raspberry Pi Pico W (RP2040 + CYW43 WiFi)
- Requires **Pimoroni MicroPython firmware** (includes `picokeypad` C module)

## Files
| File | Purpose |
|------|---------|
| `main.py` | Main application - runs on boot |
| `secrets.py` | WiFi + HA credentials (user-created, gitignored) |
| `secrets_example.py` | Template for secrets.py |

## Architecture
- **Single API call**: Uses HA's `/api/template` endpoint with Jinja2 to fetch all 12 entity states as CSV in one HTTP request (memory-efficient for Pico W)
- **50ms main loop**: Fast button polling with 5-second state refresh cycle
- **Motion pulse**: Rising-edge detection triggers a 3-second blinking animation on motion/doorbell buttons
- **WiFi reconnect**: Auto-reconnects with blue chase LED animation on disconnect

## Button Layout
```
Row 1 - Security:   [0] Alarm Status   [1] Front Lock     [2] Front Door    [3] Garage Entry
Row 2 - Entry Pts:  [4] Rear Slider    [5] Basement Door   [6] Basement Win  [7] Bath Window
Row 3 - Motion:     [8] Main Floor     [9] Upstairs       [10] Basement     [11] Doorbell
Row 4 - Actions:   [12] Good Morning  [13] Workday       [14] Relax        [15] Office Toggle
```

## Button Actions
- **0 (Alarm)**: Status display only (requires code - no keypad toggle for safety)
- **1 (Lock)**: Press to toggle lock/unlock front door
- **2-11 (Sensors)**: Status display, press flashes white to acknowledge
- **12-14 (Scenes)**: Activates HA scene on press
- **15 (Office)**: Toggles Brian's Office lights

## Color Key
- **Doors/Windows**: dim green = closed, bright red = open
- **Lock**: dim green = locked, bright red = unlocked, yellow = transitioning
- **Alarm**: dim blue = disarmed, dim cyan = armed_home, dim green = armed_away, dim purple = armed_night, orange = arming, red = triggered
- **Motion**: very dim = clear, yellow pulse = motion detected
- **Doorbell**: very dim = idle, white pulse = ring detected
- **Actions**: dim themed color = idle, bright flash on press

## Configuration
All tunable values are constants at the top of `main.py`:
- `BRIGHTNESS` (0.0-1.0) - LED brightness
- `POLL_MS` - HA polling interval in ms
- `FLASH_DURATION_MS` - motion alert blink duration
- `TEMPLATE` - Jinja2 template listing monitored entities
- `SCENES` dict - maps button index to scene entity_id

## Setup Requirements
1. Pimoroni MicroPython firmware flashed to Pico W
2. `secrets.py` with WiFi creds + HA long-lived access token
3. `urequests` module (may need `mip.install('urequests')`)

## Customization Ideas
- Add alarm arm/disarm with code (add `HA_ALARM_CODE` to secrets, pass in `ha_call`)
- Add garage door toggle button
- Temperature display mode (cycle colors based on room temps)
- Use long-press vs short-press for different actions per button
- Add printer status monitoring (PrusaMK4 entities exist in HA)
