"""Read-only Pro DJ Link decks."""

from datetime import datetime, timedelta
from time import monotonic

from homeassistant.components.media_player import (
    MediaPlayerEntity,
    MediaPlayerState,
    MediaType,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_interval

from .const import DOMAIN
from .receiver import Deck


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Sample both decks together, even when all packets stop."""
    receiver = entry.runtime_data
    # Both logical decks belong to one controller, even before its first packet.
    controller = DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name="Pioneer DJ XDJ-XZ",
        manufacturer="Pioneer DJ",
        model="XDJ-XZ",
    )
    players = {n: ProDjDeck(entry.entry_id, n, controller) for n in (1, 2)}
    async_add_entities(players.values())

    @callback
    def refresh(_now: datetime) -> None:
        receiver.expire(monotonic())
        for number, player in players.items():
            player.update_deck(receiver.decks.get(number))

    entry.async_on_unload(async_track_time_interval(hass, refresh, timedelta(seconds=1)))


class ProDjDeck(MediaPlayerEntity):
    """Infer activity from recent beats without claiming a pause or stop."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_available = False
    _attr_media_content_type = MediaType.MUSIC

    def __init__(self, entry_id: str, number: int, controller: DeviceInfo) -> None:
        self._attr_device_info = controller
        self._attr_unique_id = f"{entry_id}_deck_{number}"
        self._attr_name = f"Deck {number}"
        self._attr_extra_state_attributes = {}
        self._metadata = None

    @callback
    def update_deck(self, deck: Deck | None) -> None:
        """Publish only changes visible to Home Assistant."""
        beat = deck.beat if deck else None
        attrs = {}
        if beat:
            attrs = {
                "bpm": round(beat.effective_bpm, 2),
                "original_bpm": beat.bpm,
                "pitch_percent": round(beat.pitch_percent, 2),
                "beat_within_bar": beat.within_bar,
            }
        available = deck is not None
        metadata = deck.metadata if deck else None
        if (available == self.available and attrs == self._attr_extra_state_attributes
                and metadata == self._metadata):
            return
        self._metadata = metadata
        track = metadata or {}
        self._attr_media_title = track.get("title")
        self._attr_media_artist = track.get("artist")
        self._attr_media_album_name = track.get("album")
        self._attr_media_duration = track.get("seconds")
        self._attr_available = available
        self._attr_state = MediaPlayerState.PLAYING if beat else None
        self._attr_extra_state_attributes = attrs
        self.async_write_ha_state()
