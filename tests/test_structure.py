"""Check repository conventions using only the standard library."""

import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components" / "prodj_link"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


class StructureTests(unittest.TestCase):
    def test_identity(self):
        manifest = read_json(COMPONENT / "manifest.json")
        self.assertEqual(manifest["domain"], COMPONENT.name)
        self.assertEqual(manifest["name"], read_json(ROOT / "hacs.json")["name"])
        self.assertTrue(manifest["config_flow"])
        self.assertTrue((COMPONENT / "config_flow.py").is_file())

    def test_english_translation(self):
        self.assertEqual(
            read_json(COMPONENT / "strings.json"),
            read_json(COMPONENT / "translations/en.json"),
        )

    def test_icons(self):
        for name, size in (("icon.png", 256), ("icon@2x.png", 512)):
            header = (COMPONENT / "brand" / name).read_bytes()[:24]
            self.assertEqual(header[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(header[16:24], size.to_bytes(4, "big") * 2)
