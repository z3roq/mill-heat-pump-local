from homeassistant.components.number import NumberEntity
from homeassistant.exceptions import HomeAssistantError

from . import MillEntity


async def async_setup_entry(hass, entry, async_add_entities):
    c = entry.runtime_data
    if c.controls and "Dwet" in c.data:
        async_add_entities([Humidity(c, "Dwet", "Target humidity")])


class Humidity(MillEntity, NumberEntity):
    _attr_entity_registry_enabled_default = False
    _attr_native_unit_of_measurement = "%"
    _attr_native_step = 5

    @property
    def native_min_value(self):
        return 40 if self.coordinator.data.get("Mod") == 1 else 30

    @property
    def native_max_value(self):
        return self.native_min_value + 40

    @property
    def native_value(self):
        v = self.coordinator.data.get("Dwet")
        return 15 + 5 * v if v and self.coordinator.data.get("Dmod") == 0 else None

    async def async_set_native_value(self, value):
        if (
            self.coordinator.data.get("Mod") not in (1, 2)
            or value % 5
            or not self.native_min_value <= value <= self.native_max_value
        ):
            raise HomeAssistantError("Check mode and humidity range")
        await self.coordinator.send({"Dmod": 0, "Dwet": int((value - 15) / 5)})
