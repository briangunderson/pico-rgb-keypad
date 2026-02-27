"""
Home Assistant Security Dashboard - Pimoroni Pico RGB Keypad + Pico W

Monitors your home's doors, windows, motion sensors, alarm, and lock.
Bottom row provides quick-action scene/light buttons.

Button Layout (as viewed from front):
  0: Alarm Status    1: Front Lock     2: Front Door     3: Garage Entry
  4: Rear Slider     5: Basement Door  6: Basement Win   7: Bath Window
  8: Main Floor Mot  9: Upstairs Mot  10: Basement Mot  11: Doorbell
 12: Good Morning   13: Workday       14: Relax         15: Office Toggle

Color Key:
  Doors/Windows: dim green = closed, bright red = open
  Lock:          dim green = locked, bright red = unlocked
  Alarm:         dim blue = disarmed, dim cyan = armed_home, etc.
  Motion:        very dim = clear, yellow flash = motion detected
  Actions:       dim color = idle, bright flash = activated
"""

from picokeypad import PicoKeypad
import network
import time
import gc
import json

kp = PicoKeypad()

try:
    import urequests as requests
except ImportError:
    try:
        import requests
    except ImportError:
        kp.set_brightness(0.5)
        for i in range(16):
            kp.illuminate(i, 255, 50, 0)
        kp.update()
        print("Missing urequests. In Thonny REPL run:")
        print("  import mip; mip.install('urequests')")
        raise SystemExit

try:
    from secrets import WIFI_SSID, WIFI_PASSWORD, HA_URL, HA_TOKEN
except ImportError:
    kp.set_brightness(0.5)
    for i in range(16):
        kp.illuminate(i, 255, 0, 0)
    kp.update()
    print("Copy secrets_example.py -> secrets.py and fill in values")
    raise SystemExit


# ==========================================================================
# Configuration
# ==========================================================================

BRIGHTNESS = 0.3
POLL_MS = 5000
FLASH_DURATION_MS = 3000

HEADERS = {
    "Authorization": "Bearer " + HA_TOKEN,
    "Content-Type": "application/json",
}

# HA Jinja2 template - fetches all 12 monitored states in ONE API call
# Returns CSV: alarm,lock,front_door,garage,...,doorbell
TEMPLATE = (
    "{{ states('alarm_control_panel.fairlawn_alarm_system') }}"
    ",{{ states('lock.front_door_3') }}"
    ",{{ states('binary_sensor.front_door') }}"
    ",{{ states('binary_sensor.garage_entry_door') }}"
    ",{{ states('binary_sensor.rear_sliding_door') }}"
    ",{{ states('binary_sensor.basement_door') }}"
    ",{{ states('binary_sensor.basement_windows') }}"
    ",{{ states('binary_sensor.main_floor_bath_window') }}"
    ",{{ states('binary_sensor.main_floor_motion') }}"
    ",{{ states('binary_sensor.upstairs_motion_2') }}"
    ",{{ states('binary_sensor.basement_motion') }}"
    ",{{ states('binary_sensor.g4_doorbell_pro_binarysensor') }}"
)


# ==========================================================================
# Colors (R, G, B)
# ==========================================================================

RED     = (255, 0, 0)
GREEN   = (0, 255, 0)
BLUE    = (0, 0, 255)
YELLOW  = (255, 180, 0)
CYAN    = (0, 255, 255)
PURPLE  = (140, 0, 255)
WHITE   = (255, 255, 255)
ORANGE  = (255, 90, 0)
MAGENTA = (255, 0, 120)
OFF     = (0, 0, 0)

# Dim idle-state colors
dRED     = (30, 0, 0)
dGREEN   = (0, 25, 0)
dBLUE    = (0, 0, 25)
dCYAN    = (0, 18, 18)
dPURPLE  = (12, 0, 18)
dWHITE   = (10, 10, 10)
dORANGE  = (22, 8, 0)
dMAGENTA = (18, 0, 10)
dYELLOW  = (18, 14, 0)
VDIM     = (2, 2, 2)

# Alarm state colors
ALARM_MAP = {
    "disarmed": dBLUE,
    "armed_home": dCYAN,
    "armed_away": dGREEN,
    "armed_night": dPURPLE,
    "arming": ORANGE,
    "triggered": RED,
    "pending": YELLOW,
}

# Action button colors (idle / flash)
ACT_IDLE  = {12: dORANGE, 13: dCYAN, 14: dPURPLE, 15: dMAGENTA}
ACT_FLASH = {12: ORANGE,  13: CYAN,  14: PURPLE,  15: MAGENTA}


# ==========================================================================
# Keypad helpers
# ==========================================================================

kp.set_brightness(BRIGHTNESS)
NUM = kp.get_num_pads()


def led(i, c):
    kp.illuminate(i, c[0], c[1], c[2])


def leds_all(c):
    for i in range(NUM):
        led(i, c)
    kp.update()


# ==========================================================================
# State -> Color mapping
# ==========================================================================

def state_color(idx, state):
    """Return the LED color for button idx given its HA entity state."""
    if idx == 0:
        return ALARM_MAP.get(state, dWHITE)
    if idx == 1:
        if state == "locked":
            return dGREEN
        if state == "unlocked":
            return RED
        return YELLOW  # locking / unlocking
    if 2 <= idx <= 7:  # door & window contact sensors (off = closed)
        return dGREEN if state == "off" else RED
    if 8 <= idx <= 10:  # motion sensors
        return YELLOW if state == "on" else VDIM
    if idx == 11:  # doorbell
        return WHITE if state == "on" else VDIM
    return OFF


