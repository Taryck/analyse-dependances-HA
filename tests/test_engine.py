"""Tests exécutables sans installer Home Assistant."""
import json
import tempfile
import unittest
from pathlib import Path
# Charge les modules métier sans importer __init__.py de l'intégration HA.
import sys, types
root=Path(__file__).resolve().parents[1]
for name,folder in [('custom_components',root/'custom_components'),('custom_components.dependency_graph',root/'custom_components/dependency_graph')]:
    package=types.ModuleType(name)
    package.__path__=[str(folder)]
    sys.modules.setdefault(name,package)
from custom_components.dependency_graph.analyzer.database import Database
from custom_components.dependency_graph.analyzer.detail import build_detail
from custom_components.dependency_graph.service import GraphService

class IntegrationEngineTests(unittest.TestCase):
    def test_database_and_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Database(str(Path(tmp)/'test.db'))
            try:
                db.add({'object_id':'sensor.test','domain':'sensor','object_type':'entity','source_type':'json','source_file':'core.entity_registry','name':'Essai','entity_id':'sensor.test','attributes':{}})
                db.db.execute('INSERT INTO dependencies(source_id,target_id,source_file,yaml_path,reference_type) VALUES (?,?,?,?,?)',('sensor.test','sensor.absent','core.config_entries','template_config.X.options.state','jinja'))
                db.commit()
                detail=build_detail(db,'sensor.test')
                self.assertEqual(detail['depend_on'][0]['id'],'sensor.absent')
                self.assertTrue(detail['depend_on'][0]['missing'])
                self.assertEqual(detail['depend_on'][0]['file'],'core.config_entries')
            finally:db.close()

    def test_missing_dependency_targets_are_searchable_and_filterable(self):
        with tempfile.TemporaryDirectory() as tmp:
            service = GraphService(tmp)
            service.storage.mkdir(parents=True, exist_ok=True)
            db = Database(service.db_path)
            try:
                db.add({'object_id':'sensor.tarif_tempo_precedent',
                        'domain':'sensor','object_type':'entity',
                        'source_type':'json','source_file':'core.entity_registry',
                        'entity_id':'sensor.tarif_tempo_precedent',
                        'name':'Tarif Tempo précédent','attributes':{}})
                target = 'select.jardin_lixee_tarif_tempo'
                db.db.execute(
                    "INSERT INTO dependencies(source_id,target_id,source_file,yaml_path,reference_type) "
                    "VALUES (?,?,?,?,?)",
                    ('sensor.tarif_tempo_precedent',target,'tbe_templates.yaml',
                     'template[3].shared.trigger[1].entity_id','direct'))
                db.db.execute("""
                    INSERT OR IGNORE INTO objects
                        (object_id,domain,object_type,source_type,source_file,name,attributes)
                    SELECT DISTINCT d.target_id, substr(d.target_id,1,instr(d.target_id,'.')-1),
                           'missing','dependency',d.source_file,d.target_id,'{}'
                    FROM dependencies d
                    WHERE NOT EXISTS (
                        SELECT 1 FROM objects o
                        WHERE o.object_id=d.target_id OR o.entity_id=d.target_id
                    )
                """)
                db.commit()
            finally:
                db.close()

            found = service.list_objects(query='select.jardin_lixee_tarif_tempo')
            self.assertEqual(found['total'], 1)
            self.assertEqual(found['items'][0]['object_type'], 'missing')
            only_missing = service.list_objects(missing_objects_only=True)
            self.assertEqual(only_missing['total'], 1)
            self.assertEqual(only_missing['items'][0]['object_id'],
                             'select.jardin_lixee_tarif_tempo')
            self.assertEqual(service.list_objects(missing_only=True)['total'], 1)
            detail = service.detail('select.jardin_lixee_tarif_tempo')
            self.assertEqual(detail['object']['object_type'], 'missing')
            self.assertEqual([x['id'] for x in detail['required_by']],
                             ['sensor.tarif_tempo_precedent'])

    def test_error_filters_are_combined_with_or(self):
        with tempfile.TemporaryDirectory() as tmp:
            service = GraphService(tmp)
            service.storage.mkdir(parents=True, exist_ok=True)
            db = Database(service.db_path)
            try:
                db.add({'object_id':'sensor.source_missing','domain':'sensor',
                        'object_type':'entity','entity_id':'sensor.source_missing',
                        'source_file':'core.entity_registry','attributes':{}})
                db.add({'object_id':'select.absent','domain':'select',
                        'object_type':'missing','source_type':'dependency',
                        'source_file':'configuration.yaml','attributes':{}})
                db.add({'object_id':'sensor.unused','domain':'sensor',
                        'object_type':'entity','entity_id':'sensor.unused',
                        'source_file':'core.entity_registry','attributes':{}})
                db.db.execute(
                    "INSERT INTO dependencies(source_id,target_id,source_file,yaml_path,reference_type) VALUES (?,?,?,?,?)",
                    ('sensor.source_missing','select.absent','configuration.yaml','test.entity_id','direct'))
                db.commit()
            finally:
                db.close()

            missing_dependency = {x['object_id'] for x in service.list_objects(missing_only=True)['items']}
            missing_object = {x['object_id'] for x in service.list_objects(missing_objects_only=True)['items']}
            unused_object = {x['object_id'] for x in service.list_objects(no_dependencies=True)['items']}
            self.assertIn('sensor.source_missing', missing_dependency)
            self.assertIn('select.absent', missing_object)
            self.assertIn('sensor.unused', unused_object)

            combined = {x['object_id'] for x in service.list_objects(
                missing_only=True, missing_objects_only=True)['items']}
            self.assertEqual(combined, missing_dependency | missing_object)
            all_three = {x['object_id'] for x in service.list_objects(
                missing_only=True, missing_objects_only=True, no_dependencies=True)['items']}
            self.assertEqual(all_three, missing_dependency | missing_object | unused_object)

    def test_service_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            service=GraphService(tmp)
            self.assertFalse(service.list_objects()['analyzed'])

    def test_secret_redaction(self):
        result=GraphService._redact({'options':{'api_token':'private','state':'{{ states("sensor.test") }}'}})
        self.assertEqual(result['options']['api_token'],'[MASQUÉ]')
        self.assertIn('sensor.test',result['options']['state'])

