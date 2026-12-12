from homeassistant.components.switch import SwitchEntity

from . import MillEntity
from .protocol import SWITCHES

NAMES = {
    "Lig": "Panel light",
    "Air": "Fresh air",
    "Health": "Health",
    "Blo": "X-Fan",
    "Quiet": "Quiet mode",
    "Buzzer_ON_OFF": "Beeps",
    "LigSen": "Automatic display lighting",
    "UvcControl": "UV-C",
    "AntiDirectBlow": "Avoid direct airflow",
    "ChildLock": "Child lock",
    "AutoClean": "Self cleaning",
}


async def async_setup_entry(hass, entry, async_add_entities):
    c = entry.runtime_data
    if c.controls:
        async_add_entities(Toggle(c, k, n) for k, n in NAMES.items() if k in c.data)


class Toggle(MillEntity, SwitchEntity):
    def __init__(self, c, key, name):
        super().__init__(c, key, name)
        self._attr_entity_registry_enabled_default = key in {
            "Lig",
            "Air",
            "Health",
            "Blo",
            "Quiet",
        }

    @property
    def is_on(self):
        v = self.coordinator.data.get(self.key)
        return None if v is None else bool(v) if SWITCHES[self.key] else not v

    async def async_turn_on(self, **kwargs):
        cmd = {self.key: SWITCHES[self.key]}
        if self.key == "Quiet":
            cmd["Tur"] = 0
        await self.coordinator.send(cmd)

    async def async_turn_off(self, **kwargs):
        await self.coordinator.send({self.key: int(not SWITCHES[self.key])})
