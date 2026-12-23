"""Régression : un répertoire !include_dir_* absent ne bloque pas l'analyse."""
import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for name, folder in [('custom_components', ROOT/'custom_components'),
                     ('custom_components.dependency_graph', ROOT/'custom_components/dependency_graph')]:
    pkg = types.ModuleType(name)
    pkg.__path__ = [str(folder)]
    sys.modules.setdefault(name, pkg)

from custom_components.dependency_graph.analyzer.readers.include_resolver import load_config
from custom_components.dependency_graph.service import GraphService

LOGGER = 'custom_components.dependency_graph.analyzer.readers.include_resolver'


class MissingIncludeDirectoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def write(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')

    def test_analysis_continues_without_themes(self):
        self.write('configuration.yaml', '''
frontend:
  themes: !include_dir_merge_named themes
template:
  - sensor:
      - name: Exemple
        unique_id: exemple
        state: "{{ regression_marker + 1 }}"
''')
        service = GraphService(self.root)
        service.storage.mkdir()
        with self.assertLogs(LOGGER, level='WARNING') as logs:
            service.analyze()
        self.assertIn('themes', '\n'.join(logs.output))
        found = service.list_objects(query='regression_marker')
        self.assertEqual(found['total'], 1)
        self.assertEqual(found['items'][0]['object_id'], 'template_sensor.exemple')

    def test_all_four_directory_types(self):
        self.write('configuration.yaml', '''
named: !include_dir_named absent_named
merge_named: !include_dir_merge_named absent_merge_named
list: !include_dir_list absent_list
merge_list: !include_dir_merge_list absent_merge_list
''')
        with self.assertLogs(LOGGER, level='WARNING') as logs:
            config = load_config(self.root)
        self.assertEqual(len(logs.output), 4)
        self.assertEqual(config['named']['contenu'], {})
        self.assertEqual(config['merge_named']['contenu'], {})
        self.assertEqual(config['list']['contenu'], [])
        self.assertEqual(config['merge_list']['contenu'], [])

    def test_invalid_existing_directory_and_external_path_still_fail(self):
        self.write('regular_file', 'not a directory')
        self.write('configuration.yaml', 'test: !include_dir_named regular_file\n')
        with self.assertRaises(ValueError):
            load_config(self.root)
        self.write('configuration.yaml', 'test: !include_dir_named ../outside\n')
        with self.assertRaisesRegex(ValueError, 'hors configuration'):
            load_config(self.root)

    def test_missing_single_file_still_fails(self):
        self.write('configuration.yaml', 'test: !include absent.yaml\n')
        with self.assertRaises(FileNotFoundError):
            load_config(self.root)


if __name__ == '__main__':
    unittest.main()
