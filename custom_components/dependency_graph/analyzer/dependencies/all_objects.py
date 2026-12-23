"""Dépendances statiques : YAML analysé, commentaires exclus; Template UI JSON."""
import json
import re
from pathlib import Path
import yaml
from ..parsers.yaml.template_parser import DOMAINS
from ..readers.include_resolver import ORIGIN, unwrap
ENTITY = re.compile(r'^[a-z_][a-z0-9_]*\.[a-z0-9_]+$',re.I)
JINJA_COMMENT = re.compile(r'{#.*?#}',re.S)
JINJA_BLOCK = re.compile(r'({{.*?}}|{%.*?%})', re.S)
JINJA_REF = re.compile(r"(?:states|is_state|is_state_attr|state_attr|has_value|expand)\s*\(\s*['\"]([a-z_][a-z0-9_]*\.[a-z0-9_]+)['\"]",re.I)
# Variables Jinja affectées à un identifiant d'entité littéral.
# On ne crée un lien que si la variable est ensuite utilisée comme référence
# d'état (states[var], is_state(var, ...), state_attr(var, ...)).
JINJA_SET = re.compile(r"""{%\s*set\s+([a-z_][a-z0-9_]*)\s*=\s*['"]([a-z_][a-z0-9_]*\.[a-z0-9_]+)['"]\s*%}""", re.I)
JINJA_VARIABLE_USE = re.compile(r"(?:states\s*\[\s*{v}\s*\]|(?:is_state|is_state_attr|state_attr|has_value|expand|states)\s*\(\s*{v}\s*[,\)])", re.I)
JINJA_DOT = re.compile(r'\bstates\.([a-z_][a-z0-9_]*)\.([a-z0-9_]+)',re.I)
REGISTRY_ID = re.compile(r'[0-9a-f]{32}')
DIRECT = {'entity_id','entity','source','above','below','at'}
SKIP = {'fichier_d_origine','alias','description','name','icon','action','service','condition','device_id','area_id','label_id','domain','platform','unique_id','id'}

def references(value,key):
    if not isinstance(value,str):return []
    if key in DIRECT and ENTITY.fullmatch(value.strip()):return [(value.strip(),'direct')]
    if '{{' not in value and '{%' not in value:return []
    # Ne garder que les blocs exécutables, sans les commentaires Jinja.
    value=' '.join(JINJA_BLOCK.findall(JINJA_COMMENT.sub('',value)))
    refs=[(m.group(1),'jinja') for m in JINJA_REF.finditer(value)]
    # Exemple : {% set s = 'binary_sensor.ballon_250_en_marche' %}
    #           {{ states[s].last_changed }} ou {% if is_state(s, 'on') %}.
    # Une simple chaîne affectée à une variable non utilisée ne constitue
    # pas une dépendance : vérifier une utilisation fonctionnelle.
    for match in JINJA_SET.finditer(value):
        variable, entity_id = match.groups()
        use = JINJA_VARIABLE_USE.pattern.format(v=re.escape(variable))
        if re.search(use, value[match.end():], re.I):
            refs.append((entity_id, 'jinja'))
    refs += [(m.group(1)+'.'+m.group(2),'jinja') for m in JINJA_DOT.finditer(value)]
    return list(dict.fromkeys(refs))

