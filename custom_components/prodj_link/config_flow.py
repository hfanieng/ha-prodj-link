"""Set up Pro DJ Link from the Home Assistant UI."""

from typing import Any

from homeassistant import config_entries

from .const import DOMAIN


class ProDjLinkConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Allow one Pro DJ Link entry per Home Assistant instance."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Confirm creation of the development entry."""
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        if user_input is not None:
            return self.async_create_entry(title="Pro DJ Link", data={})

        return self.async_show_form(step_id="user")