class InterfaceFiltersTests(unittest.TestCase):
    """Vérifie les règles métier qui alimentent les colonnes de l'interface."""

    def test_organisation_not_counted_as_functional_dependency(self):
        """Une pièce compte comme rattachement, pas comme dépendance fonctionnelle."""
        with tempfile.TemporaryDirectory() as tmp:
            service = GraphService(tmp)
            service.storage.mkdir(parents=True, exist_ok=True)
            db = Database(service.db_path)
            db.add({'object_id':'floor.rdc','domain':'floor','object_type':'floor','source_type':'json','source_file':'core.floor_registry','name':'RDC','attributes':{}})
            db.add({'object_id':'area.salon','domain':'area','object_type':'area','source_type':'json','source_file':'core.area_registry','name':'Salon','attributes':{'floor_id':'rdc'}})
            db.add({'object_id':'sensor.test','domain':'sensor','object_type':'entity','source_type':'json','source_file':'core.entity_registry','name':'Test','entity_id':'sensor.test','attributes':{'area_id':'salon'}})
            db.db.execute("UPDATE objects SET floor_id='rdc',floor_name='RDC' WHERE object_id='area.salon'")
            db.db.execute("UPDATE objects SET area_id='salon',area_name='Salon',floor_name='RDC' WHERE object_id='sensor.test'")
            # Cette référence simule un lien de classement présent dans la table.
            # Elle ne doit pas devenir une dépendance fonctionnelle.
            db.db.execute("INSERT INTO dependencies(source_id,target_id,source_file,yaml_path,reference_type) VALUES (?,?,?,?,?)", ('sensor.test','area.salon','core.entity_registry','area_id','organisation'))
            db.commit()
            db.close()
            result=service.list_objects()
            by_id={item['object_id']:item for item in result['items']}
            self.assertEqual(by_id['sensor.test']['depend_on_count'],0)
            self.assertEqual(by_id['area.salon']['depend_on_count'],0)
            self.assertEqual(by_id['area.salon']['required_by_count'],1)
            self.assertEqual(by_id['floor.rdc']['required_by_count'],1)
            # Les liens d'organisation empêchent aussi de considérer un objet comme inutilisé.
            self.assertEqual(service.list_objects(no_dependencies=True)['total'],0)
            self.assertEqual(service.list_objects(missing_only=True)['total'],0)

    def test_reconcile_config_objects_and_unused_filter(self):
        with tempfile.TemporaryDirectory() as tmp:
            service = GraphService(tmp)
            service.storage.mkdir(parents=True, exist_ok=True)
            db = Database(service.db_path)
            db.add({'object_id':'input_datetime.heure_fin_hc','domain':'input_datetime',
                    'object_type':'entity','entity_id':'input_datetime.heure_fin_hc',
                    'source_file':'core.entity_registry','attributes':{}})
            db.add({'object_id':'input_datetime_config.heure_fin_hc','domain':'input_datetime',
                    'object_type':'helper','source_file':'input_datetime',
                    'config_id':'heure_fin_hc','attributes':{'name':'Heure fin HC'}})
            db.add({'object_id':'sensor.existant','domain':'sensor','object_type':'entity',
                    'entity_id':'sensor.existant','source_file':'core.entity_registry',
                    'attributes':{'config_entry_id':'entry-1'}})
            db.add({'object_id':'config_entry.entry-1','domain':'filter','object_type':'config_entry',
                    'config_id':'entry-1','source_file':'core.config_entries',
                    'attributes':{'entry_id':'entry-1','domain':'filter',
                                  'options':{'entity_id':'sensor.source'}}})
            db.add({'object_id':'sensor.source','domain':'sensor','object_type':'entity',
                    'entity_id':'sensor.source','source_file':'core.entity_registry','attributes':{}})
            db.add({'object_id':'sensor.inutile','domain':'sensor','object_type':'entity',
                    'entity_id':'sensor.inutile','source_file':'core.entity_registry','attributes':{}})
            db.db.execute("INSERT INTO dependencies (source_id,target_id,source_file,yaml_path,reference_type) VALUES (?,?,?,?,?)",
                          ('sensor.existant','sensor.source','core.config_entries','options.entity_id','direct'))
            db.reconcile_config_objects()
            db.commit()
            self.assertIsNone(db.db.execute(
                "SELECT 1 FROM objects WHERE object_id='config_entry.entry-1'").fetchone())
            self.assertIsNone(db.db.execute(
                "SELECT 1 FROM objects WHERE object_id='input_datetime_config.heure_fin_hc'").fetchone())
            db.close()
            data = service.list_objects()
            self.assertEqual(data['total'], 4)
            unused = {row['object_id'] for row in service.list_objects(no_dependencies=True)['items']}
            self.assertIn('sensor.inutile', unused)
            self.assertIn('input_datetime.heure_fin_hc', unused)
            self.assertNotIn('sensor.existant', unused)
            self.assertNotIn('sensor.source', unused)
            self.assertEqual(service.detail('sensor.existant')['configuration']['source'],
                             'core.config_entries')
            self.assertEqual(service.detail('input_datetime.heure_fin_hc')['configuration']['data']['name'],
                             'Heure fin HC')

    def test_floor_filters_areas(self):
        """La liste des pièces doit provenir du registre, avec l'étage réel."""
        with tempfile.TemporaryDirectory() as tmp:
            service = GraphService(tmp)
            service.storage.mkdir(parents=True, exist_ok=True)
            db = Database(service.db_path)
            for oid, name, floor in [('area.salon','Salon','RDC'),('area.chambre','Chambre','1er')]:
                db.add({'object_id':oid,'domain':'area','object_type':'area',
                        'source_type':'json','source_file':'core.area_registry',
                        'name':name,'attributes':{}})
                db.db.execute('UPDATE objects SET floor_name=? WHERE object_id=?', (floor,oid))
            db.commit()
            db.close()
            values = service.values()
            self.assertIn({'floor':'RDC','area':'Salon'},values['floor_areas'])
            self.assertIn({'floor':'1er','area':'Chambre'},values['floor_areas'])
            self.assertNotIn({'floor':'RDC','area':'Chambre'},values['floor_areas'])


