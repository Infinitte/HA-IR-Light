"""Config flow for IR Light Integration"""
import logging
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.selector import selector

_LOGGER = logging.getLogger(__name__)

LIGHT_MODE_RGB = "rgb"
LIGHT_MODE_COLOR_TEMP = "color_temperature"
CT_BUTTON_KEYS = ["ct_button_warm", "ct_button_natural", "ct_button_cool"]
CT_STEP_KEYS = ["ct_button_up", "ct_button_down"]
MODE_BUTTON_KEYS = ["mode_button_static", "mode_button_motion_day", "mode_button_motion_night"]
EFFECT_KEYS = ["ir_button_effect_flash", "ir_button_effect_smooth"]
COLOR_KEYS = [
  f"color_{c.lower()}" for c in [
    "White", "Red", "Green", "Blue", "Orange",
    "Yellow", "Chartreuse", "Spring", "Cyan", "Azure",
    "Violet", "Magenta", "Rose"
  ]
]

LIGHT_MODE_SELECTOR = selector({
  "select": {
    "options": [LIGHT_MODE_RGB, LIGHT_MODE_COLOR_TEMP],
    "mode": "list",
    "translation_key": "light_mode",
  }
})


def _has_ct_button(data: dict) -> bool:
  """True with at least one warm/natural/cool button, or both step buttons"""
  def is_set(key):
    return data.get(key) not in [None, "", "None"]
  return any(map(is_set, CT_BUTTON_KEYS)) or all(map(is_set, CT_STEP_KEYS))


def _mode_fields(entity_filter: dict) -> dict:
  """Optional buttons of lamps with a motion sensor"""
  return {
    vol.Optional(key): selector({"entity": {"filter": entity_filter}})
    for key in MODE_BUTTON_KEYS
  }


def _color_temp_fields(entity_filter: dict, levels: int) -> dict:
  fields = {
    vol.Optional(key): selector({"entity": {"filter": entity_filter}})
    for key in CT_BUTTON_KEYS + CT_STEP_KEYS
  }
  fields[vol.Optional("color_temp_levels", default=levels)] = vol.All(vol.Coerce(int), vol.Range(min=2, max=20))
  return fields

