async def async_get_config_entry_diagnostics(hass, entry):
    c = entry.runtime_data
    return {
        "properties": {
            k: v for k, v in c.data.items() if k not in {"bc", "name", "host"}
        },
        "changed": sorted(c.changed),
        "controls": c.controls,
        "auto_enable": c.auto_enable,
        "discovered": sorted(c.discovered),
    }