class TemplateDefinitionTests(unittest.TestCase):
    def test_registered_template_uses_canonical_entity_and_trigger_dependencies(self):
        from custom_components.dependency_graph.analyzer.dependencies.all_objects import scan_all
        from custom_components.dependency_graph.analyzer.parsers.yaml.template_parser import TemplateParser
        from custom_components.dependency_graph.analyzer.parsers.json.entity_registry_parser import EntityRegistryParser
        import yaml
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = Database(root / 'test.db')
            try:
                blocks = [{'trigger': [
                               {'trigger': 'state',
                                'entity_id': 'select.jardin_lixee_tarif_tempo',
                                'not_from': ['unknown', 'unavailable'],
                                'not_to': ['unknown', 'unavailable']}
                           ],
                           'sensor': [{'unique_id': 'tarif_tempo_precedent',
                                       'name': 'Tarif Tempo précédent',
                                       'state': "{{ trigger.from_state.state }}"}]}]
                TemplateParser(db).parse(blocks, 'tbe_templates.yaml')
                EntityRegistryParser(db).parse({'data': {'entities': [
                    {'entity_id': 'sensor.tarif_tempo_precedent', 'platform': 'template',
                     'unique_id': 'tarif_tempo_precedent'},
                    {'entity_id': 'sensor.autre', 'platform': 'mqtt',
                     'unique_id': 'tarif_tempo_precedent'},
                    {'entity_id': 'select.jardin_lixee_tarif_tempo', 'platform': 'lixee'}]}},
                    'core.entity_registry')
                path = root / 'global.yaml'
                path.write_text(yaml.safe_dump({'template': {
                    'fichier_d_origine': 'tbe_templates.yaml', 'contenu': blocks}}),
                    encoding='utf-8')

                self.assertEqual(scan_all(root, db, path), 1)
                self.assertIsNone(db.db.execute(
                    "SELECT 1 FROM objects WHERE object_id='template_sensor.tarif_tempo_precedent'"
                ).fetchone())
                detail = build_detail(db, 'sensor.tarif_tempo_precedent')
                self.assertEqual([x['id'] for x in detail['depend_on']],
                                 ['select.jardin_lixee_tarif_tempo'])
                self.assertEqual(detail['depend_on'][0]['file'], 'tbe_templates.yaml')
                self.assertEqual(detail['configuration']['unique_id'], 'tarif_tempo_precedent')
                self.assertEqual(build_detail(db, 'sensor.autre')['depend_on'], [])
                # Une seconde analyse ne doit ni recréer le doublon ni perdre le lien.
                self.assertEqual(scan_all(root, db, path), 1)
                self.assertEqual([x['id'] for x in build_detail(
                    db, 'sensor.tarif_tempo_precedent')['depend_on']],
                    ['select.jardin_lixee_tarif_tempo'])
            finally:
                db.close()