class IrLightConfigFlow(config_entries.ConfigFlow, domain="ir_light"):
  """Config Flow Handler for IR Light"""

  VERSION = 1
  #CONNECTION_CLASS = config_entries.CONN_CLASS_LOCAL_POLL

  def __init__(self):
    self._config_data = {}
    self._entity_filter = {"domain": ["button", "scene", "script"]}

  async def async_step_user(self, user_input=None) -> FlowResult:
    """Handles initial config (Main buttons)"""
    errors: dict = {}

    if user_input is not None:
      self._config_data.update(user_input)
      if self._config_data.get("light_mode") == LIGHT_MODE_COLOR_TEMP:
        return await self.async_step_color_temp()
      return await self.async_step_effects()

    fields = {
      vol.Required(CONF_NAME, default="IR Light"): str,
      vol.Required("light_mode", default=LIGHT_MODE_RGB): LIGHT_MODE_SELECTOR,
      vol.Required("brightness_levels", default=5): vol.All(vol.Coerce(int), vol.Range(min=2, max=20)),
      vol.Required("ir_button_on"): selector({"entity": {"filter": self._entity_filter}}),
      vol.Required("ir_button_off"): selector({"entity": {"filter": self._entity_filter}}),
      vol.Required("ir_button_bright_up"): selector({"entity": {"filter": self._entity_filter}}),
      vol.Required("ir_button_bright_down"): selector({"entity": {"filter": self._entity_filter}}),
      vol.Optional("sync_on_unknown", default=True): selector({"boolean": {}}),
      vol.Optional("resync_days", default=0): vol.All(vol.Coerce(int), vol.Range(min=0, max=90)),
      **_mode_fields(self._entity_filter),
    }

    return self.async_show_form(
      step_id="user",
      data_schema=vol.Schema(fields),
      errors=errors
    )

  async def async_step_effects(self, user_input=None) -> FlowResult:
    """Handles effects config (Buttons for effects)"""
    errors: dict = {}

    if user_input is not None:
      self._config_data.update(user_input)
      title = self._config_data[CONF_NAME]
      return await self.async_step_colors()

    effect_fields = {
      vol.Optional("ir_button_effect_flash"): selector({"entity": {"filter": self._entity_filter}}),
      vol.Optional("ir_button_effect_smooth"): selector({"entity": {"filter": self._entity_filter}}),
    }

    return self.async_show_form(
      step_id="effects",
      data_schema=vol.Schema(effect_fields),
      errors=errors
    )

  async def async_step_color_temp(self, user_input=None) -> FlowResult:
    """Step 2 (color_temperature mode): Map warm/natural/cool white IR buttons."""
    errors: dict = {}

    if user_input is not None:
      if _has_ct_button(user_input):
        self._config_data.update(user_input)
        title = self._config_data[CONF_NAME]
        return self.async_create_entry(title=title, data=self._config_data)
      errors["base"] = "ct_button_required"

    fields = _color_temp_fields(self._entity_filter, self._config_data.get("color_temp_levels", 10))

    return self.async_show_form(
      step_id="color_temp",
      data_schema=self.add_suggested_values_to_schema(
        vol.Schema(fields),
        user_input or {}
      ),
      errors=errors
    )

  async def async_step_colors(self, user_input=None) -> FlowResult:
    """Step 3: Color Mapping (13 buttons)"""
    errors: dict = {}

    if user_input is not None:
      self._config_data.update(user_input)

      title = self._config_data[CONF_NAME]
      return self.async_create_entry(title=title, data=self._config_data)

    mandatory_colors = ["White", "Red", "Green", "Blue"]
    all_colors = [
      "White", "Red", "Green", "Blue", "Orange",
      "Yellow", "Chartreuse", "Spring", "Cyan", "Azure",
      "Violet", "Magenta", "Rose"
    ]
    color_fields = {}
    for color in all_colors:
      field_id = f"color_{color.lower()}"
      selector_config = selector({"entity": {"filter": self._entity_filter}})
      if color in mandatory_colors:
        color_fields[vol.Required(field_id)] = selector_config
      else:
        color_fields[vol.Optional(field_id)] = selector_config

    return self.async_show_form(
      step_id="colors",
      data_schema=vol.Schema(color_fields),
      description_placeholders={
        "Guide": "Use color wheel",
        "color_wheel_url": "https://en.wikipedia.org/wiki/Color_wheel#/media/File:RGB_color_wheel_with_hue_and_hex.svg"
      },
      errors=errors
    )

  @staticmethod
  @callback
  def async_get_options_flow(config_entry):
    return IrLightOptionsFlowHandler(config_entry)

