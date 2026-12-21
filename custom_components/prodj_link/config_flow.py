"""Set up Pro DJ Link from the Home Assistant UI."""

from ipaddress import IPv4Address
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_HOST

from .const import DOMAIN
from .metadata import interface


class ProDjLinkConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Allow one Pro DJ Link entry per Home Assistant instance."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Only join the network when the user selects an XDJ-XZ."""
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        return await self._configure(user_input)

    async def async_step_reconfigure(self, user_input=None):
        """Switch modes without replacing the existing configuration entry."""
        return await self._configure(user_input, self._get_reconfigure_entry())

    async def _configure(self, user_input, entry=None):
        errors = {}
        if user_input is not None:
            host = user_input.get(CONF_HOST, "").strip()
            if host:
                try:
                    address = IPv4Address(host)
                    if address.is_loopback or address.is_multicast or address.is_unspecified:
                        raise ValueError
                    await self.hass.async_add_executor_job(interface, host)
                except (ValueError, OSError):
                    errors[CONF_HOST] = "invalid_host"
            if not errors:
                data = {CONF_HOST: host} if host else {}
                if entry:
                    return self.async_update_reload_and_abort(entry, data=data)
                return self.async_create_entry(title="Pro DJ Link", data=data)

        schema = vol.Schema({vol.Optional(CONF_HOST): str})
        return self.async_show_form(
            step_id="reconfigure" if entry else "user",
            data_schema=self.add_suggested_values_to_schema(schema, entry.data if entry else {}),
            errors=errors,
        )
