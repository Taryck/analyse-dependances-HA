# 1.8.2+2026-12-23_2045

- Affichage de la version de `manifest.json` installé dans l'en-tête du panneau, indépendamment de la release HACS et de l'état de la base SQLite.
- Documentation de la procédure de mise à jour HACS sans release GitHub.

# 1.8.1+2026-12-23_2007

- Correction de la régression qui bloquait l'analyse lorsqu'un répertoire `!include_dir_*` était absent.
- Les quatre variantes d'inclusion de répertoire conservent leur type vide respectif (liste ou dictionnaire), avec avertissement.
- Quatre tests de non-régression, dont une analyse complète sans répertoire themes.

# 1.8.0+2026-12-23_1859

- Ajout de `objects.source_code` et migration SQLite automatique ; indexation lors de l'analyse manuelle.
- Recherche unifiée nom/identifiant/code, fragments multilignes, mise en gras des occurrences dans la fiche.
- Conservation des configurations Lovelace, des blocs Template partagés et des définitions sans identifiant ; résolution des includes de répertoire dans les sections prises en charge.
- Tests du moteur, de la migration et du surlignage JavaScript.

# 1.7.0+2026-12-21_1637

- Première publication GitHub Releases pour HACS.
- Nouvelle convention de version : majeure.mineure.patch+AAAA-MM-JJ_HHMM (Europe/Paris).
- Reprend les corrections de la version 1.6.0b3.

# 1.6.0b3

- Résolution des identifiants internes des entités dans les actions, déclencheurs et conditions YAML via le champ `id` de `core.entity_registry`, sans confusion avec `device_id` ni `unique_id`.
- Signalement des références internes absentes ou ambiguës ; conservation des chemins et des liens inverses.
- Correction des filtres optionnels non renseignés et du libellé des vues Lovelace.
- Tests de régression du moteur et mise à jour des contrats de tests multi-sélection.

# 1.6.0b1

- Analyse Jinja : résolution des variables définies par `{% set s = 'entity_id' %}` puis utilisées dans `is_state(s, ...)` ou `states[s]`. Corrige la dépendance de `sensor.ballon_duree_250` vers `binary_sensor.ballon_250_en_marche`.
- Recherche multi-mots ordonnée : `chauffage temps` correspond à `chauffage*temps`, dans l'identifiant ou le nom.
- Filtres multi-sélection : famille, domaine, type et nom de catégorie, étage et pièce. OU dans un même filtre, ET entre filtres.
- Nouveau filtre Mesure : classe `device_class` et unité `unit_of_measurement` liées, issues des états courants de Home Assistant.
- Tests de régression pour les variables Jinja, les sélections multiples, la recherche et les mesures.
- Le logo unique et toutes les versions précédentes du journal sont conservés.

# 1.5.1b3

- Reconnaissance de `options.source` comme référence directe, notamment pour les assistants `utility_meter`.
- Ajout d'un test de régression pour `statistics.options.entity_id` et `utility_meter.options.source`, couvrant les liens fonctionnels et leurs compteurs.
- Diagnostic de l'icône HACS : problème de résolution des marques locales côté HACS (voir hacs/integration#5402 et #5223). Le fichier unique `brand/icon.png` est conservé, sans duplication.

# 1.5.1b2

- Suppression des trois copies identiques du logo : un seul PNG conservé dans `brand/icon.png`.
- Le panneau utilise directement ce fichier par une route statique dédiée.
- Aucun changement dans l'analyse des dépendances ; historique précédent conservé.

# 1.5.1b1

- Association de toutes les entrées `core.config_entries` via `config_entry_id`, indépendamment du domaine.
- Affichage des options et données de configuration pertinentes, avec masquage des secrets.
- Extraction des dépendances depuis `options` et `data` pour toutes les entités associées.
- Tests de régression couvrant Filter, Template, partage d’entrée et masquage.
