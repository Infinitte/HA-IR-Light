"""Lamp mode (static / motion day / motion night) for IR Light"""
from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

DOMAIN = "ir_light"
MODES = ("static", "motion_day", "motion_night")


async def async_setup_entry(
  hass: HomeAssistant,
  config_entry: ConfigEntry,
  async_add_entities: AddEntitiesCallback,
) -> None:
  """Creates the mode select of a lamp with mode buttons."""
  data = hass.data[DOMAIN][config_entry.entry_id]
  buttons = {mode: data[f"mode_button_{mode}"] for mode in MODES if data.get(f"mode_button_{mode}")}
  if buttons:
    async_add_entities([IrLightModeSelect(data.get(CONF_NAME), config_entry.entry_id, buttons)])


class IrLightModeSelect(SelectEntity, RestoreEntity):
  """Mode of the lamp. The lamp itself acts on motion and ambient light"""

  _attr_translation_key = "mode"
  _attr_icon = "mdi:motion-sensor"

  def __init__(self, name: str, entry_id: str, buttons: dict):
    self._entry_id = entry_id
    self._buttons = buttons
    self._attr_name = f"{name} Mode"
    self._attr_unique_id = f"{DOMAIN}_{name.lower().replace(' ', '_')}_mode"
    self._attr_options = list(buttons)
    self._attr_current_option = None

  async def async_added_to_hass(self) -> None:
    """Restores the last mode sent. IR gives no feedback to read it from"""
    await super().async_added_to_hass()
    last_state = await self.async_get_last_state()
    if last_state is not None and last_state.state in self._attr_options:
      self._attr_current_option = last_state.state

  async def async_select_option(self, option: str) -> None:
    light = self.hass.data[f"{DOMAIN}_lights"][self._entry_id]
    await light.async_press_mode(self._buttons[option])
    self._attr_current_option = option
    self.async_write_ha_state()
