import asyncio
import tempfile
from unittest.mock import patch

from custom_components.mill_heat_pump.fields import FIELDS
from custom_components.mill_heat_pump.protocol import LIMITS, Pump
from homeassistant import bootstrap, loader
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er


async def run(path):
    hass = HomeAssistant(path)
    loader.async_setup(hass)
    assert await bootstrap.async_from_config_dict(
        {
            "homeassistant": {
                "time_zone": "UTC",
                "latitude": 0,
                "longitude": 0,
                "elevation": 0,
                "unit_system": "metric",
            }
        },
        hass,
    )
    await hass.async_start()
    data = dict.fromkeys(FIELDS, 0)
    data.update(
        TemSen=60, EnvTem=63, TemsSenOut=38, Mod=4, SetTem=22, Pow=1, hid="test"
    )

    data.update(mode=0, rssi=-55, time="2026-01-01 10:00:00")

    async def connect(p):
        p.mac = "112233445566"
        p.key = b"test"

    async def read(p, cols):
        if "TemSen" in cols or "DFPoint" in cols:
            assert {"TemSen", "EnvTem", "DFPoint"} <= set(cols)
        return {k: data[k] for k in cols if k in data}

    async def write(p, changes):
        assert all(v in LIMITS[k] for k, v in changes.items())
        data.update(changes)

    with (
        patch.object(Pump, "connect", connect),
        patch.object(Pump, "read", read),
        patch.object(Pump, "write", write),
    ):
        flow = hass.config_entries.flow
        r = await flow.async_init(
            "mill_heat_pump",
            context={"source": SOURCE_USER},
            data={"host": "192.168.1.50", "controls": False},
        )
        await hass.async_block_till_done()
        assert r["type"] == "create_entry", r
        entry = r["result"]
        assert not hass.states.async_all("climate")
        assert any(s.state == "-2" for s in hass.states.async_all("sensor")), (
            hass.states.async_all("sensor")
        )
        registry = er.async_get(hass)

        def raw(key):
            return registry.async_get_entity_id(
                "sensor", "mill_heat_pump", "112233445566_raw_" + key
            )

        for key in "brand country lat lon mode model rssi time".split():
            assert key not in LIMITS
            assert hass.states.get(raw(key)).state == str(data[key])
        assert hass.states.get(raw("rssi")).attributes["unit_of_measurement"] == "dBm"
        data["mode"] = 1
        await entry.runtime_data.async_refresh()
        assert hass.states.get(raw("mode")).state == "1"
        assert entry.runtime_data.data["Mod"] == 4

        def half(key):
            uid = "112233445566_half_" + key
            return hass.states.get(
                registry.async_get_entity_id("sensor", "mill_heat_pump", uid)
            ).state

        assert float(half("TemSen")) == 20 and float(half("EnvTem")) == 23
        data["DFPoint"] = 2
        await entry.runtime_data.async_refresh()
        assert float(half("TemSen")) == 20.5 and float(half("EnvTem")) == 23.5
        assert entry.runtime_data.data["TemSen"] == 60
        del data["DFPoint"]
        await entry.runtime_data.async_refresh()
        assert half("TemSen") == half("EnvTem") == "unknown"
        data["DFPoint"] = 1
        await entry.runtime_data.async_refresh()
        assert half("TemSen") == half("EnvTem") == "unknown"
        data["DFPoint"] = 0
        target = raw("TemSen")
        other = raw("EnvTem")
        assert (
            registry.async_get(target).disabled_by
            == er.RegistryEntryDisabler.INTEGRATION
        )
        registry.async_update_entity(other, disabled_by=er.RegistryEntryDisabler.USER)
        data.update(TemSen=61, EnvTem=64)
        await entry.runtime_data.async_refresh()
        assert registry.async_get(target).disabled_by is None
        assert registry.async_get(other).disabled_by == er.RegistryEntryDisabler.USER
        assert registry.async_get(raw("ElcP")).disabled_by is not None
        await asyncio.sleep(1.5)
        hass.config_entries.async_update_entry(
            entry, options={"controls": True, "auto_enable": False}
        )
        await hass.async_block_till_done()
        assert "TemSen" in entry.runtime_data.discovered
        assert hass.states.get(target).state == "61"
        data["ElcP"] = 5
        await entry.runtime_data.async_refresh()
        assert registry.async_get(raw("ElcP")).disabled_by is not None
        climate = hass.states.async_all("climate")[0]
        assert climate.state == "heat"
        await hass.services.async_call(
            "climate",
            "set_temperature",
            {"entity_id": climate.entity_id, "temperature": 23},
            blocking=True,
        )
        assert data["SetTem"] == 23
        assert "SetTem" in entry.runtime_data.changed
        await hass.services.async_call(
            "climate",
            "set_swing_horizontal_mode",
            {"entity_id": climate.entity_id, "swing_horizontal_mode": "right"},
            blocking=True,
        )
        assert data["SwingLfRig"] == 6
        await hass.services.async_call(
            "climate",
            "set_preset_mode",
            {"entity_id": climate.entity_id, "preset_mode": "sleep"},
            blocking=True,
        )
        assert data["SwhSlp"] == 1 and data["SlpMod"] == 1
        assert len(hass.states.async_all("switch")) == 5
        assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_stop()


with tempfile.TemporaryDirectory() as path:
    asyncio.run(run(path))
