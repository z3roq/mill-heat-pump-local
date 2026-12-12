"""Mill Heat Pump Local."""

import logging
from datetime import timedelta
from time import monotonic

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
    UpdateFailed,
)

from .protocol import Pump

DOMAIN = "mill_heat_pump"
PLATFORMS = ["climate", "sensor", "switch", "select", "number"]


class Coordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        super().__init__(
            hass,
            logging.getLogger(__name__),
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(seconds=15),
        )
        self.pump = Pump(entry.data["host"], entry.unique_id)
        self.last_full = None
        self.changed = set()
        self.discovered = set()
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self.auto_enable = entry.options.get("auto_enable", True)
        self.controls = entry.options.get("controls", entry.data["controls"])

    async def _async_update_data(self):
        full = self.last_full is None or monotonic() - self.last_full >= 58
        try:
            data = await self.pump.poll(full)
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
            raise UpdateFailed("Cannot read Mill heat pump") from exc
        if full:
            self.last_full = monotonic()
        if self.data:
            self.changed.update(
                k for k in data if k in self.data and data[k] != self.data[k]
            )
        return data

    async def send(self, changes):
        if not self.controls:
            raise HomeAssistantError("Enable controls in integration options")
        try:
            await self.pump.write(changes)
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
            raise HomeAssistantError(
                "Pump did not confirm the requested settings"
            ) from exc
        finally:
            self.last_full = None
            self.changed.update(
                k
                for k, v in self.pump.snapshot.items()
                if k in self.data and self.data[k] != v
            )
            self.async_set_updated_data(self.pump.snapshot)
            await self.async_request_refresh()


class MillEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, c, key, name):
        super().__init__(c)
        self.key = key
        mac = c.pump.mac
        self._attr_unique_id = f"{mac}_{key}"
        self._attr_name = name
        self._attr_device_info = {
            "identifiers": {(DOMAIN, mac)},
            "name": "Mill Heat Pump " + mac[-4:],
            "manufacturer": "Mill",
            "model": "Compact Pro WiFi MHP7400",
            "sw_version": c.data.get("hid"),
        }


async def async_setup_entry(hass, entry):
    c = entry.runtime_data = Coordinator(hass, entry)
    c.discovered.update(await c.store.async_load() or [])
    await c.async_config_entry_first_refresh()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_reload))
    return True


async def _reload(hass, entry):
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass, entry):
    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_remove()
