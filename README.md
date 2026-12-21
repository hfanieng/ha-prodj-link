# Pro DJ Link for Home Assistant

[![HACS Validation](https://github.com/hfanieng/ha-prodj-link/actions/workflows/hacs.yml/badge.svg)](https://github.com/hfanieng/ha-prodj-link/actions/workflows/hacs.yml)
[![Hassfest](https://github.com/hfanieng/ha-prodj-link/actions/workflows/hassfest.yml/badge.svg)](https://github.com/hfanieng/ha-prodj-link/actions/workflows/hassfest.yml)

Monitor read-only DJ decks in Home Assistant. One Python
receiver listens for Pro DJ Link broadcasts on your local network.
No MQTT broker, Java bridge or additional Python packages are needed.

## Discovery and sensors

Devices appear after their first supported announcement. One listener
shares a one-second snapshot across media players and sensors. No network
scan is required. One XDJ-XZ is supported per entry. Its two players and
mixer announce different MACs from the same address. They belong together.
In passive mode the first XZ wins until it times out. In active mode only
the configured XZ is accepted.

| XDJ-XZ entity | Source |
| --- | --- |
| Deck 1 and 2 BPM | Effective tempo from recent beats, unknown after three seconds of silence |
| Deck 1 and 2 on air | Mixer channel flags, unknown after three seconds without a report |
| Master deck | Local deck 1 or 2 when exactly one reports tempo master in active mode, otherwise unknown |
| Connection | At least one deck announced within seven seconds of the last sample |

On air describes the mixer channel. It can be on while the deck is idle.
Passive testing on firmware 1.25 confirmed both channel flags, connectivity
and Deck 1 tempo. The master flag has only been tested with synthetic status
packets. See the [player status layout](https://djl-analysis.deepsymmetry.org/djl-analysis/vcdj.html).

Experimental CDJ discovery accepts CDJ- announcements in free player slots
1–6. Each distinct advertised MAC gets a player and a connection sensor.
Track lookup stays exclusive to the XZ. Two same-model CDJs, timeouts and
reassignment were tested with synthetic packets only. Use unique player
numbers across the network. Standalone mixers are not supported.

## Media players

Home Assistant groups **Deck 1** and **Deck 2** under one physical
**Pioneer DJ XDJ-XZ** device. This version assumes one XDJ-XZ per setup.
The configuration entry identifies the controller independently of its IP.
A fresh setup uses these default entity IDs when available.

- `media_player.pioneer_dj_xdj_xz_deck_1`
- `media_player.pioneer_dj_xdj_xz_deck_2`

Both players sample the same receiver once per second and publish changes only.

| State | Meaning |
| --- | --- |
| `playing` | A beat arrived within the last three seconds. This is inferred activity. |
| `unknown` | The deck is present but no recent beat was observed. |
| `unavailable` | No announcement has arrived within seven seconds. |

While beats are active, each player exposes `bpm` (effective tempo),
`original_bpm`, `pitch_percent` and `beat_within_bar` (1–4). The beat is a
snapshot, not a timing trigger. These attributes clear when beats expire.
The players offer no transport controls.

## Optional track metadata

Leave the controller address blank to keep passive mode. Existing entries
remain passive until you choose **Reconfigure** and enter the XDJ-XZ's
local IPv4 address. Clear the address to return to passive mode.

With metadata enabled, each deck can report `media_title`, `media_artist`,
`media_album_name` and `media_duration` (seconds) for a loaded rekordbox
track, even without beats. Missing fields are omitted. Changing or unloading
a track clears its metadata, as does losing status for three seconds.

Use a trusted local network. The receiver waits six seconds for announcements
and needs both XDJ-XZ decks at the selected address. It uses player number
3 or 4 if available, sends unicast keep-alives, listens on UDP 50002 and
queries the controller's database over TCP (12523 and the advertised port).
Number selection relies on observed announcements. Avoid other virtual players
and test outside a performance. A conflicting announcement withdraws the
number. Beat monitoring continues when both numbers are occupied.
No mixer, load, playback or tempo commands are sent.

## Run the passive monitor

Use Python 3.10+ on a trusted network in the same broadcast domain as the
players. UDP ports 50000 and 50001 must be free. From the repository root run

```sh
python3 scripts/monitor.py --seconds 65
```

The monitor listens on all IPv4 interfaces. It sends no packets and saves
no captures. Each second it displays the latest sample for each deck,
including original BPM, pitch, effective BPM and beat within the bar.
The counters include only accepted announcements and beats for players
in supported slots. Mixer ID 33 contributes channel flags on the XZ.

Beats are accepted only after an announcement from the same IP and player
number. Use one DJ setup per network. The first sender keeps its player
number until its announcements expire. After three seconds of beat silence
the monitor clears the tempo and beat. After seven seconds without an
announcement the deck disappears. These are local timeout choices.

## What we observed on the XDJ-XZ

A separate passive test with a Pioneer DJ XDJ-XZ running firmware 1.25
captured 80 seconds of traffic across two listening windows.

| UDP port | Observation | Planned use |
| --- | --- | --- |
| 50000 | 120 announcements from IDs 1, 2 and 33 at one address | Detect availability and identify decks 1 and 2 |
| 50001 | 166 beat packets from the two decks | Show effective BPM, pitch and beat within the bar |
| 50002 | No status packets received | Leave detailed playback status unknown |

A beat indicates activity. Silence alone cannot distinguish a pause from a
lost packet. The test did not establish on-air status, track titles, artists
or playback position. Other hardware remains untested.

See the [protocol notes](https://djl-analysis.deepsymmetry.org/djl-analysis/beats.html)
for the relationship between track BPM, pitch and effective tempo.

## Test in Home Assistant

Stop the standalone monitor on the same host first. Use a development
instance on a trusted network. The listener accepts unauthenticated UDP
broadcasts on all IPv4 interfaces. For local changes, use the manual
installation below. HACS downloads only files published on GitHub.

1. In HACS, open **Custom repositories** from the menu.
2. Add `https://github.com/hfanieng/ha-prodj-link` as an **Integration**.
3. Download **Pro DJ Link** and restart Home Assistant.
4. Open **Settings → Devices & services → Add integration** and select
   **Pro DJ Link**. Choose passive mode or enter the controller address.
5. Check the discovered entities under **Developer tools → States** while tracks play.

For a manual test, copy `custom_components/prodj_link` into the
`custom_components` directory of your Home Assistant configuration,
restart Home Assistant and follow steps 4 and 5.

## Local metadata check

With Home Assistant Core installed in your Python environment, stop any other
local listener first. Load a rekordbox track on each deck and replace the
example address with the controller address. The probe uses the integration's
receiver for up to 20 seconds and reports field presence and duration without
printing track names.

```sh
python3 scripts/probe_metadata.py 192.0.2.10
```

## Credits

- [flesniak/python-prodj-link](https://github.com/flesniak/python-prodj-link/tree/b08921e91a72f0f170916f425ad79e8ed4bd153b)
  and its contributors provided a reference for virtual player announcements,
  packet layouts and database queries ([Apache License 2.0](https://github.com/flesniak/python-prodj-link/blob/b08921e91a72f0f170916f425ad79e8ed4bd153b/LICENSE)).
  This integration does not bundle or import the upstream implementation.
- Deep Symmetry's DJ Link Ecosystem Analysis documents the
  [virtual player](https://djl-analysis.deepsymmetry.org/djl-analysis/vcdj.html)
  and [track metadata protocol](https://djl-analysis.deepsymmetry.org/djl-analysis/track_metadata.html).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for local checks and hardware reports.
For djay Pro over OSC, see [ha-djay-osc](https://github.com/hfanieng/ha-djay-osc).

This independent community project is unaffiliated with AlphaTheta or Pioneer DJ.
Released under the [MIT License](LICENSE).
