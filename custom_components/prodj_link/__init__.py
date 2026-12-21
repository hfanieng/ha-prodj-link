"""Pro DJ Link integration for Home Assistant."""

from contextlib import AsyncExitStack
from datetime import timedelta
from time import monotonic

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.event import async_track_time_interval

from .entity import publish
from .metadata import announce, interface, resolve
from .receiver import listen

PLATFORMS = [Platform.MEDIA_PLAYER, Platform.SENSOR, Platform.BINARY_SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Share one listener across both players."""
    stack = AsyncExitStack()
    try:
        host = entry.data.get(CONF_HOST)
        if host:
            local, mac = await hass.async_add_executor_job(interface, host)
            receiver = await stack.enter_async_context(listen(host, local))
        else:
            receiver = await stack.enter_async_context(listen())
    except (OSError, ValueError) as err:
        raise ConfigEntryNotReady(f"Cannot start Pro DJ Link: {err}") from err
    entry.runtime_data = receiver
    if host:
        entry.async_create_background_task(hass, announce(receiver, local, mac), "prodj announce")
        entry.async_create_background_task(hass, resolve(receiver, local), "prodj metadata")
    entry.async_on_unload(stack.aclose)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    @callback
    def refresh(_now):
        receiver.expire(monotonic())
        publish(hass, entry)

    entry.async_on_unload(async_track_time_interval(hass, refresh, timedelta(seconds=1)))
    refresh(None)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Remove the players before Home Assistant closes the listener."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