# ==========================================================================
# WiFi
# ==========================================================================

def wifi_connect():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if wlan.isconnected():
        return wlan

    wlan.connect(WIFI_SSID, WIFI_PASSWORD)
    t = 0
    while not wlan.isconnected():
        leds_all(OFF)
        led(t % NUM, BLUE)
        kp.update()
        time.sleep_ms(120)
        t += 1
        if t > 150:  # ~18s timeout
            leds_all(RED)
            kp.update()
            raise RuntimeError("WiFi timeout")

    leds_all(GREEN)
    time.sleep_ms(400)
    print("WiFi:", wlan.ifconfig()[0])
    return wlan


# ==========================================================================
# Home Assistant API
# ==========================================================================

def ha_fetch():
    """Poll all entity states in one HTTP request via HA template API."""
    try:
        r = requests.post(
            HA_URL + "/api/template",
            headers=HEADERS,
            data=json.dumps({"template": TEMPLATE}),
        )
        if r.status_code == 200:
            parts = r.text.strip().split(",")
            r.close()
            gc.collect()
            return parts
        print("HA poll status:", r.status_code)
        r.close()
    except Exception as e:
        print("Poll err:", e)
    gc.collect()
    return None


def ha_call(domain, service, entity):
    """Call a Home Assistant service action."""
    try:
        r = requests.post(
            HA_URL + "/api/services/" + domain + "/" + service,
            headers=HEADERS,
            data=json.dumps({"entity_id": entity}),
        )
        ok = r.status_code == 200
        r.close()
        gc.collect()
        return ok
    except Exception as e:
        print("Call err:", e)
    gc.collect()
    return False


# ==========================================================================
# Button press actions
# ==========================================================================

SCENES = {
    12: "scene.main_floor_good_morning",
    13: "scene.basement_workday",
    14: "scene.basement_relax",
}


def on_press(idx, states):
    """Handle a button press with visual feedback + HA action."""

    # Alarm (status only - requires code, so no toggle from keypad)
    if idx == 0:
        led(0, WHITE)
        kp.update()
        time.sleep_ms(150)
        return

    # Front door lock toggle
    if idx == 1 and states and len(states) > 1:
        if states[1] == "locked":
            led(1, RED)
            kp.update()
            ha_call("lock", "unlock", "lock.front_door_3")
        else:
            led(1, GREEN)
            kp.update()
            ha_call("lock", "lock", "lock.front_door_3")
        time.sleep_ms(300)
        return

    # Sensor buttons (2-11): info only, flash to acknowledge
    if 2 <= idx <= 11:
        led(idx, WHITE)
        kp.update()
        time.sleep_ms(100)
        return

    # Scene activation
    if idx in SCENES:
        led(idx, ACT_FLASH[idx])
        kp.update()
        ha_call("scene", "turn_on", SCENES[idx])
        time.sleep_ms(300)
        return

    # Office lights toggle
    if idx == 15:
        led(15, MAGENTA)
        kp.update()
        ha_call("light", "toggle", "light.brians_office")
        time.sleep_ms(300)


# ==========================================================================
# Main loop
# ==========================================================================

def main():
    # Boot animation
    for i in range(NUM):
        led(i, dWHITE)
        kp.update()
        time.sleep_ms(30)

    wlan = wifi_connect()

    states = None
    last_poll = 0
    last_btns = 0
    flash_until = {}  # button idx -> ticks_ms deadline for motion pulse

    def refresh_leds():
        """Repaint all LEDs from current state."""
        if not states:
            return
        now = time.ticks_ms()
        for i in range(12):
            if i >= len(states):
                break
            # Motion/doorbell pulse effect on rising edge
            if i in flash_until and time.ticks_diff(flash_until[i], now) > 0:
                bright = (now // 150) % 2 == 0
                if i <= 10:
                    led(i, YELLOW if bright else dYELLOW)
                else:
                    led(i, WHITE if bright else dWHITE)
            else:
                flash_until.pop(i, None)
                led(i, state_color(i, states[i]))
        for i in range(12, 16):
            led(i, ACT_IDLE.get(i, OFF))
        kp.update()

    # Initial state fetch
    states = ha_fetch()
    refresh_leds()
    print("Dashboard ready!")

    while True:
        now = time.ticks_ms()

        # --- Poll HA periodically ---
        if time.ticks_diff(now, last_poll) >= POLL_MS:
            last_poll = now
            if not wlan.isconnected():
                try:
                    wlan = wifi_connect()
                except Exception:
                    time.sleep_ms(2000)
                    continue

            new = ha_fetch()
            if new:
                # Detect motion/doorbell rising edges -> trigger pulse
                if states:
                    for i in range(8, 12):
                        if i < len(new) and i < len(states):
                            if new[i] == "on" and states[i] != "on":
                                flash_until[i] = time.ticks_add(now, FLASH_DURATION_MS)
                states = new

        # --- Update LEDs (handles pulse animations) ---
        refresh_leds()

        # --- Check buttons ---
        btns = kp.get_button_states()
        if btns != last_btns:
            for i in range(NUM):
                if (btns & (1 << i)) and not (last_btns & (1 << i)):
                    on_press(i, states)
                    last_poll = 0  # force immediate state refresh
            last_btns = btns

        time.sleep_ms(50)


main()
