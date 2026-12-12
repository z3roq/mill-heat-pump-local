from homeassistant.components.select import SelectEntity
from homeassistant.exceptions import HomeAssistantError

from . import MillEntity

OPTIONS = {
    "AssHt": ("Auxiliary heat", {0: "off", 1: "on", 2: "auto"}),
    "SwhSlp": ("Sleep program", {0: "off", 1: "normal", 2: "advanced", 3: "custom"}),
    "Dmod": ("Humidity mode", {15: "off", 0: "target", 1: "continuous", 2: "smart"}),
}


async def async_setup_entry(hass, entry, async_add_entities):
    c = entry.runtime_data
    if c.controls:
        async_add_entities(
            Setting(c, k, n) for k, (n, _) in OPTIONS.items() if k in c.data
        )


class Setting(MillEntity, SelectEntity):
    _attr_entity_registry_enabled_default = False

    def __init__(self, c, key, name):
        super().__init__(c, key, name)
        self.values = OPTIONS[key][1]
        self._attr_options = list(self.values.values())

    @property
    def current_option(self):
        return self.values.get(self.coordinator.data.get(self.key))

    async def async_select_option(self, option):
        v = next(i for i, s in self.values.items() if s == option)
        cmd = {self.key: v}
        if self.key == "SwhSlp":
            cmd["SlpMod"] = int(bool(v))
        if self.key == "Dmod":
            mode = self.coordinator.data.get("Mod")
            if mode not in (1, 2) or (v == 1 and mode != 2) or (v == 2 and mode != 1):
                raise HomeAssistantError("Check cooling or dry mode")
            cmd["Dwet"] = 0 if v == 15 else 5 if mode == 1 else 3
        await self.coordinator.send(cmd)
