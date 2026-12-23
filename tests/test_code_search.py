"""Recherche de code : intégration SQLite, sources YAML/JSON et régressions."""
import json
import subprocess
import shutil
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

from custom_components.dependency_graph.analyzer.database import Database
from custom_components.dependency_graph.service import GraphService


class CodeSearchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.service = GraphService(self.root)
        self.service.storage.mkdir()
        self.write('configuration.yaml', '''
automation: !include_dir_merge_list automations
template: !include_dir_merge_list templates
script: !include_dir_merge_named scripts
''')
        self.write('automations/heating.yaml', '''
- id: heating
  alias: Chauffage principal
  actions:
    - variables:
        sample: >-
          {% set code = states('sensor.room') | float %}
          {{ code + 1 }}
- alias: Sans identifiant
  actions:
    - variables:
        marker: anonymous_automation_marker
''')
        self.write('templates/temperature.yaml', '''
- variables:
    test: "{{ shared_marker }}"
  binary_sensor:
    - name: Demande
      unique_id: demand
      state: |-
        {% set code = states('sensor.room') | float %}
        {{ code + 1 }}
    - name: Anonyme
      state: "{{ anonymous_template_marker }}"
''')
        self.write('scripts/nested/run.yaml', '''
run:
  alias: Exécution
  sequence:
    - variables:
        test: "{{ script_marker + 1 }}"
''')
        self.write('.storage/core.entity_registry', json.dumps({'data': {'entities': [
            {'entity_id': 'automation.heating', 'platform': 'automation', 'unique_id': 'heating', 'original_name': 'Chauffage principal'},
            {'entity_id': 'binary_sensor.demand', 'platform': 'template', 'unique_id': 'demand'},
            {'entity_id': 'sensor.ui', 'platform': 'template', 'config_entry_id': 'ui'},
            {'entity_id': 'sensor.room', 'platform': 'test'},
            {'entity_id': 'sensor.metadata', 'platform': 'test', 'foo': 'metadata_only_marker'},
        ]}}))
        self.write('.storage/core.config_entries', json.dumps({'data': {'entries': [
            {'entry_id': 'ui', 'domain': 'template', 'data': {'api_token': 'private_hidden_value'},
             'options': {'state': "{{ ui_marker + 1 }}"}},
        ]}}))
        self.write('.storage/lovelace', json.dumps({'data': {'config': {
            'views': [{'cards': [{'type': 'markdown', 'content': '{{ dashboard_marker + 1 }}'}]}]
        }}}))
        self.service.analyze()

    def write(self, name, content):
        path = self.root/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')

    def ids(self, query, **kwargs):
        return {row['object_id'] for row in self.service.list_objects(query=query, **kwargs)['items']}

    def test_fragment_multiline_case_and_literal_symbols(self):
        query = "{% SET code = states('sensor.room') | float %}\n\n  {{ code + 1 }}"
        self.assertEqual(self.ids(query), {'automation.heating', 'binary_sensor.demand'})
        self.assertEqual(self.ids(query, domain='automation'), {'automation.heating'})
        self.assertEqual(self.ids("states('sensor.room') | float"), {'automation.heating', 'binary_sensor.demand'})
        self.assertEqual(self.ids("states('sensorXroom') | float"), set())
        paginated = self.service.list_objects(query=query, limit=1, offset=1)
        self.assertEqual(paginated['total'], 2)
        self.assertEqual(len(paginated['items']), 1)
        self.assertEqual(self.service.list_objects(query='   ')['total'], self.service.list_objects()['total'])
        self.assertIn('automation.heating', self.ids('chauffage principal'))
        self.assertEqual(self.ids('binary_sensor.demand'), {'binary_sensor.demand'})

    def test_sources_and_details(self):
        expected = {
            'shared_marker': {'binary_sensor.demand', 'template_binary_sensor_config.anonymous-0-1'},
            'anonymous_automation_marker': {'automation_config.anonymous-1'},
            'anonymous_template_marker': {'template_binary_sensor_config.anonymous-0-1'},
            'script_marker + 1': {'script.run'},
            'ui_marker + 1': {'sensor.ui'},
            'dashboard_marker + 1': {'dashboard.lovelace'},
        }
        for query, ids in expected.items():
            with self.subTest(query=query):
                self.assertEqual(self.ids(query), ids)
                for oid in ids:
                    data = self.service.detail(oid)
                    self.assertIn(query, data['source_code'])
                    self.assertNotIn('source_code', data['object'])
                    self.assertNotIn('fichier_d_origine', data['source_code'])
        detail = self.service.detail('binary_sensor.demand')
        self.assertIn("{% set code = states('sensor.room') | float %}", detail['source_code'])
        self.assertEqual(detail['depend_on'][0]['file'], 'templates/temperature.yaml')
        self.assertEqual(self.service.detail('script.run')['object']['source_file'], 'scripts/nested/run.yaml')
        self.assertEqual(self.ids('metadata_only_marker'), set())

    def test_redaction_and_rebuild(self):
        self.assertEqual(self.ids('private_hidden_value'), set())
        self.assertNotIn('private_hidden_value', self.service.detail('sensor.ui')['source_code'])
        self.assertIn('[MASQUÉ]', self.service.detail('sensor.ui')['source_code'])
        self.write('scripts/nested/run.yaml', 'run:\n  sequence:\n    - variables:\n        test: replaced_marker\n')
        self.service.analyze()
        self.assertEqual(self.ids('script_marker'), set())
        self.assertEqual(self.ids('replaced_marker'), {'script.run'})

    def test_schema_migration(self):
        db = Database(self.service.db_path)
        db.db.execute('ALTER TABLE objects DROP COLUMN source_code')
        db.commit()
        db.close()
        self.assertEqual(self.ids('chauffage principal'), {'automation.heating'})
        self.assertEqual(self.ids('shared_marker'), set())
        self.service.analyze()
        self.assertIn('binary_sensor.demand', self.ids('shared_marker'))

    @unittest.skipUnless(shutil.which('node'), 'Node.js absent')
    def test_frontend_highlight(self):
        subprocess.run(['node', str(ROOT/'tests/test_source_highlight.js')], check=True)


if __name__ == '__main__':
    unittest.main()
