"""Exercise the actual HA config flow, entities and UDP lifecycle in a temporary instance."""

import asyncio
from contextlib import nullcontext
from importlib.util import find_spec
from pathlib import Path
import shutil
import os
import socket
import tempfile
from time import monotonic
import unittest
from unittest.mock import patch

from test_receiver import air, announcement, beat, cdj


@unittest.skipUnless(find_spec("homeassistant"), "Requires Home Assistant Core")
class PlayerTests(unittest.TestCase):
    def test_local_home_assistant(self):
        asyncio.run(self._run())

    async def _run(self):
        from homeassistant import bootstrap, loader
        from homeassistant.config_entries import SOURCE_USER
        from homeassistant.core import HomeAssistant

        with tempfile.TemporaryDirectory() as path:
            shutil.copytree("custom_components", Path(path) / "custom_components")
            hass = HomeAssistant(path)
            loader.async_setup(hass)
            hass.config.skip_pip = True
            try:
                config = {
                    "homeassistant": {
                        "time_zone": "UTC", "latitude": 0, "longitude": 0,
                        "elevation": 0, "unit_system": "metric",
                    },
                    "http": {"server_host": ["127.0.0.1"]},
                }
                self.assertIsNotNone(await bootstrap.async_from_config_dict(config, hass))
                await self._exercise(hass, SOURCE_USER)
            finally:
                await hass.async_stop(force=True)

    async def _exercise(self, hass, source):
        from homeassistant.helpers import device_registry as dr, entity_registry as er

        from custom_components.prodj_link.receiver import (
            ANNOUNCE_PORT, BEAT_PORT, Receiver,
        )

        host = os.environ.get("PRODJ_LINK_HOST")
        live = bool(host) or os.environ.get("PRODJ_LINK_LIVE") == "1"
        listener = nullcontext() if live else patch(
            "custom_components.prodj_link.listen", return_value=nullcontext(Receiver())
        )
        with listener:
            result = await hass.config_entries.flow.async_init(
                "prodj_link", context={"source": source}, data={"host": host} if host else {}
            )
            await hass.async_block_till_done()
        entry = result["result"]
        ids = [f"media_player.pioneer_dj_xdj_xz_deck_{n}" for n in (1, 2)]
        receiver = entry.runtime_data
        prefix = "pioneer_dj_xdj_xz_"

        def sensor(name, domain="sensor"):
            return hass.states.get(f"{domain}.{prefix}{name}").state

        if not live:
            self.assertFalse(hass.states.async_entity_ids("media_player"))
            for n in (1, 2):
                receiver.receive(ANNOUNCE_PORT, announcement(n), "A", monotonic())
        for _ in range(80):
            if all(hass.states.get(key) for key in ids):
                break
            await asyncio.sleep(0.1)
        self.assertCountEqual(hass.states.async_entity_ids("media_player"), ids)
        (controller,) = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
        self.assertIsNone(controller.entry_type)
        self.assertEqual(controller.manufacturer, "Pioneer DJ")
        self.assertEqual(controller.model, "XDJ-XZ")
        registry = er.async_get(hass)
        for number, entity_id in enumerate(ids, 1):
            entity = registry.async_get(entity_id)
            self.assertEqual(entity.unique_id, f"{entry.entry_id}_deck_{number}")
            self.assertEqual(entity.device_id, controller.id)

        def states():
            return [hass.states.get(key).state for key in ids]

        async def expect_states(expected):
            for _ in range(50):
                if states() == expected:
                    return
                await asyncio.sleep(0.1)
            self.assertEqual(states(), expected)

        if host:
            fields = ("media_title", "media_artist", "media_album_name", "media_duration")
            for _ in range(20):
                await asyncio.sleep(1)
                if all(all(hass.states.get(key).attributes.get(f) for f in fields) for key in ids):
                    break
            for key in ids:
                state = hass.states.get(key)
                attrs = state.attributes
                print(key, state.state, {f: bool(attrs.get(f)) for f in fields},
                      "seconds:", attrs.get("media_duration"), flush=True)
                self.assertTrue(all(attrs.get(f) for f in fields))
        elif live:
            await asyncio.sleep(6)
            print("Live:", receiver.announcements, receiver.beats, states(),
                  sensor("connection", "binary_sensor"), sensor("master_deck"),
                  [(sensor(f"deck_{n}_bpm"), sensor(f"deck_{n}_on_air", "binary_sensor"))
                   for n in (1, 2)], flush=True)
            self.assertEqual(sensor("connection", "binary_sensor"), "on")
            for n in (1, 2):
                self.assertIn(sensor(f"deck_{n}_on_air", "binary_sensor"), ("on", "off"))
                if states()[n-1] == "playing":
                    self.assertGreater(float(sensor(f"deck_{n}_bpm")), 0)
        else:
            now = monotonic()
            for number in (1, 2, 33):
                receiver.receive(ANNOUNCE_PORT, announcement(number), "A", now)
            from test_metadata import status
            from custom_components.prodj_link.entity import publish

            receiver.target = "A"
            receiver.player = 4
            packet = status(1, 1).ljust(0x89, b"\0") + b"\xa4"
            receiver.receive(50002, packet, "A", now)
            receiver.receive(BEAT_PORT, air(1, 0), "A", now)
            receiver.receive(BEAT_PORT, beat(1), "A", now)
            await expect_states(["playing", "unknown"])
            attrs = hass.states.get(ids[0]).attributes
            self.assertEqual(float(sensor("deck_1_bpm")), 126.63)
            self.assertEqual(sensor("connection", "binary_sensor"), "on")
            self.assertEqual(sensor("master_deck"), "1")
            self.assertEqual(sensor("deck_1_on_air", "binary_sensor"), "on")
            self.assertEqual(sensor("deck_2_on_air", "binary_sensor"), "off")
            self.assertEqual(len(er.async_entries_for_device(registry, controller.id)), 8)
            self.assertEqual(attrs["bpm"], 126.63)
            self.assertEqual(attrs["original_bpm"], 126)
            self.assertEqual(attrs["pitch_percent"], 0.5)
            self.assertEqual(attrs["beat_within_bar"], 2)
            self.assertEqual(attrs["supported_features"], 0)
            receiver.decks[2].announced -= 8
            await expect_states(["unknown", "unavailable"])
            self.assertNotIn("bpm", hass.states.get(ids[0]).attributes)

            self.assertEqual(sensor("master_deck"), "unknown")
            for n in (3, 4):
                receiver.receive(ANNOUNCE_PORT, cdj(n, n), str(n), monotonic())
            receiver.receive(BEAT_PORT, beat(3), "3", monotonic())
            publish(hass, entry)
            await hass.async_block_till_done()
            publish(hass, entry)
            devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
            self.assertEqual(len(devices), 3)
            players = set(hass.states.async_entity_ids("media_player")) - set(ids)
            self.assertCountEqual([hass.states.get(k).state for k in players], ["playing", "unknown"])
            receiver.expire(monotonic() + 10)
            publish(hass, entry)
            self.assertEqual(sensor("connection", "binary_sensor"), "off")
            receiver.receive(ANNOUNCE_PORT, cdj(5, 3), "new", monotonic())
            publish(hass, entry)
            await hass.async_block_till_done()
            self.assertCountEqual(hass.states.async_entity_ids("media_player"), [*ids, *players])
            self.assertCountEqual([hass.states.get(k).state for k in players], ["unknown", "unavailable"])

            flow = hass.config_entries.flow
            form = await flow.async_init(
                "prodj_link", context={"source": "reconfigure", "entry_id": entry.entry_id}
            )
            self.assertEqual(form["step_id"], "reconfigure")
            invalid = await flow.async_configure(form["flow_id"], {"host": "not-an-ip"})
            self.assertEqual(invalid["errors"], {"host": "invalid_host"})
            with patch("custom_components.prodj_link.listen", return_value=nullcontext(Receiver())):
                done = await flow.async_configure(form["flow_id"], {"host": ""})
                await hass.async_block_till_done()
            self.assertEqual(done["reason"], "reconfigure_successful")
            self.assertEqual(states(), ["unavailable", "unavailable"])

        self.assertTrue(await hass.config_entries.async_unload(entry.entry_id))
        await asyncio.sleep(0)
        if live:
            for port in ([ANNOUNCE_PORT, BEAT_PORT, 50002] if host else [ANNOUNCE_PORT, BEAT_PORT]):
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
                    probe.bind(("0.0.0.0", port))
