"""Régressions en conditions d'import réelles, avec registre HA synthétique."""
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
for name, folder in (
    ('custom_components', ROOT / 'custom_components'),
    ('custom_components.dependency_graph', ROOT / 'custom_components/dependency_graph'),
):
    package = types.ModuleType(name)
    package.__path__ = [str(folder)]
    sys.modules.setdefault(name, package)

from custom_components.dependency_graph.analyzer.database import Database
from custom_components.dependency_graph.service import GraphService

IDS = [
    'c1f750f2d1a77cb2957150fca86af045',
    '2dbd5f5bf3e8ed4dcac0322e3d306276',
    'ce9521fa256d358f7b7451742bcffb2b',
    '7c3d57fd979dcf3fecea469a55775482',
    '760e06e28c0924373753cab188875423',
    '013d0faf3b1fdf8a8860992498d44a1c',
    '16fae2681a5489c9d2912500379fe652',
    '7148a5a4d7b4f442623eae70cef1611f',
    '51ba75982e29fdf56a8f19c7d0fb7824',
    '709c4a8092879fe6278adb5236277af6',
    'db5c4b0cbfba030e72f471cd909450cd',
]
AUTOMATION = 'automation.tempo_rouge_hp_entree'
DEVICES = [
    '5ba0cc0fd139c7d56d233d888a7cd84b',
    'b2ab57088891cb7589e7cc16bc273ba9',
    '2d0a7e78950cbe9d0a01a9e87dba24c6',
    'fd3c54f0fe92366c9acae2a6905555c0',
    '66d5d071f9783fe496b7b825b5506cbe',
    '2fb610455a63ea76d4ba85a1e0c50b83',
    'b2fc9c1c25dfc9c93992910bfb928285',
    '0216b9adec6ba8031b55d6571ba15134',
    '94208afb76419b13a6260825a1e71956',
    '1b9684bcbd4442d898b14aca512d83a7',
    'f8affd0336cd6f29ad363fb6a469c744',
]
DEVICE = DEVICES[0]
MISSING = 'a' * 32
AMBIGUOUS = 'b' * 32


class RegistryIdTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.service = GraphService(self.root)
        self.service.storage.mkdir()
        (self.root / 'configuration.yaml').write_text(
            'automation: !include automations.yaml\n', encoding='utf-8')
        self.entities = [
            {'entity_id': AUTOMATION, 'unique_id': 'tempo-test', 'platform': 'automation'},
            *[{'id': internal, 'entity_id': f'switch.prise_{i+1}',
               'unique_id': f'integration-{i}', 'device_id': DEVICES[i]}
              for i, internal in enumerate(IDS)],
            # Même appareil, mais ne doit pas être lié automatiquement.
            {'id': 'c'*32, 'entity_id': 'sensor.puissance_appareil', 'device_id': DEVICE},
            # Même unique_id que l'ID interne d'une autre entité : ne jamais l'utiliser.
            {'id': 'd'*32, 'entity_id': 'switch.autre', 'unique_id': IDS[0]},
            {'entity_id': 'sensor.lixee_ntarf'},
            {'entity_id': 'switch.c_srv_ss_sol'},
        ]

    def analyze(self, automation):
        (self.service.storage / 'core.entity_registry').write_text(
            json.dumps({'data': {'entities': self.entities}}), encoding='utf-8')
        (self.root / 'automations.yaml').write_text(
            yaml.safe_dump([{'id': 'tempo-test', 'alias': 'Tempo : Rouge HP Entrée',
                             **automation}], allow_unicode=True), encoding='utf-8')
        return self.service.analyze()

    def test_eleven_device_actions_and_both_directions(self):
        actions = [
            {'type': 'turn_off', 'device_id': device, 'entity_id': internal,
             'domain': 'switch', 'continue_on_error': True}
            for internal, device in zip(IDS, DEVICES, strict=True)
        ]
        result = self.analyze({
            'triggers': [{'trigger': 'state', 'entity_id': ['sensor.lixee_ntarf']}],
            'actions': actions + [
                {'if': [{'condition': 'template',
                         'value_template': "{{ is_state('switch.c_srv_ss_sol', 'on') }}"}],
                 'then': [{'action': 'switch.turn_off',
                           'target': {'entity_id': 'switch.c_srv_ss_sol'}}]},
            ],
        })
        self.assertEqual(result['errors'], 0)
        expected = {f'switch.prise_{i+1}' for i in range(11)}
        detail = self.service.detail(AUTOMATION)
        links = {x['id']: x for x in detail['depend_on']}
        self.assertEqual(set(links), expected | {'sensor.lixee_ntarf', 'switch.c_srv_ss_sol'})
        for i in range(11):
            target = f'switch.prise_{i+1}'
            self.assertFalse(links[target].get('missing', False))
            self.assertEqual(links[target]['file'], 'automations.yaml')
            self.assertEqual(links[target]['locations'], [{'path': f'actions[{i}].entity_id'}])
            reverse = self.service.detail(target)['required_by']
            self.assertEqual([x['id'] for x in reverse], [AUTOMATION])
        listing = {x['object_id']: x for x in self.service.list_objects()['items']}
        self.assertEqual(listing[AUTOMATION]['depend_on_count'], 13)
        self.assertEqual(listing[AUTOMATION]['missing_count'], 0)
        for target in expected:
            self.assertEqual(listing[target]['required_by_count'], 1)
        self.assertEqual(listing['sensor.puissance_appareil']['required_by_count'], 0)
        self.assertEqual(self.service.analyze()['errors'], 0)
        self.assertEqual(len(self.service.detail(AUTOMATION)['depend_on']), 13)

    def test_nested_conditions_triggers_and_mixed_list(self):
        result = self.analyze({
            'trigger': [{'platform': 'device', 'entity_id': IDS[0], 'device_id': DEVICE}],
            'condition': {'condition': 'or', 'conditions': [
                {'condition': 'device', 'entity_id': IDS[1], 'device_id': DEVICE}]},
            'action': [{'choose': [{'conditions': [
                {'condition': 'device', 'entity_id': IDS[2]}],
                'sequence': [{'action': 'switch.turn_off', 'target': {
                    'entity_id': [IDS[3], 'switch.c_srv_ss_sol', IDS[3]]}}]}]}],
        })
        self.assertEqual(result['errors'], 0)
        links = {x['id']: x for x in self.service.detail(AUTOMATION)['depend_on']}
        self.assertEqual(set(links), {f'switch.prise_{i+1}' for i in range(4)}
                         | {'switch.c_srv_ss_sol'})
        self.assertEqual(len(links['switch.prise_4']['locations']), 2)

    def test_missing_and_ambiguous_never_guess(self):
        self.entities.extend([
            {'id': AMBIGUOUS, 'entity_id': 'switch.ambigu_1'},
            {'id': AMBIGUOUS, 'entity_id': 'switch.ambigu_2'},
            {'unique_id': MISSING, 'entity_id': 'switch.unique_id_only'},
        ])
        result = self.analyze({'actions': [
            {'entity_id': MISSING, 'device_id': DEVICE, 'type': 'turn_off'},
            {'entity_id': AMBIGUOUS, 'device_id': DEVICE, 'type': 'turn_off'},
            {'device_id': IDS[0], 'type': 'turn_off'},
            {'alias': IDS[1], 'data': {'message': IDS[2]}},
        ]})
        self.assertEqual(result['errors'], 2)
        self.assertEqual(self.service.detail(AUTOMATION)['depend_on'], [])
        db = Database(self.service.db_path)
        try:
            errors = [x['message'] for x in db.db.execute('SELECT message FROM errors')]
            self.assertTrue(any(MISSING in e and 'actions[0]' in e for e in errors))
            self.assertTrue(any(AMBIGUOUS in e and 'actions[1]' in e for e in errors))
        finally:
            db.close()