class IrLightOptionsFlowHandler(config_entries.OptionsFlow):

  def __init__(self, config_entry):
    super().__init__()
    self._config_entry = config_entry
    self._config_data = dict(config_entry.data)
    self._entity_filter = {"domain": ["button", "scene", "script"]}

  async def async_step_init(self, user_input=None):
    if user_input is not None:
      self._config_data.update(user_input)
      # A cleared optional field is left out of the input: forget it
      for key in MODE_BUTTON_KEYS:
        if user_input.get(key) in [None, "", "None"]:
          self._config_data.pop(key, None)
      if self._config_data.get("light_mode") == LIGHT_MODE_COLOR_TEMP:
        return await self.async_step_color_temp()
      return await self.async_step_effects()

    fields = {
      vol.Required("light_mode", default=self._config_data.get("light_mode", LIGHT_MODE_RGB)): LIGHT_MODE_SELECTOR,
      vol.Required("brightness_levels", default=self._config_data.get("brightness_levels")): vol.All(vol.Coerce(int), vol.Range(min=2, max=20)),
      vol.Required("ir_button_on", default=self._config_data.get("ir_button_on")): selector({"entity": {"filter": self._entity_filter}}),
      vol.Required("ir_button_off", default=self._config_data.get("ir_button_off")): selector({"entity": {"filter": self._entity_filter}}),
      vol.Required("ir_button_bright_up", default=self._config_data.get("ir_button_bright_up")): selector({"entity": {"filter": self._entity_filter}}),
      vol.Required("ir_button_bright_down", default=self._config_data.get("ir_button_bright_down")): selector({"entity": {"filter": self._entity_filter}}),
      vol.Optional("sync_on_unknown", default=self._config_data.get("sync_on_unknown", False)): selector({"boolean": {}}),
      vol.Optional("resync_days", default=self._config_data.get("resync_days", 0)): vol.All(vol.Coerce(int), vol.Range(min=0, max=90)),
      **_mode_fields(self._entity_filter),
    }
    return self.async_show_form(
      step_id="init",
      data_schema=self.add_suggested_values_to_schema(vol.Schema(fields), self._config_data)
    )

  async def async_step_effects(self, user_input=None):
    if user_input is not None:
      self._config_data.update(user_input)
      for key in ["ir_button_effect_flash", "ir_button_effect_smooth"]:
        if key not in user_input or user_input[key] in [None, "", "None"]:
          self._config_data.pop(key, None)

      return await self.async_step_colors()

    effect_fields  = {}
    for effect_key in ["ir_button_effect_flash", "ir_button_effect_smooth"]:
      effect_fields[vol.Optional(effect_key)] = selector({"entity": {"filter": self._entity_filter}})

    return self.async_show_form(
      step_id="effects",
      data_schema=self.add_suggested_values_to_schema(
        vol.Schema(effect_fields),
        self._config_data
      )
    )

  async def async_step_color_temp(self, user_input=None):
    errors: dict = {}

    if user_input is not None:
      if _has_ct_button(user_input):
        self._config_data.update(user_input)

        for key in CT_BUTTON_KEYS + CT_STEP_KEYS:
          if key not in user_input or user_input[key] in [None, "", "None"]:
            self._config_data.pop(key, None)

        # Drop settings that belong to the RGB mode only
        for key in EFFECT_KEYS + COLOR_KEYS:
          self._config_data.pop(key, None)

        self.hass.config_entries.async_update_entry(
          self._config_entry, data=self._config_data
        )
        return self.async_create_entry(title="", data={})
      errors["base"] = "ct_button_required"

    fields = _color_temp_fields(self._entity_filter, self._config_data.get("color_temp_levels", 10))

    return self.async_show_form(
      step_id="color_temp",
      data_schema=self.add_suggested_values_to_schema(
        vol.Schema(fields),
        user_input or self._config_data
      ),
      errors=errors
    )

  async def async_step_colors(self, user_input=None):
    if user_input is not None:
      self._config_data.update(user_input)

      for key in COLOR_KEYS:
        if key not in user_input or user_input[key] in [None, "", "None"]:
          self._config_data.pop(key, None)

      # Drop settings that belong to the color temperature mode only
      for key in CT_BUTTON_KEYS + CT_STEP_KEYS + ["color_temp_levels"]:
        self._config_data.pop(key, None)

      self.hass.config_entries.async_update_entry(
        self._config_entry, data=self._config_data
      )

      return self.async_create_entry(title="", data={})

    all_colors = [
      "White", "Red", "Green", "Blue", "Orange",
      "Yellow", "Chartreuse", "Spring", "Cyan", "Azure",
      "Violet", "Magenta", "Rose"
    ]
    
    mandatory = ["White", "Red", "Green", "Blue"]

    color_fields = {}
    for color in all_colors:
      field_id = f"color_{color.lower()}"
      if color in mandatory:
        color_fields[vol.Required(field_id)] = selector({"entity": {"filter": self._entity_filter}})
      else:
        color_fields[vol.Optional(field_id)] = selector({"entity": {"filter": self._entity_filter}})

    return self.async_show_form(
      step_id="colors", 
      data_schema=self.add_suggested_values_to_schema(
        vol.Schema(color_fields),
        self._config_data
      )
    )