def scan_all(root,db,global_path=None):
    path=Path(global_path) if global_path else Path(__file__).resolve().parents[1]/'global_configuration.yaml'
    data=yaml.safe_load(path.read_text(encoding='utf-8')) or {}
    db.db.execute('DELETE FROM dependencies')
    count=0
    # Le registre importé conserve déjà le champ id interne dans attributes.
    # unique_id et device_id n'identifient pas une entité de façon globale.
    registry_ids = {}
    for row in db.db.execute(
        "SELECT entity_id, json_extract(attributes, '$.id') AS registry_id "
        "FROM objects WHERE source_file='core.entity_registry' AND entity_id IS NOT NULL"
    ):
        internal_id = row['registry_id']
        if isinstance(internal_id, str) and internal_id:
            registry_ids.setdefault(internal_id, set()).add(row['entity_id'])

    def walk(value,source,filename,location,key=None):
        nonlocal count
        if isinstance(value,dict):
            if ORIGIN in value and 'contenu' in value and len(value) == 2:
                walk(value['contenu'],source,value[ORIGIN],location,key)
                return
            filename = value.get(ORIGIN, filename)
            for k,v in value.items():
                if k not in SKIP or (k in ('condition', 'action') and isinstance(v, (dict, list))):
                    walk(v,source,filename,location+'.'+str(k),k)
        elif isinstance(value,list):
            for i,v in enumerate(value):walk(v,source,filename,f'{location}[{i}]',key)
        else:
            targets = references(value,key)
            if key == 'entity_id' and isinstance(value, str):
                internal_id = value.strip()
                if internal_id in registry_ids or REGISTRY_ID.fullmatch(internal_id):
                    # Un identifiant explicite de forme domaine.nom reste prioritaire.
                    if not targets:
                        candidates = registry_ids.get(internal_id, set())
                        if len(candidates) == 1:
                            targets = [(next(iter(candidates)), 'entity_registry_id')]
                        else:
                            db.error(filename, f"ID interne d'entité non résolu ou ambigu : "
                                     f"{internal_id} ({location})")
            for target,kind in targets:
                cur=db.db.execute('INSERT OR IGNORE INTO dependencies (source_id,target_id,source_file,yaml_path,reference_type) VALUES (?,?,?,?,?)',(source,target,filename,location,kind))
                count+=cur.rowcount
    def canonical(domain,uid,fallback):
        row=db.db.execute('SELECT entity_id FROM objects WHERE domain=? AND (unique_id=? OR config_id=?) AND entity_id IS NOT NULL LIMIT 1',(domain,str(uid),str(uid))).fetchone()
        return row['entity_id'] if row else fallback
    for section,content in data.items():
        if not isinstance(content,(dict,list)):continue
        filename='configuration.yaml'
        if isinstance(content,dict) and 'contenu' in content:
            filename=content.get('fichier_d_origine') or filename
            content=content['contenu']
        if section=='automation' and isinstance(content,list):
            for i,item in enumerate(content):
                item, item_file = unwrap(item, filename)
                if isinstance(item,dict):
                    uid=item.get('id')
                    source = canonical('automation', uid, f'automation_config.{uid}') if uid is not None else f'automation_config.anonymous-{i}'
                    walk(item,source,item_file,f'automation[{i}]')
        elif section=='template' and isinstance(content,list):
            for i,block in enumerate(content):
                block, block_file = unwrap(block, filename)
                if not isinstance(block,dict):continue
                shared = {k:v for k,v in block.items() if k not in (*DOMAINS, ORIGIN)}
                for domain,items in block.items():
                    if domain not in DOMAINS:continue
                    items, domain_file = unwrap(items, block_file)
                    if isinstance(items,dict):items=[items]
                    if not isinstance(items,list):continue
                    for j,item in enumerate(items):
                        item, item_file = unwrap(item, domain_file)
                        if not isinstance(item,dict):continue
                        uid=item.get('unique_id')
                        source=f'template_{domain}.{uid}' if uid else f'template_{domain}_config.anonymous-{i}-{j}'
                        entities=list(db.db.execute(
                            "SELECT * FROM objects WHERE domain=? AND unique_id=? "
                            "AND entity_id IS NOT NULL AND json_extract(attributes,'$.platform')='template'",
                            (domain,str(uid)))) if uid else []
                        if len(entities)==1:
                            # L'entité du registre est l'identité canonique du capteur.
                            # La définition YAML enrichit cet objet au lieu de créer
                            # un second nœud template_sensor.<unique_id>.
                            entity=entities[0]
                            attrs=json.loads(entity['attributes'] or '{}')
                            attrs['yaml_configuration']=item
                            attrs['yaml_shared_configuration']=shared
                            if 'trigger' in block:
                                attrs['yaml_triggers']=block['trigger']
                            attrs['yaml_source_file']=item_file
                            db.db.execute(
                                'UPDATE objects SET attributes=? WHERE object_id=?',
                                (json.dumps(attrs,ensure_ascii=False),entity['object_id']))
                            db.db.execute('DELETE FROM objects WHERE object_id=?',(source,))
                            source=entity['entity_id']
                        walk(shared,source,block_file,f'template[{i}].shared')
                        walk(item,source,item_file,f'template[{i}].{domain}[{j}]')
        elif section in ('script','scene') and isinstance(content,dict):
            for key,item in content.items():
                item, item_file = unwrap(item, filename)
                if isinstance(item,dict):walk(item,f'{section}.{key}',item_file,f'{section}.{key}')
    # Parcourir toutes les entrées de configuration, pas seulement Template.
    # Une entrée filter, par exemple, contient son capteur source dans options.
    # Plusieurs entités peuvent partager la même entrée : chaque entité doit
    # recevoir les références qui la concernent, sans dupliquer les objets.
    for row in list(db.db.execute("SELECT * FROM objects WHERE object_type='config_entry'")):
        attrs = json.loads(row['attributes'] or '{}')
        entry_id = attrs.get('entry_id')
        if not entry_id:
            continue
        entities = list(db.db.execute(
            "SELECT entity_id FROM objects WHERE entity_id IS NOT NULL "
            "AND json_extract(attributes,'$.config_entry_id')=?", (entry_id,)
        ))
        sources = [entity['entity_id'] for entity in entities] or [row['object_id']]
        for source in sources:
            # Les champs options et data peuvent tous deux contenir des entités.
            # Le parcours existant extrait les identifiants directs et Jinja.
            # Il ignore les champs de gestion non fonctionnels du registre.
            for section in ('options', 'data'):
                walk(attrs.get(section) or {}, source, 'core.config_entries',
                     f'config_entry.{entry_id}.{section}')
    db.commit()
    return count
