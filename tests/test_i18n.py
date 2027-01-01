"""Language selection, UI source coverage and placeholder parity."""
import ast
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from english import MESSAGES
from i18n import select_language


class LanguageTests(unittest.TestCase):
    def test_preference_and_override(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            for raw in ("{", "null", "[]", '{"language":"unsupported"}'):
                path.write_text(raw, encoding="utf-8")
                self.assertEqual(select_language([], path), "fa")
            path.write_text(json.dumps({"language": "en"}), encoding="utf-8")
            self.assertEqual(select_language([], path), "en")
            self.assertEqual(select_language(["--lang=fa"], path), "fa")
            self.assertEqual(select_language([], path), "en")

    def test_source_messages(self):
        root = Path(__file__).resolve().parents[1] / "src"
        used = set()
        for folder in (root, root / "netkit"):
            for path in folder.glob("*.py"):
                tree = ast.parse(path.read_text(encoding="utf-8-sig"))
                for node in ast.walk(tree):
                    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                            and node.func.id == "tr"):
                        self.assertIsInstance(node.args[0], ast.Constant, str(path))
                        used.add(node.args[0].value.strip())
        self.assertEqual(used, set(MESSAGES))
        for source, english in MESSAGES.items():
            self.assertTrue(english.strip(), source)
            self.assertEqual(source.count("{}"), english.count("{}"), source)
            if english != "فارسی":
                self.assertNotRegex(english, r"[\u0600-\u06ff]", source)
