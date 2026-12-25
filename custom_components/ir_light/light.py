"""IR Controlled Light Plataform"""
import logging
import voluptuous as vol
import asyncio # for delay
import time
from homeassistant.components.light import (
  ATTR_BRIGHTNESS,
  ATTR_COLOR_TEMP_KELVIN,
  ATTR_EFFECT,
  ATTR_HS_COLOR,
  ColorMode,
  LightEntity,
  LightEntityFeature,
)
from homeassistant.config_entries import ConfigEntry 
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoredExtraData, RestoreEntity
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType, StateType

_LOGGER = logging.getLogger(__name__)

DOMAIN = "ir_light"
DEFAULT_NAME = "IR Light"

COLOR_CENTERS = {
  "color_red": 0,
  "color_orange": 30,
  "color_yellow": 60,
  "color_chartreuse": 90,
  "color_green": 120,
  "color_spring": 150,
  "color_cyan": 180,
  "color_azure": 210,
  "color_blue": 240,
  "color_violet": 270,
  "color_magenta": 300,
  "color_rose": 330,
}

# Color temperature mode: IR button config key -> nominal kelvin of that button
CT_BUTTONS = {
  "ct_button_warm": 2700,
  "ct_button_natural": 4000,
  "ct_button_cool": 6500,
}

async def async_setup_entry(
  hass: HomeAssistant,
  config_entry: ConfigEntry,
  async_add_entities: AddEntitiesCallback,
) -> None:
  """Configs IR light using Config Entry."""

  data = hass.data[DOMAIN][config_entry.entry_id]

  name = data.get(CONF_NAME)

  light = IrLight(hass, name, data)
  # The calibrate button of this entry drives the same entity
  hass.data.setdefault(f"{DOMAIN}_lights", {})[config_entry.entry_id] = light
  async_add_entities([light], True)


