"""Pro DJ Link integration for Home Assistant."""

from contextlib import AsyncExitStack

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady

from .receiver import listen

PLATFORMS = [Platform.MEDIA_PLAYER]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Share one passive listener across both players."""
    stack = AsyncExitStack()
    try:
        entry.runtime_data = await stack.enter_async_context(listen())
    except OSError as err:
        raise ConfigEntryNotReady(f"Cannot bind Pro DJ Link UDP sockets: {err}") from err
    entry.async_on_unload(stack.aclose)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Remove the players before Home Assistant closes the listener."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
