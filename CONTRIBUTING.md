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
