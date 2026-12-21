"""Read-only Pro DJ Link decks."""

from homeassistant.components.media_player import (
    MediaPlayerEntity,
    MediaPlayerState,
    MediaType,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import subscribe
from .receiver import Deck


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    def players(key, info):
        for n in ((1, 2) if info["model"] == "XDJ-XZ" else (None,)):
            yield ProDjDeck(key, n, info)

    subscribe(hass, entry, async_add_entities, players)


class ProDjDeck(MediaPlayerEntity):
    """Infer activity from recent beats without claiming a pause or stop."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_available = False
    _attr_media_content_type = MediaType.MUSIC

    def __init__(self, entry_id: str, number: int | None, controller: DeviceInfo) -> None:
        self._attr_device_info = controller
        self.number = number
        self._attr_unique_id = f"{entry_id}_deck_{number}" if number else entry_id
        self._attr_name = f"Deck {number}" if number else None
        self._attr_extra_state_attributes = {}
        self._metadata = None

    @callback
    def refresh(self, decks: dict[int, Deck]) -> None:
        """Publish only changes visible to Home Assistant."""
        deck = decks.get(self.number) if self.number else next(iter(decks.values()), None)
        beat = deck.beat if deck else None
        attrs = {}
        if beat:
            attrs = {
                "bpm": deck.bpm,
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
