"""Group player slots by controller and share one snapshot across platforms."""

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send

from .const import DOMAIN


def publish(hass, entry):
    groups = {}
    for number, deck in entry.runtime_data.decks.items():
        # The XZ announces separate MACs for its built-in players and mixer.
        key = entry.entry_id if deck.name == "XDJ-XZ" else deck.mac
        groups.setdefault(key, {})[number] = deck
    async_dispatcher_send(hass, DOMAIN, groups)


def subscribe(hass, entry, add, factory):
    devices = {}

    @callback
    def refresh(groups):
        for key, decks in groups.items():
            if key in devices:
                continue
            model = next(iter(decks.values())).name
            info = DeviceInfo(
                identifiers={(DOMAIN, key)}, name=f"Pioneer DJ {model}",
                manufacturer="Pioneer DJ", model=model,
            )
            entities = devices[key] = list(factory(key, info, model == "XDJ-XZ"))
            add(entities)

        for key, entities in devices.items():
            for entity in entities:
                if entity.hass is not None and entity.enabled:
                    entity.refresh(groups.get(key, {}))

    entry.async_on_unload(async_dispatcher_connect(hass, DOMAIN, refresh))
