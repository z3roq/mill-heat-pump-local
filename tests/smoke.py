import asyncio
import tempfile
from unittest.mock import patch

from custom_components.mill_heat_pump.fields import FIELDS
from custom_components.mill_heat_pump.protocol import LIMITS, Pump
from homeassistant import config as ha_config
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component


async def run(path):
    hass = HomeAssistant(path)
    await ha_config.async_process_ha_core_config(hass, {})
    await async_setup_component(hass, "homeassistant", {})
    await hass.async_start()
    data = dict.fromkeys(FIELDS, 0)
    data.update(
        TemSen=60, EnvTem=63, TemsSenOut=38, Mod=4, SetTem=22, Pow=1, hid="test"
    )

    async def connect(p):
        p.mac = "112233445566"
        p.key = b"test"

    async def read(p, cols):
        return {k: data[k] for k in cols}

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
        hass.config_entries.async_update_entry(entry, options={"controls": True})
        await hass.async_block_till_done()
        climate = hass.states.async_all("climate")[0]
        assert climate.state == "heat"
        await hass.services.async_call(
            "climate",
            "set_temperature",
            {"entity_id": climate.entity_id, "temperature": 23},
            blocking=True,
        )
        assert data["SetTem"] == 23
        assert len(hass.states.async_all("switch")) == 5
        assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_stop()


with tempfile.TemporaryDirectory() as path:
    asyncio.run(run(path))
