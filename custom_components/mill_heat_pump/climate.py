from homeassistant.components.climate import (
    ClimateEntity,
    HVACMode,
)
from homeassistant.components.climate import ClimateEntityFeature as F
from homeassistant.const import UnitOfTemperature
from homeassistant.exceptions import HomeAssistantError

from . import MillEntity

MODES = [HVACMode.AUTO, HVACMode.COOL, HVACMode.DRY, HVACMode.FAN_ONLY, HVACMode.HEAT]
FANS = ["auto", "low", "medium low", "medium", "medium high", "high"]
VERTICAL = "default full_swing fixed_upper fixed_upper_middle fixed_middle fixed_lower_middle fixed_lower swing_upper swing_upper_middle swing_middle swing_lower_middle swing_lower".split()
HORIZONTAL = "default full_swing left left_center center right_center right".split()
PRESETS = {"eco": "SvSt", "away": "StHt", "boost": "Tur", "sleep": "SwhSlp"}


async def async_setup_entry(hass, entry, async_add_entities):
    c = entry.runtime_data
    if c.controls:
        async_add_entities([Climate(c, "climate", None)])


class Climate(MillEntity, ClimateEntity):
    _attr_hvac_modes = [*MODES, HVACMode.OFF]
    _attr_fan_modes = FANS
    _attr_swing_modes = VERTICAL
    _attr_swing_horizontal_modes = HORIZONTAL
    _attr_preset_modes = ["none", *PRESETS]
    _attr_supported_features = (
        F.TARGET_TEMPERATURE
        | F.FAN_MODE
        | F.SWING_MODE
        | F.SWING_HORIZONTAL_MODE
        | F.PRESET_MODE
        | F.TURN_ON
        | F.TURN_OFF
    )
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_target_temperature_step = 1
    _attr_min_temp = 16
    _attr_max_temp = 30

    def choice(self, key, items):
        n = self.coordinator.data.get(key)
        return items[n] if isinstance(n, int) and 0 <= n < len(items) else None

    @property
    def hvac_mode(self):
        return (
            self.choice("Mod", MODES)
            if self.coordinator.data.get("Pow")
            else HVACMode.OFF
        )

    @property
    def fan_mode(self):
        return self.choice("WdSpd", FANS)

    @property
    def swing_mode(self):
        return self.choice("SwUpDn", VERTICAL)

    @property
    def swing_horizontal_mode(self):
        return self.choice("SwingLfRig", HORIZONTAL)

    @property
    def preset_mode(self):
        return next(
            (p for p, k in PRESETS.items() if self.coordinator.data.get(k)), "none"
        )

    @property
    def current_temperature(self):
        v = self.coordinator.data.get("TemSen")
        return v - 40 if isinstance(v, int) else None

    @property
    def target_temperature(self):
        return (
            8
            if self.coordinator.data.get("StHt")
            else self.coordinator.data.get("SetTem")
        )

    async def async_turn_on(self):
        await self.coordinator.send({"Pow": 1})

    async def async_turn_off(self):
        await self.coordinator.send({"Pow": 0})

    async def async_set_hvac_mode(self, hvac_mode):
        if hvac_mode == HVACMode.OFF:
            return await self.async_turn_off()
        await self.coordinator.send({"Pow": 1, "Mod": MODES.index(hvac_mode)})

    async def async_set_temperature(self, **kwargs):
        temp = kwargs["temperature"]
        if int(temp) != temp or not 16 <= temp <= 30:
            raise HomeAssistantError("Choose 16–30 °C or Away for 8 °C")
        cmd = {"SetTem": int(temp), "TemUn": 0, "TemRec": 0, "StHt": 0}
        if "hvac_mode" in kwargs:
            mode = kwargs["hvac_mode"]
            cmd["Pow"] = int(mode != HVACMode.OFF)
            if cmd["Pow"]:
                cmd["Mod"] = MODES.index(mode)
        await self.coordinator.send(cmd)

    async def async_set_fan_mode(self, fan_mode):
        await self.coordinator.send(
            {"WdSpd": FANS.index(fan_mode), "Tur": 0, "Quiet": 0}
        )

    async def async_set_swing_mode(self, swing_mode):
        await self.coordinator.send({"SwUpDn": VERTICAL.index(swing_mode)})

    async def async_set_swing_horizontal_mode(self, swing_horizontal_mode):
        await self.coordinator.send(
            {"SwingLfRig": HORIZONTAL.index(swing_horizontal_mode)}
        )

    async def async_set_preset_mode(self, preset_mode):
        cmd = {k: 0 for k in [*PRESETS.values(), "SlpMod"]}
        if preset_mode != "none":
            cmd[PRESETS[preset_mode]] = 1
            if preset_mode == "away":
                cmd["Mod"] = 4
            elif preset_mode == "eco" and self.coordinator.data["Mod"] != 1:
                raise HomeAssistantError("Eco requires cooling")
            elif preset_mode == "sleep":
                cmd["SlpMod"] = 1
            elif preset_mode == "boost":
                cmd["Quiet"] = 0
        await self.coordinator.send(cmd)
