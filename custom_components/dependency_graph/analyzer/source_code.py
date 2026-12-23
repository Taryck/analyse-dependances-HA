"""Recherche littérale dans la configuration fonctionnelle des objets."""
import json
import re
import yaml

from .readers.include_resolver import ORIGIN

SENSITIVE = re.compile(
    r'(password|passwd|secret|token|api_key|access_key|private_key|client_secret|authorization|credential)',
    re.I,
)


def redact(value):
    """Ne pas indexer les valeurs des champs sensibles ni les exposer à l'UI."""
    if isinstance(value, dict):
        return {k: '[MASQUÉ]' if SENSITIVE.search(str(k)) else redact(v)
                for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v) for v in value]
    return value


def clean_source(value):
    """Retire les métadonnées internes du résolveur, pas le code utilisateur."""
    if isinstance(value, dict):
        if ORIGIN in value and 'contenu' in value and len(value) == 2:
            return clean_source(value['contenu'])
        return {k: clean_source(v) for k, v in value.items() if k != ORIGIN}
    if isinstance(value, list):
        return [clean_source(v) for v in value]
    return value


class SourceDumper(yaml.SafeDumper):
    """Garde les gabarits Jinja lisibles et sans échappement des guillemets."""


def _represent_string(dumper, value):
    style = '|' if '\n' in value or any(t in value for t in ('{{', '{%', '{#')) else None
    return dumper.represent_scalar('tag:yaml.org,2002:str', value, style=style)


SourceDumper.add_representer(str, _represent_string)


def dump_source(value):
    return yaml.dump(redact(clean_source(value)), Dumper=SourceDumper,
                     allow_unicode=True, sort_keys=False, width=4096).rstrip()


def normalize(value):
    """Recherche insensible à la casse, aux retours à la ligne et aux indentations."""
    return re.sub(r'\s+', ' ', (value or '').strip()).lower()


def configuration_for(row, attrs):
    """Sélectionne le code, plutôt que les métadonnées du registre des entités."""
    config = {}
    if 'yaml_configuration' in attrs:
        config.update(attrs.get('yaml_shared_configuration') or {})
        if 'yaml_triggers' in attrs and 'trigger' not in config:
            config['trigger'] = attrs['yaml_triggers']
        item = attrs['yaml_configuration']
        collisions = {k: v for k, v in config.items() if k in item}
        config.update(item)
        if collisions:
            config['shared_configuration'] = collisions
    elif row['source_type'] == 'yaml' and row['domain'] != 'dashboard':
        config.update(attrs.get('yaml_shared_configuration') or {})
        item = {k: v for k, v in attrs.items() if k != 'yaml_shared_configuration'}
        collisions = {k: v for k, v in config.items() if k in item}
        config.update(item)
        if collisions:
            config['shared_configuration'] = collisions
    if row['domain'] == 'dashboard':
        return attrs.get('dashboard_configuration')
    entry = attrs.get('config_entry_configuration')
    if row['object_type'] == 'config_entry':
        entry = attrs
    if entry:
        settings = {'data': entry.get('data') or {}, 'options': entry.get('options') or {}}
        if config:
            config['config_entry_configuration'] = settings
        else:
            config = settings
    if attrs.get('helper_configuration'):
        config.update(attrs['helper_configuration'])
    elif row['object_type'] == 'helper' and not config:
        config.update(attrs)
    return config or None


def index_sources(db):
    """Reconstruit la colonne après rapprochement des identifiants HA."""
    rows = db.db.execute('SELECT * FROM objects')
    for row in rows:
        attrs = json.loads(row['attributes'] or '{}') or {}
        config = configuration_for(row, attrs)
        code = dump_source(config) if config else None
        db.db.execute('UPDATE objects SET source_code=? WHERE object_id=?',
                      (code, row['object_id']))
