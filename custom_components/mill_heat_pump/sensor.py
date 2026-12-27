from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfTemperature
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er

from . import DOMAIN, MillEntity

TEMPS = {
    "TemSen": "Room temperature",
    "EnvTem": "Alternative indoor temperature",
    "TemsSenOut": "Outdoor temperature",
}
MAIN = {
    "brand": "Module brand (raw)",
    "country": "Module country (raw)",
    "lat": "Module latitude (raw)",
    "lon": "Module longitude (raw)",
    "mode": "Module mode (raw)",
    "model": "Module model (raw)",
    "rssi": "Wi-Fi RSSI",
    "time": "Module time (raw)",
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
    entities.extend(HalfDegree(c, key) for key in ("TemSen", "EnvTem") if key in c.data)
    entities.append(Changes(c, "changes", "Changed fields since setup"))
    async_add_entities(entities)
    registry = er.async_get(hass)
    pending = set(c.discovered)

    @callback
    def discover():
        new = c.changed - c.discovered
        if new:
            c.discovered.update(new)
            c.store.async_delay_save(lambda: sorted(c.discovered), 1)
            pending.update(new)
        if not c.auto_enable or entry.pref_disable_new_entities:
            return
        for key in tuple(pending):
            uid = f"{c.pump.mac}_raw_{key}"
            entity_id = registry.async_get_entity_id("sensor", DOMAIN, uid)
            if not entity_id:
                continue
            item = registry.async_get(entity_id)
            if (
                item
                and item.config_entry_id == entry.entry_id
                and item.disabled_by is er.RegistryEntryDisabler.INTEGRATION
            ):
                registry.async_update_entity(entity_id, disabled_by=None)
            pending.discard(key)

    entry.async_on_unload(c.async_add_listener(discover))


class Reading(MillEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    @property
    def native_value(self):
        v = self.coordinator.data.get(self.key)
        return v - 40 if isinstance(v, (int, float)) else None


class HalfDegree(Reading):
    """Experimental interpretation of the shared DFPoint fraction."""

    _attr_suggested_display_precision = 1

    def __init__(self, c, field):
        super().__init__(c, "half_" + field, field + " half degree estimate")
        self.field = field

    @property
    def native_value(self):
        data = self.coordinator.data
        raw = data.get(self.field)
        point = data.get("DFPoint")
        if type(raw) is not int or type(point) is not int or point not in (0, 2):
            return None
        return raw - 40 + point / 4


class Raw(MillEntity, SensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, c, key, name):
        super().__init__(c, "raw_" + key, name)
        self.field = key
        self._attr_entity_registry_enabled_default = key in MAIN
        if key == "rssi":
            self._attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
            self._attr_native_unit_of_measurement = "dBm"
            self._attr_state_class = SensorStateClass.MEASUREMENT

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
        return {
            "fields": sorted(self.coordinator.changed),
            "discovered_fields": sorted(
                self.coordinator.discovered | self.coordinator.changed
            ),
        }
