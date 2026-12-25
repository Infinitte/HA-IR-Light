"""Main component for IR Light"""
import homeassistant.helpers.config_validation as cv

DOMAIN = "ir_light"
PLATFORMS = ["light", "button", "select"]

CONFIG_SCHEMA = cv.config_entry_only_config_schema("ir_light")

async def async_setup(hass, config):
  """Component configuration"""
  return True

async def async_setup_entry(hass, entry):
  """Configures component from config entry."""
  hass.data.setdefault(DOMAIN, {})[entry.entry_id] = entry.data
  entry.async_on_unload(entry.add_update_listener(update_listener))

  await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

  return True

async def async_unload_entry(hass, entry):
  """Unload config entry"""

  unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

  if unload_ok:
    hass.data[DOMAIN].pop(entry.entry_id)
    hass.data.get(f"{DOMAIN}_lights", {}).pop(entry.entry_id, None)

  return unload_ok

async def update_listener(hass, entry):
  await hass.config_entries.async_reload(entry.entry_id)