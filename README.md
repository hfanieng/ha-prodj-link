# Pro DJ Link for Home Assistant

[![HACS Validation](https://github.com/hfanieng/ha-prodj-link/actions/workflows/hacs.yml/badge.svg)](https://github.com/hfanieng/ha-prodj-link/actions/workflows/hacs.yml)
[![Hassfest](https://github.com/hfanieng/ha-prodj-link/actions/workflows/hassfest.yml/badge.svg)](https://github.com/hfanieng/ha-prodj-link/actions/workflows/hassfest.yml)

The goal is to show two DJ decks as read-only media players in Home Assistant.
The planned receiver will listen directly for Pro DJ Link broadcasts on the
local network, without MQTT, a Java bridge or a separate service.

> **Development status** — This build lets you add and remove a configuration
> entry. It does not open network sockets or create entities yet.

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

## Try the setup flow

Use a development instance of Home Assistant with HACS installed.

1. In HACS, open **Custom repositories** from the menu.
2. Add `https://github.com/hfanieng/ha-prodj-link` as an **Integration**.
3. Download **Pro DJ Link** and restart Home Assistant.
4. Open **Settings → Devices & services → Add integration** and select
   **Pro DJ Link**. Confirm the development notice.
5. Verify that one entry appears. You can remove it from the same page.

For a manual test, copy `custom_components/prodj_link` into the
`custom_components` directory of your Home Assistant configuration,
restart Home Assistant and follow steps 4 and 5.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for local checks and hardware reports.
For djay Pro over OSC, see [ha-djay-osc](https://github.com/hfanieng/ha-djay-osc).

This independent community project is unaffiliated with AlphaTheta or Pioneer DJ.
Released under the [MIT License](LICENSE).
