"""Calibrate button for IR Light"""
from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

DOMAIN = "ir_light"


async def async_setup_entry(
  hass: HomeAssistant,
  config_entry: ConfigEntry,
  async_add_entities: AddEntitiesCallback,
) -> None:
  """Creates the calibrate button of an IR light."""
  name = hass.data[DOMAIN][config_entry.entry_id].get(CONF_NAME)
  async_add_entities([IrLightCalibrateButton(name, config_entry.entry_id)])


class IrLightCalibrateButton(ButtonEntity):
  """Re-syncs the lamp with the state Home Assistant shows"""

  _attr_entity_category = EntityCategory.CONFIG
  _attr_icon = "mdi:sync"

  def __init__(self, name: str, entry_id: str):
    self._entry_id = entry_id
    self._attr_name = f"{name} Calibrate"
    self._attr_unique_id = f"{DOMAIN}_{name.lower().replace(' ', '_')}_calibrate"

  async def async_press(self) -> None:
    await self.hass.data[f"{DOMAIN}_lights"][self._entry_id].async_calibrate()