class RenamedHelperTests(unittest.TestCase):
    def test_storage_id_matches_registry_unique_id(self):
        from custom_components.dependency_graph.analyzer.parsers.json.helper_parser import HelperJsonParser
        from custom_components.dependency_graph.analyzer.parsers.json.entity_registry_parser import EntityRegistryParser
        with tempfile.TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / 'test.db')
            try:
                pairs = [
                    ('input_datetime', 'chauffage_duree_du_boos', 'chauffage_duree_boost'),
                    ('input_number', 'chauffage_temp_hors_gel', 'temp_hors_gel'),
                ]
                for domain, uid, name in pairs:
                    HelperJsonParser(db).parse({'data': {'items': [{'id': uid, 'name': 'Helper'}]}}, domain)
                    EntityRegistryParser(db).parse({'data': {'entities': [
                        {'entity_id': f'{domain}.{name}', 'platform': domain, 'unique_id': uid},
                        {'entity_id': f'{domain}.{uid}', 'platform': domain, 'unique_id': 'other_' + uid},
                    ]}}, 'core.entity_registry')
                db.reconcile_config_objects()
                for domain, uid, name in pairs:
                    self.assertIsNone(db.db.execute('SELECT 1 FROM objects WHERE object_id=?',
                        (f'{domain}_config.{uid}',)).fetchone())
                    row = db.db.execute('SELECT attributes FROM objects WHERE object_id=?',
                        (f'{domain}.{name}',)).fetchone()
                    self.assertEqual(json.loads(row['attributes'])['helper_configuration']['id'], uid)
                    other = db.db.execute('SELECT attributes FROM objects WHERE object_id=?',
                        (f'{domain}.{uid}',)).fetchone()
                    self.assertNotIn('helper_configuration', json.loads(other['attributes']))
                db.db.execute("INSERT INTO dependencies(source_id,target_id,source_file,yaml_path,reference_type) VALUES (?,?,?,?,?)",
                    ('input_number.temp_hors_gel', 'sensor.source', 'configuration.yaml', 'test', 'direct'))
                db.error('test', 'test error')
                stamp = '2026-11-28T16:00:00+00:00'
                db.stamp_import(stamp)
                for table in ('objects', 'dependencies', 'errors'):
                    self.assertEqual([row[0] for row in db.db.execute(f'SELECT DISTINCT imported_at FROM {table}')], [stamp])
                self.assertEqual(build_detail(db, 'input_number.temp_hors_gel')['object']['imported_at'], stamp)
            finally:
                db.close()