class IrLight(LightEntity, RestoreEntity):
  """IR Light class"""

  def __init__(self, hass: HomeAssistant, name: str, config_data: dict):
    """Constructor"""
    self.hass = hass
    self._name = name
    self._config_data = config_data

    self._is_color_temp_mode = config_data.get("light_mode") == "color_temperature"
    self._color_temp_kelvin = None

    if self._is_color_temp_mode:
      self._ct_buttons = {
        kelvin: config_data[key]
        for key, kelvin in CT_BUTTONS.items()
        if config_data.get(key)
      }
      # Remotes with temperature +/- buttons are stepped like brightness
      self._ct_up = config_data.get("ct_button_up")
      self._ct_down = config_data.get("ct_button_down")
      self._ct_steps = int(config_data.get("color_temp_levels") or 10)
      self._attr_color_mode = ColorMode.COLOR_TEMP
      self._attr_supported_color_modes = {ColorMode.COLOR_TEMP}
      self._attr_min_color_temp_kelvin = min(CT_BUTTONS.values())
      self._attr_max_color_temp_kelvin = max(CT_BUTTONS.values())
    else:
      self._ct_buttons = {}
      self._ct_up = self._ct_down = None
      self._ct_steps = 0
      self._attr_color_mode = ColorMode.HS
      self._attr_supported_color_modes = {ColorMode.HS}

    # --- Persistent states ---
    self._state = False
    self._brightness = 255
    self._effect = None
    self._hs_color = None
    self._color_steps = self._config_data.get("brightness_levels")
    self._sync_on_unknown = self._config_data.get("sync_on_unknown", False)
    # True once the lamp has been driven to a known brightness level
    self._synced = False
    # Days after which the next turn-on syncs again (0: never)
    self._resync_days = int(self._config_data.get("resync_days") or 0)
    self._last_sync = None
    # A command takes several seconds of presses: run one at a time
    self._lock = asyncio.Lock()

    self.button_map = {
      'ON': self._config_data.get('ir_button_on'),
      'OFF': self._config_data.get('ir_button_off'),
      'EFFECT_FLASH': self._config_data.get('ir_button_effect_flash'),
      'EFFECT_SMOOTH': self._config_data.get('ir_button_effect_smooth'),
      'BRIGHT_UP': self._config_data.get('ir_button_bright_up'),
      'BRIGHT_DOWN': self._config_data.get('ir_button_bright_down'),
    }

    # Effects only exist in RGB mode
    self._effect_list = []
    if not self._is_color_temp_mode:
      if self.button_map.get('EFFECT_FLASH'):
        self._effect_list.append("Flash")
      if self.button_map.get('EFFECT_SMOOTH'):
        self._effect_list.append("Smooth")

    self._attr_supported_features = LightEntityFeature(0)
    if self._effect_list:
      self._attr_supported_features |= LightEntityFeature.EFFECT

  def _sync_signature(self) -> list:
    """Settings that, when changed, make an earlier sync worthless"""
    signature = [self._color_steps] + [
      self.button_map.get(key) for key in ("ON", "OFF", "BRIGHT_UP", "BRIGHT_DOWN")
    ]
    if self._ct_stepped:
      signature += [self._ct_steps, self._ct_up, self._ct_down]
    return signature

  @property
  def extra_restore_state_data(self) -> RestoredExtraData:
    """Values to keep across restarts, also while the light is off"""
    return RestoredExtraData({
      "brightness": self._brightness,
      "color_temp_kelvin": self._color_temp_kelvin,
      "hs_color": list(self._hs_color) if self._hs_color else None,
      "effect": self._effect,
      "synced": self._synced,
      "last_sync": self._last_sync,
      "sync_signature": self._sync_signature(),
    })

  async def async_added_to_hass(self) -> None:
    """Restores the last known state. IR gives no feedback to read it from"""
    await super().async_added_to_hass()

    last_state = await self.async_get_last_state()
    if last_state is not None:
      self._state = last_state.state == "on"

    last_data = await self.async_get_last_extra_data()
    if last_data is None:
      return
    data = last_data.as_dict()

    self._last_sync = data.get("last_sync")
    if data.get("brightness") is not None:
      self._brightness = data["brightness"]
    self._synced = (
      data.get("synced", False)
      and data.get("sync_signature") == self._sync_signature()
    )

    # Ignore values that belong to the other light mode
    if self._is_color_temp_mode:
      self._color_temp_kelvin = data.get("color_temp_kelvin")
    else:
      if data.get("hs_color"):
        self._hs_color = tuple(data["hs_color"])
      if data.get("effect") in self._effect_list:
        self._effect = data["effect"]

  @property
  def name(self) -> str:
    return self._name

  @property
  def unique_id(self) -> str:
    return f"{DOMAIN}_{self._name.lower().replace(' ', '_')}"

  @property
  def is_on(self) -> bool:
    return self._state

  @property
  def brightness(self) -> int | None:
    """Returns brightness (0-255)"""
    return self._brightness

  #@property
  #def supported_features(self) -> int:
  #  features = SUPPORT_BRIGHTNESS | SUPPORT_COLOR
  #  if self._effect_list:
  #    features |= SUPPORT_EFFECT
  #    self._attr_supported_features = LightEntityFeature.EFFECT
  #  return features

  @property
  def effect_list(self) -> list[str] | None:
    return self._effect_list if self._effect_list else None

  @property
  def effect(self) -> str | None:
    return self._effect

  @property
  def hs_color(self) -> tuple[float, float] | None:
    return self._hs_color

  @property
  def color_temp_kelvin(self) -> int | None:
    return self._color_temp_kelvin

  async def _async_map_color_temp_to_button(self, kelvin: int) -> None:
    """Presses the configured white button closest to the requested kelvin"""
    if not self._ct_buttons:
      return

    best_kelvin = min(self._ct_buttons, key=lambda k: abs(k - kelvin))
    _LOGGER.debug(f"Closest match for {kelvin}K: {self._ct_buttons[best_kelvin]} ({best_kelvin}K)")

    # Report the temperature the light really is at, not the requested one
    self._color_temp_kelvin = best_kelvin
    await self._async_press_button(self._ct_buttons[best_kelvin])

  @property
  def _ct_stepped(self) -> bool:
    return bool(self._ct_up and self._ct_down)

  def _ct_level(self, kelvin: int) -> int:
    """Step number (1 = warmest) closest to the given kelvin"""
    low, high = self._attr_min_color_temp_kelvin, self._attr_max_color_temp_kelvin
    level = 1 + round((kelvin - low) / (high - low) * (self._ct_steps - 1))
    return max(1, min(self._ct_steps, level))

  def _ct_kelvin(self, level: int) -> int:
    low, high = self._attr_min_color_temp_kelvin, self._attr_max_color_temp_kelvin
    return round(low + (level - 1) * (high - low) / (self._ct_steps - 1))

  async def _async_press_times(self, entity_id: str, times: int) -> None:
    for _ in range(times):
      await self._async_press_button(entity_id)
      await asyncio.sleep(0.5)

  async def _async_set_color_temp(self, kelvin: int, from_end: bool = False) -> None:
    """Sets the white color temperature, with step or preset buttons.

    from_end ignores the remembered position of a stepped remote: it goes
    to the coolest step first and counts down from there.
    """
    if not self._ct_stepped:
      await self._async_map_color_temp_to_button(kelvin)
      await asyncio.sleep(0.5)
      return

    target = self._ct_level(kelvin)
    if from_end or self._color_temp_kelvin is None:
      await self._async_press_times(self._ct_up, self._ct_steps + 2)
      await self._async_press_times(self._ct_down, self._ct_steps - target)
    else:
      diff = target - self._ct_level(self._color_temp_kelvin)
      # Two extra presses at either end, as with brightness
      if target == self._ct_steps:
        await self._async_press_times(self._ct_up, abs(diff) + 2)
      elif target == 1:
        await self._async_press_times(self._ct_down, abs(diff) + 2)
      else:
        await self._async_press_times(self._ct_up if diff > 0 else self._ct_down, abs(diff))
    self._color_temp_kelvin = self._ct_kelvin(target)

  async def _async_map_color_to_button(self, hue: float, sat: float) -> None:
    """Color Selector Script"""

    button_id = None

    if sat < 10:
      button_id = self._config_data.get("color_white")
      if button_id:
        await self._async_press_button(button_id)
      return

    available_buttons = {}
    for key, center_hue in COLOR_CENTERS.items():
      b_id = self._config_data.get(key)
      if b_id:
        available_buttons[center_hue] = b_id

    best_button = None
    min_distance = 361

    for center_hue, b_id in available_buttons.items():
      distance = abs(hue - center_hue)
      if distance > 180:
        distance = 360 - distance

      if distance < min_distance:
        min_distance = distance
        best_button = b_id

    if best_button:
      _LOGGER.debug(f"Closest match for Hue {hue}: {best_button} (dist: {min_distance})")
      await self._async_press_button(best_button)

  async def _async_press_button(self, entity_id: str) -> None:
    """Helper to press the corresponding IR button."""

    if not entity_id or not isinstance(entity_id, str):
      _LOGGER.warning(f"Entity_id not found for action.")
      return

    domain = entity_id.split(".")[0]

    if domain == "button":
      service_domain = "button"
      service_name = "press"
    elif domain in ["scene", "script"]:
      service_domain = domain
      service_name = "turn_on"
    else:
      # Future prof
      service_domain = "homeassistant"
      service_name = "turn_on"
    
    await self.hass.services.async_call(
      service_domain,
      service_name,
      {"entity_id": entity_id},
      blocking=False
    )

  def _resync_due(self) -> bool:
    """True when the periodic sync should run with this turn-on.

    Only while off, so the lamp never blinks during a brightness change.
    """
    if not self._resync_days or self._state:
      return False
    if self._last_sync is None:
      return True
    return time.time() - self._last_sync >= self._resync_days * 86400

  async def _async_sync(self, kwargs: dict) -> bool:
    """Puts the lamp in a known state before a command, when needed.

    Returns True if it did, which leaves the lamp on.
    """
    if ATTR_BRIGHTNESS in kwargs and round(kwargs[ATTR_BRIGHTNESS] / 255 * self._color_steps) <= 0:
      return False

    due = self._resync_due()
    needs_brightness = due or (self._sync_on_unknown and not self._synced)
    # A preset button can be left to the command itself. Step buttons cannot:
    # their position has to be known before counting from it
    needs_color_temp = (
      self._is_color_temp_mode
      and (self._ct_stepped or ATTR_COLOR_TEMP_KELVIN not in kwargs)
      and (needs_brightness or (self._sync_on_unknown and self._color_temp_kelvin is None))
    )
    if not (needs_brightness or needs_color_temp) or not self._buttons_available():
      return False

    # The lamp may be off even if HA says on. ON is only unsafe to repeat
    # when a single toggle button does both
    if not self._state or self.button_map.get('ON') != self.button_map.get('OFF'):
      await self._async_press_button(self.button_map.get('ON'))
      self._state = True
      await asyncio.sleep(0.5)

    if needs_brightness:
      # Back to the remembered level, in case the command sets no brightness
      await self._async_drive_to(self._brightness)
      self._synced = True
      self._last_sync = time.time()

    if needs_color_temp:
      # The requested or remembered temperature, else the warmest
      kelvin = kwargs.get(ATTR_COLOR_TEMP_KELVIN) or self._color_temp_kelvin
      await self._async_set_color_temp(kelvin or self._warmest_kelvin(), from_end=True)

    self._state = True
    return True

  def _warmest_kelvin(self) -> int:
    if self._ct_stepped or not self._ct_buttons:
      return self._attr_min_color_temp_kelvin
    return min(self._ct_buttons)

  def _buttons_available(self) -> bool:
    """False while the buttons a sync depends on cannot be pressed"""
    buttons = [self.button_map.get(key) for key in ("ON", "BRIGHT_UP", "BRIGHT_DOWN")]
    if self._ct_stepped:
      buttons += [self._ct_up, self._ct_down]
    for button in buttons:
      state = self.hass.states.get(button)
      if state is None or state.state == "unavailable":
        return False
    return True

  async def _async_drive_to(self, brightness: int) -> None:
    """Goes to maximum, a known position, then down to the given brightness.

    Leaves the reported values untouched, so commands queued meanwhile
    and saved state never see temporary ones.
    """
    # Two extra presses as margin: the lamp ignores them once at maximum
    for _ in range(self._color_steps + 2):
      await self._async_press_button(self.button_map.get('BRIGHT_UP'))
      await asyncio.sleep(0.5)

    level = int(round((brightness / 255) * self._color_steps))
    level = max(1, min(self._color_steps, level))
    for _ in range(self._color_steps - level):
      await self._async_press_button(self.button_map.get('BRIGHT_DOWN'))
      await asyncio.sleep(0.5)

  async def async_calibrate(self) -> None:
    """Makes the lamp match what Home Assistant shows"""
    async with self._lock:
      if not self._buttons_available():
        raise HomeAssistantError("The IR buttons of this light are unavailable")

      # Same rule as the sync: a toggle button must not be repeated
      if not self._state or self.button_map.get('ON') != self.button_map.get('OFF'):
        await self._async_press_button(self.button_map.get('ON'))
        await asyncio.sleep(0.5)

      await self._async_drive_to(self._brightness)
      self._synced = True
      self._last_sync = time.time()

      if self._is_color_temp_mode:
        kelvin = self._color_temp_kelvin or self._warmest_kelvin()
        await self._async_set_color_temp(kelvin, from_end=True)

      if not self._state:
        await self._async_press_button(self.button_map.get('OFF'))

      self.async_write_ha_state()

  async def async_press_mode(self, entity_id: str) -> None:
    """Sends a mode button, never in the middle of another command"""
    async with self._lock:
      state = self.hass.states.get(entity_id)
      if state is None or state.state == "unavailable":
        raise HomeAssistantError("The mode button of this light is unavailable")
      await self._async_press_button(entity_id)
      await asyncio.sleep(0.5)

  async def async_turn_on(self, **kwargs) -> None:
    async with self._lock:
      await self._async_turn_on(**kwargs)

  async def async_turn_off(self, **kwargs) -> None:
    async with self._lock:
      await self._async_turn_off(**kwargs)

  async def _async_turn_on(self, **kwargs) -> None:
    """Turn on light. Manages brightness, color and effect"""

    if await self._async_sync(kwargs) and not kwargs:
      # A plain turn-on is already done. Pressing ON again would switch a
      # lamp with a single toggle button back off
      self.async_write_ha_state()
      return

    # --- 1. Color Management (set_hs) ---
    if ATTR_HS_COLOR in kwargs:
      self._hs_color = kwargs[ATTR_HS_COLOR]
      hue, sat = self._hs_color

      if not self._state or not kwargs:
        await self._async_press_button(self.button_map.get('ON'))
        self._state = True
        await asyncio.sleep(0.5)

      await self._async_map_color_to_button(hue, sat)

    # --- 1b. Color temperature Management (color_temperature mode) ---
    if ATTR_COLOR_TEMP_KELVIN in kwargs and self._is_color_temp_mode:
      if not self._state or not kwargs:
        await self._async_press_button(self.button_map.get('ON'))
        self._state = True
        await asyncio.sleep(0.5)

      await self._async_set_color_temp(kwargs[ATTR_COLOR_TEMP_KELVIN])

    # --- 2. Effect  Management (set_effect) ---
    if ATTR_EFFECT in kwargs:
      effect = kwargs[ATTR_EFFECT]
      self._effect = effect

      if not self._state or not kwargs:
        await self._async_press_button(self.button_map.get('ON'))
        self._state = True
        await asyncio.sleep(0.5)

      await self._async_press_button(self.button_map.get(f"EFFECT_{effect.upper()}"))

    # --- 3. Brightness Management (set_level) ---
    if ATTR_BRIGHTNESS in kwargs:
      requested_brightness = kwargs[ATTR_BRIGHTNESS]

      target_ir_level = int(round((requested_brightness / 255) * self._color_steps))
      target_ir_level = max(0, min(self._color_steps, target_ir_level)) 
      current_ir_level = int(round((self._brightness / 255) * self._color_steps))

      # Replicar la lógica de pulsos de brillo (arriba/abajo)
      if target_ir_level == 0:
        await self._async_press_button(self.button_map.get('OFF'))
        self._state = False
        self._effect = None # Clean effect
        self.async_write_ha_state()
        return
      else:
        if not self._state or not kwargs:
          await self._async_press_button(self.button_map.get('ON'))
          self._state = True
          await asyncio.sleep(0.5)

        diff = target_ir_level - current_ir_level
        presses = abs(diff)
        # At either end the lamp ignores extra presses, so send two more:
        # any drift is corrected there without a visible sync
        if target_ir_level in (1, self._color_steps):
          presses += 2

        if presses:
          if target_ir_level == self._color_steps:
            action_key = 'BRIGHT_UP'
          elif target_ir_level == 1:
            action_key = 'BRIGHT_DOWN'
          else:
            action_key = 'BRIGHT_UP' if diff > 0 else 'BRIGHT_DOWN'

          # Executes brigthness change N times
          for _ in range(presses):
            await self._async_press_button(self.button_map.get(action_key))
            # Delay
            await asyncio.sleep(0.5)

        # Save new brightness (HA range)
        self._brightness = requested_brightness

    # --- 4. General switch (turn_on) ---
    # If nothing has change before or have changed but it was not ON
    if not self._state or not kwargs:
      await self._async_press_button(self.button_map.get('ON'))
      self._state = True

    self.async_write_ha_state()

  async def _async_turn_off(self, **kwargs) -> None:
    """Turn off light"""
    await self._async_press_button(self.button_map.get('OFF'))
    self._state = False
    self._effect = None # Clean effect

    self.async_write_ha_state()

