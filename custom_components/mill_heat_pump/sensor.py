from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfTemperature

from . import MillEntity

TEMPS = {
    "TemSen": "Room temperature",
    "EnvTem": "Alternative indoor temperature",
    "TemsSenOut": "Outdoor temperature",
}
MAIN = {
    "Defrost": "Defrost (raw)",
    "AllErr": "Error status",
    "FaultDisplay": "Fault display",
    "CommErr": "Communication error",
    "CpsTem": "CpsTem (raw)",
    "DFPoint": "DFPoint (raw)",
}


async def async_setup_entry(hass, entry, async_add_entities):
    c = entry.runtime_data
    entities = [Reading(c, k, n) for k, n in TEMPS.items() if k in c.data]
    entities.extend(
        Raw(c, k, MAIN.get(k, "Raw " + k))
        for k in c.data
        if k not in {"bc", "host", "name"}
    )
    entities.append(Changes(c, "changes", "Changed fields since setup"))
    async_add_entities(entities)


class Reading(MillEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    @property
    def native_value(self):
        v = self.coordinator.data.get(self.key)
        return v - 40 if isinstance(v, (int, float)) else None


class Raw(MillEntity, SensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, c, key, name):
        super().__init__(c, "raw_" + key, name)
        self.field = key
        self._attr_entity_registry_enabled_default = key in MAIN

    @property
    def native_value(self):
        return self.coordinator.data.get(self.field)


class Changes(MillEntity, SensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self):
        return len(self.coordinator.changed)

    @property
    def extra_state_attributes(self):
        return {"fields": sorted(self.coordinator.changed)}
