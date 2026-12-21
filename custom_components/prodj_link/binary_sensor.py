"""Controller connectivity and channel routing reported by the XZ mixer."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory

from .entity import subscribe


async def async_setup_entry(hass, entry, async_add_entities):
    def sensors(key, info):
        yield LinkSensor(key, info, None)
        if info["model"] == "XDJ-XZ":
            for n in (1, 2):
                yield LinkSensor(key, info, n)

    subscribe(hass, entry, async_add_entities, sensors)


class LinkSensor(BinarySensorEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, key, info, number):
        self._attr_device_info = info
        self.number = number
        self._attr_name = f"Deck {number} on air" if number else "Connection"
        self._attr_unique_id = f"{key}_on_air_{number}" if number else f"{key}_connection"
        if not number:
            self._attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    def refresh(self, decks):
        deck = decks.get(self.number)
        available = self.number is None or deck is not None
        value = (deck.on_air if deck else None) if self.number else bool(decks)
        if (available, value) != (self.available, self.is_on):
            self._attr_available = available
            self._attr_is_on = value
            self.async_write_ha_state()
