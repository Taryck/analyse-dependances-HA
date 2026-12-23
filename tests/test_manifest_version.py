"""La version affichée provient du manifeste installé, même sans analyse."""
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
COMP = ROOT / 'custom_components' / 'dependency_graph'
for name, folder in [('custom_components', ROOT / 'custom_components'),
                     ('custom_components.dependency_graph', COMP)]:
    pkg = types.ModuleType(name)
    pkg.__path__ = [str(folder)]
    sys.modules.setdefault(name, pkg)

from custom_components.dependency_graph.analyzer.database import Database
from custom_components.dependency_graph.service import GraphService


class ManifestVersionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.service = GraphService(self.root)

    def test_installed_version_without_database(self):
        expected = json.loads((COMP / 'manifest.json').read_text(encoding='utf-8'))['version']
        self.assertEqual(self.service.values()['manifest_version'], expected)
        self.assertFalse(self.service.db_path.exists())

    def test_manifest_not_hardcoded_and_filters_preserved(self):
        self.service.storage.mkdir()
        Database(self.service.db_path).close()
        manifest = self.root / 'manifest.json'
        manifest.write_text('{"version":"9.8.7+test"}', encoding='utf-8')
        with patch('custom_components.dependency_graph.service.__file__', str(self.root / 'service.py')):
            values = self.service.values(measurements={'sensor.test': {'unit': 'W', 'measurement': 'power'}})
        self.assertEqual(values['manifest_version'], '9.8.7+test')
        self.assertEqual(values['domain'], [])
        self.assertEqual(values['measurement'], ['power'])
        self.assertEqual(values['unit'], ['W'])

    def test_unavailable_manifest_does_not_break_filters(self):
        self.service.storage.mkdir()
        Database(self.service.db_path).close()
        with patch('custom_components.dependency_graph.service.__file__', str(self.root / 'service.py')):
            manifest = self.root / 'manifest.json'
            for invalid in (None, '', '{}', '[]', '{"version": 42}'):
                if invalid is not None:
                    manifest.write_text(invalid, encoding='utf-8')
                with self.subTest(invalid=invalid):
                    values = self.service.values()
                    self.assertIsNone(values['manifest_version'])
                    self.assertEqual(values['domain'], [])


if __name__ == '__main__':
    unittest.main()
