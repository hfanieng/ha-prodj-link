"""Expose tempo from beats and the local tempo master from status reports."""

from homeassistant.components.sensor import SensorEntity

from .entity import subscribe


async def async_setup_entry(hass, entry, async_add_entities):
    def sensors(key, info):
        if info["model"] == "XDJ-XZ":
            for n in (1, 2):
                yield DeckSensor(key, info, n)
            yield DeckSensor(key, info, None)

    subscribe(hass, entry, async_add_entities, sensors)


class DeckSensor(SensorEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_available = False

    def __init__(self, key, info, number):
        self._attr_device_info = info
        self.number = number
        self._attr_name = f"Deck {number} BPM" if number else "Master deck"
        self._attr_unique_id = f"{key}_bpm_{number}" if number else f"{key}_master"
        self._attr_native_unit_of_measurement = "BPM" if number else None

    def refresh(self, decks):
        if self.number:
            deck = decks.get(self.number)
            available = deck is not None
            value = deck.bpm if deck else None
        else:
            available = bool(decks)
            masters = [n for n, d in decks.items() if d.master]
            value = masters[0] if len(masters) == 1 else None
        if (available, value) != (self.available, self.native_value):
            self._attr_available = available
            self._attr_native_value = value
            self.async_write_ha_state()
