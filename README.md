# Home Assistant IR RGB Light Integration

[![GitHub Release][releases-shield]][releases]
[![GitHub Activity][commits-shield]][commits]
[![Downloads][download-latest-shield]]()
[![License][license-shield]](LICENSE)

# Home Assistant IR RGB Light Integration

This integration allows you to control "dumb" RGB LED lights (controlled via Infrared remotes) as if they were native smart lights in Home Assistant. It maps the **HS (Hue & Saturation) color wheel** and **Brightness** levels to specific IR button presses.

This was inspired by this video https://www.youtube.com/watch?v=yvfctsO6A8k.

## ✨ Features
* **Native Color Wheel:** Select any color; the integration automatically calculates and presses the closest configured IR button using circular angular distance.
* **Proximity Mapping:** If you only have 4 buttons (Red, Green, Blue, White), selecting "Orange" on the UI will automatically trigger the "Red" IR command.
* **Adjustable Brightness Steps:** Define how many levels of brightness your remote supports (e.g., 5 steps or 10 steps) for accurate dimming.
* **Configurable Effects:** Map Home Assistant light effects (Flash, Smooth) to your remote's effect buttons.
* **Fully Configurable UI:** No YAML needed. Setup and reconfigure buttons directly via the Integrations dashboard.

## 🛠️ Installation

### HACS Installation

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?category=Integration&repository=HA-IR-Light&owner=Infinitte)

Or Search for `IR RGB Light Mapper` in HACS and install it under the "Integrations" category.

- Restart Home Assistant
- In the HA UI go to Settings -> Integrations click "+ Add integration" and search for "IR RGB Light Mapper"
- Follow Configuration steps to create your first entity

### Manual Installation

<details>
<summary>More Details</summary>

- You should take the ir_light.zip file from the latest [published release](https://github.com/Infinitte/HA-IR-Light/releases).
- To install, place the contents of `custom_components` into the `<config directory>/custom_components` folder of your Home Assistant installation.
- Restart Home Assistant
- In the HA UI go to Settings -> Integrations click "+ Add integration" and search for "IR RGB Light Mapper"
- Follow Configuration steps to create your first entity
</details>

## ⚙️ Configuration
During setup, you will be asked for:
1.  **Basic Config:** Light name and mandatory IR buttons (On, Off, Brightness Up/Down).
2.  **Brightness Levels:** The number of presses it takes to go from min to max brightness (Default: 5).
3.  **Mandatory Colors:** Red, Green, Blue, and White buttons.
4.  **Optional Colors:** 9 additional color buttons (Orange, Yellow, Cyan, Magenta, etc.) to increase color accuracy.

### White-only lights (color temperature mode)
For lights that only have warm / natural / cool white buttons, choose **Color temperature** as the light type in the first step. You will then be asked for the Warm (~2700 K), Natural (~4000 K) and Cool (~6500 K) white buttons instead of the color and effect steps. Remotes that change the temperature in steps (+ / - buttons) are supported too: set both buttons and the number of steps, and they are used instead of the fixed ones. At least one white button, or the + / - pair, is required. Lamps with a built-in motion sensor can also map their Static, Motion day and Motion night buttons (in either light type): the integration then adds a "Mode" select. Motion day lights on movement even in a bright room, Motion night only when it is dark, and Static just follows power on and off. The lamp does this by itself, so Home Assistant only sends the button and remembers the choice. The light is exposed with a color temperature slider (2700-6500 K) and, like the color wheel in RGB mode, snaps to the closest configured button. Effects are not available in this mode.

### Restoring the state after a restart

IR gives no feedback, so the integration remembers the last brightness and color it sent and restores them after a restart.

With **Sync on first command when the state is unknown** (on by default for new lights, off for existing ones): on the first turn-on without a remembered state, the light is driven to maximum brightness before applying your command (in color temperature mode, the warmest white is used if you did not choose one). It cannot detect changes made with the physical remote or a power cut to the lamp.

Brightness can still drift if a press is missed. Asking for maximum or minimum brightness sends two extra presses, which corrects it there. You can also set **Sync again after this many days** (0, the default, turns it off): the first turn-on after that period drives the light to maximum before applying your command.

Each light also gets a **Calibrate** button for those cases: it drives the lamp to maximum brightness and then back to the brightness, color temperature and on/off state shown in Home Assistant (in RGB mode, brightness and on/off only).

## 📝 Requirements
* A working IR Bridge (Broadcom, ESPHome, etc.) that exposes buttons to Home Assistant.
* The IR buttons must be already configured as `button` entities in your system.

## ⚖️ License
MIT License

<!---->
[releases-shield]: https://img.shields.io/github/release/Infinitte/HA-IR-Light.svg?style=for-the-badge
[releases]: https://github.com/Infinitte/HA-IR-Light/releases
[license-shield]: https://img.shields.io/github/license/Infinitte/HA-IR-Light.svg?style=for-the-badge
[hacs-installs-shield]: https://img.shields.io/endpoint.svg?url=https%3A%2F%2Flauwbier.nl%2Fhacs%2Fbattery_notes&style=for-the-badge
[commits-shield]: https://img.shields.io/github/commit-activity/y/Infinitte/HA-IR-Light.svg?style=for-the-badge
[commits]: https://github.com/Infinitte/HA-IR-Light/commits/main
[download-latest-shield]: https://img.shields.io/github/downloads/Infinitte/HA-IR-Light/latest/total?style=for-the-badge