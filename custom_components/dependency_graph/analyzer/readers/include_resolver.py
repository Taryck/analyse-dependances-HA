"""Résolution de !include, en conservant la provenance des déclarations.

Le marqueur fichier_d_origine est une clé YAML ordinaire, lisible par PyYAML.
Il est ajouté aux objets inclus (pas aux sous-dictionnaires d'actions).
"""
import logging
from pathlib import Path
from stat import S_ISDIR
import yaml

_LOGGER = logging.getLogger(__name__)

ORIGIN = 'fichier_d_origine'


def unwrap(value, filename):
    """Retourne la définition et son fichier, y compris les includes imbriqués."""
    while isinstance(value, dict) and ORIGIN in value and 'contenu' in value and len(value) == 2:
        filename, value = value[ORIGIN], value['contenu']
    if isinstance(value, dict):
        filename = value.get(ORIGIN, filename)
    return value, filename


def load_config(root):
    root = Path(root).resolve()
    active = []

    def load(path):
        path = path.resolve()
        if path in active:
            raise ValueError('Include circulaire : ' + ' -> '.join(map(str, active + [path])))
        if not path.is_relative_to(root):
            raise ValueError(f'Include hors configuration : {path}')
        active.append(path)
        try:
            class Loader(yaml.SafeLoader):
                pass

            def include(loader, node):
                target = (path.parent / loader.construct_scalar(node)).resolve()
                result = load(target)
                source = target.relative_to(root).as_posix()
                # Une seule métadonnée par !include, au niveau de la section.
                # Le contenu garde exactement sa structure initiale sous "contenu".
                return {ORIGIN: source, 'contenu': result}

            def directory(loader, suffix, node):
                folder = (path.parent / loader.construct_scalar(node)).resolve()
                if not folder.is_relative_to(root):
                    raise ValueError(f'Include hors configuration : {folder}')
                # Une inclusion de répertoire absente (ex. frontend/themes)
                # n'empêche pas l'inventaire des autres objets. Conserver les
                # erreurs d'accès et les chemins présents mais non-répertoires.
                try:
                    mode = folder.stat().st_mode
                except FileNotFoundError:
                    _LOGGER.warning('Répertoire include absent, traité comme vide : %s', folder)
                    files = []
                else:
                    if not S_ISDIR(mode):
                        raise ValueError(f'Include : le chemin n’est pas un répertoire : {folder}')
                    files = sorted(p for p in folder.rglob('*.yaml')
                                   if p.is_file() and not any(part.startswith('.')
                                   for part in p.relative_to(folder).parts))
                docs = [(p, load(p)) for p in files]

                def mark(value, file):
                    if isinstance(value, dict):
                        return {**value, ORIGIN: file.relative_to(root).as_posix()}
                    return value

                if suffix == 'merge_list':
                    result = []
                    for file, doc in docs:
                        if doc is None:
                            continue
                        if not isinstance(doc, list):
                            raise ValueError(f'Include merge_list attendu : {file}')
                        result.extend(mark(item, file) for item in doc)
                elif suffix == 'merge_named':
                    result = {}
                    for file, doc in docs:
                        if doc is None:
                            continue
                        if not isinstance(doc, dict):
                            raise ValueError(f'Include merge_named attendu : {file}')
                        result.update({k: mark(v, file) for k, v in doc.items()})
                elif suffix == 'named':
                    result = {file.stem: mark(doc, file) for file, doc in docs}
                elif suffix == 'list':
                    result = [mark(doc, file) for file, doc in docs]
                else:
                    raise ValueError(f'Include_dir inconnu : {suffix}')
                return {ORIGIN: folder.relative_to(root).as_posix(), 'contenu': result}

            Loader.add_constructor('!include', include)
            Loader.add_constructor('!secret', lambda loader, node: '!secret ' + loader.construct_scalar(node))
            Loader.add_multi_constructor('!include_dir_', directory)
            with path.open(encoding='utf-8') as stream:
                return yaml.load(stream, Loader=Loader)
        finally:
            active.pop()

    return load(root / 'configuration.yaml')
