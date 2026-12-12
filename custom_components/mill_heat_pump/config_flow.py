from ipaddress import IPv4Address

import voluptuous as vol
from homeassistant import config_entries

from . import DOMAIN
from .protocol import FAST, Pump


class Flow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                addr = IPv4Address(user_input["host"].strip())
                if (
                    not addr.is_private
                    or addr.is_loopback
                    or addr.is_unspecified
                    or addr.is_reserved
                ):
                    raise ValueError
                p = Pump(str(addr))
                await p.connect()
                if (
                    not {"TemSen", "Mod", "SetTem", "WdSpd"}
                    <= (await p.read(FAST)).keys()
                ):
                    raise ValueError
            except (OSError, ValueError, TypeError, KeyError, AttributeError):
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(p.mac)
                self._abort_if_unique_id_configured(updates={"host": p.host})
                return self.async_create_entry(
                    title="Mill Heat Pump " + p.mac[-4:],
                    data={**user_input, "host": p.host},
                )
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required("host"): str,
                    vol.Required("controls", default=False): bool,
                }
            ),
            errors=errors,
        )

    @staticmethod
    def async_get_options_flow(config_entry):
        return Options()


class Options(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        entry = self.config_entry
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        "controls",
                        default=entry.options.get("controls", entry.data["controls"]),
                    ): bool,
                    vol.Required(
                        "auto_enable", default=entry.options.get("auto_enable", True)
                    ): bool,
                }
            ),
        )
