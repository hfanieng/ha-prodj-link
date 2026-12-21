# Contributing

Keep changes focused and use English for code, documentation and issues.
Run the structure checks from the repository root with Python 3.

```sh
python3 -m unittest discover -s tests -v
```

HACS Validation and Hassfest run on pull requests. For changes to the setup
flow, test adding and removing the entry in a development instance.

For hardware reports, include the model, firmware, observed behavior and
whether a virtual player was active. Distinguish live observations from
simulated data. Use synthetic examples in public reports and tests.
Keep packet captures, network identifiers, credentials and track history private.

With Home Assistant Core installed, the suite also runs an isolated player
test with synthetic packets. To exercise the real UDP listener instead,
stop any local monitor and connect the XDJ-XZ to the same trusted network.
The test checks connectivity and both channel flags, verifies BPM for any
playing deck and checks port cleanup on unload.

```sh
PRODJ_LINK_LIVE=1 python3 -m unittest discover -s tests -p test_media_player.py -v
```

For the active metadata test, load two rekordbox tracks with nonempty title,
artist, album and duration. Replace the example address below. This test
starts a temporary Home Assistant instance, checks the four native attributes
on both decks and verifies UDP cleanup. It does not require playback.

```sh
PRODJ_LINK_HOST=192.0.2.10 python3 -m unittest discover -s tests -p test_media_player.py -v
```
