# Dependency Graph — intégration Home Assistant (HACS)

**Version 1.8.2+2026-12-23_2045 — intégration Home Assistant.**

Explorateur des entités, assistants, automatisations, catégories et dépendances de configuration.

## Installation (dépôt personnalisé HACS)

1. Utiliser ce dépôt GitHub (branche `main`).
2. HACS → menu ⋮ → Dépôts personnalisés → URL de votre dépôt → catégorie **Integration**.
3. Installer « Dependency Graph » et **redémarrer Home Assistant**.
4. Paramètres → Appareils et services → Ajouter une intégration → « Dependency Graph ».
5. Ouvrir **Dépendances** dans la barre latérale, puis cliquer **Analyser**.

Le panneau est réservé aux administrateurs. Il propose recherche, filtres domaine/catégorie,
listes paginées, fiches JSON, dépendances entrantes/sortantes et liens de navigation.

## Mise à jour depuis GitHub sans release (HACS)

Pour tester une nouvelle version du code sans attendre la publication d'une release GitHub :

1. Ouvrir **Outils de développement → Actions** dans Home Assistant.
2. Choisir l'action **Installer une mise à jour** (`update.install`).
3. Dans les cibles, sélectionner l'entité de mise à jour HACS de **Dependency Graph**.
4. Activer le champ **Version** et saisir `main` (branche par défaut, dernière version du code).
5. Exécuter l'action, attendre la fin du téléchargement puis **redémarrer Home Assistant**.
6. Rouvrir le panneau **Dépendances**. Si nécessaire, recharger le navigateur avec Ctrl + F5.
   Cliquer sur **Analyser** pour reconstruire l'index avec la version installée.

La même action peut être exécutée en mode YAML :

```yaml
action: update.install
target:
  entity_id: update.dependency_graph_update
data:
  version: main
```

Adapter l'identifiant de l'entité si nécessaire : utiliser celui de l'entité de mise à jour HACS de Dependency Graph.
HACS accepte aussi une branche publique, un tag ou le SHA complet d'un commit GitHub, même si cette version n'apparaît pas dans la liste des releases du menu de réinstallation. Voir la [documentation HACS sur l'action d'installation](https://hacs.dev/docs/use/entities/update/#install-action).

**Vérifier la version installée :** sous le titre du panneau, la ligne **Version (manifest.json)** indique la version lue dans le fichier manifeste réellement installé. Elle peut être différente du tag de la release GitHub ou de la version affichée par HACS, en particulier après une installation de `main`.

### Nouveautés 1.8.2+2026-12-23_2045

- Affichage de la version du manifeste installé dans l'en-tête du panneau, même avant la première analyse.
- Documentation de la mise à jour HACS depuis une branche ou un commit, sans release GitHub.

### Nouveautés 1.8.1+2026-12-23_2007

- Un répertoire référencé par `!include_dir_*` mais absent (par exemple `/config/themes`) est traité comme vide, avec un avertissement dans les journaux, sans interrompre l'analyse.
- Les erreurs d'accès, les chemins hors configuration et les fichiers YAML invalides restent signalés.

### Nouveautés 1.8.0+2026-12-23_1859

- Le champ de recherche existant interroge le nom, l'identifiant **ou la configuration source** (YAML/Jinja, options des assistants et tableaux de bord inventoriés).
- La colonne SQLite `objects.source_code` contient le code reconstruit, après masquage des champs sensibles. Après mise à jour, cliquer sur **Analyser** pour l'alimenter.
- Coller un fragment, même multiligne : la recherche de code est littérale, insensible à la casse et aux suites d'espaces/retours à la ligne. Les jokers historiques restent disponibles pour le nom et l'identifiant.
- Dans la fiche individuelle, les occurrences du fragment sont mises en gras, de même que les références de dépendance déjà mises en évidence.
- Les directives `!include_dir_*` sont résolues dans les sections YAML prises en charge ; les définitions sans identifiant stable restent consultables sous un identifiant technique, sans prétendre correspondre à une entité HA réelle.
- L'interface et les filtres sont conservés. Les sources Home Assistant restent en lecture seule.

### Nouveautés 1.7.0+2026-12-21_1637

- Première version publiée dans GitHub Releases pour HACS.
- Version majeure.mineure.patch et horodatage de construction au format `AAAA-MM-JJ_HHMM` (Europe/Paris).
- Intègre les corrections de résolution des identifiants internes de la version précédente.

### Nouveautés 1.6.0b3

- Résolution des identifiants internes des entités dans les références YAML via le champ `id` de `core.entity_registry` ; les dépendances utilisent le véritable `entity_id`.
- Les identifiants absents ou ambigus sont signalés sans inventer de lien.
- Correction des filtres optionnels et du nom des vues dans les chemins des tableaux de bord.

### Nouveautés 1.6.0b2

- Les filtres **Dépendance manquante**, **Objet inutile** et **Objet manquant** sont combinés en **OU** : cocher plusieurs cases affiche les objets correspondant à au moins un des critères.
- Un objet manquant est signalé par un triangle rouge seul dans la colonne **État** ; le survol précise son origine.
- Un rappel indique le rechargement forcé du panneau après mise à jour (`Ctrl + F5`).
- L’URL du fichier `panel.js` inclut la version de l’intégration afin d’éviter de réutiliser une ancienne ressource mise en cache.
- Les libellés et infobulles ajoutés sont traduits en français et en anglais.

## Stockage

- Sources : configuration HA active, lecture seule (`configuration.yaml`, `.storage/`).
- Index SQLite : `.storage/dependency_graph.db`.
- YAML assemblé : `.storage/dependency_graph_global.yaml`.
- Aucun add-on Docker, aucune modification des fichiers sources.
- L'analyse est **manuelle** (bouton Analyser), hors boucle événementielle.

## Limites / sécurité

- **Bêta** : les API de panneaux peuvent évoluer selon la version de Home Assistant.
- Les commentaires YAML/Jinja ne sont pas considérés comme dépendances ; les expressions dynamiques restent partiellement non résolues.
- La recherche porte sur les configurations des objets inventoriés, pas sur l'intégralité des fichiers arbitraires de HA. Le YAML est reconstruit (les commentaires YAML et la mise en page originale ne sont pas conservés). Les packages non inventoriés, les macros Jinja externes et les blueprints non développés ne sont pas indexés automatiquement. Les valeurs en clair incluses dans une chaîne de code ne peuvent pas toujours être détectées comme secrets.
- `missing: true` signifie absent de l'inventaire, pas forcément absent du Home Assistant actif.
- Les informations brutes des registres peuvent contenir des métadonnées sensibles ; accès admin obligatoire.
- Cette version n'est **pas encore validée sur une instance Home Assistant réelle**.

## Validation locale du moteur

```bash
python -m unittest discover -s tests -v
```

La suite vérifie la compatibilité des imports du moteur, les données SQLite et le regroupement des liens.


## Version 1.4.0b1 — vérifications UI

- Logo carré (512×512) avec marges, sans étirement. Le panneau embarque son image pour ne pas dépendre d'une URL statique.
- Trois cadres **Objets**, **Catégorie**, **Localisation**, deux listes par cadre.
- Le serveur fournit `floor_areas` pour filtrer les pièces d'un étage.
- Le compteur « Dépend de » ignore les relations organisationnelles.
- La date de dernière analyse est persistée dans SQLite, sans analyse automatique.
- Les chemins des actions et déclencheurs sont affichés à partir de 1.

**Icône HACS :** certaines versions de HACS n'affichent pas les logos locaux de `brand/` dans la liste des dépôts personnalisés. Cela ne peut pas être corrigé par le JavaScript de ce panneau.


## Interface 1.5.0b1

Le panneau s'appelle toujours `frontend/panel.js`. Après la mise à jour HACS,
redémarrer Home Assistant. Le panneau change d’URL JavaScript à chaque version ;
si l’ancien panneau reste affiché, forcer aussi le rechargement du navigateur
avec Ctrl+F5 (Ctrl+Maj+R sous Chrome).
Le détail affiche les automatismes au format YAML reconstruit depuis les
données analysées (pas les commentaires ni la mise en page originale).
Les entités Template liées à une entrée `core.config_entries` affichent les
options de cette seule entrée, sans recopier toutes les entrées du registre.

## Dépendances Lovelace

L'analyse manuelle lit également les configurations des tableaux de bord :
- `.storage/lovelace` et `.storage/lovelace.*` (mode stockage) ;
- `.storage/lovelace_dashboards` (titres et déclarations) ;
- `lovelace.dashboards` de `configuration.yaml` et les fichiers YAML associés ;
- `ui-lovelace.yaml` si le tableau de bord principal est configuré en mode YAML.

Les tableaux de bord apparaissent dans la famille **Dashboards**. Leurs liens vers des
entités sont comptés comme dépendances fonctionnelles. Dans une fiche d'entité,
**Utilisé par** indique le tableau de bord, la vue et le chemin de carte ou badge.
Les références des champs `entity`, `entity_id`, `entities` et certains templates
sont recherchées ; les templates dynamiques ou les stratégies générées ne sont pas
résolus exhaustivement. Le statut `configuration_not_available` signale un tableau
de bord déclaré dont la configuration n'a pas été trouvée. Les fichiers restent en lecture seule.

## Dédoublonnage et interface bilingue

Le scan associe les dashboards stockés sous leur identifiant interne aux
métadonnées correspondantes par `id` / `url_path` (sans déduire de relation
sur la simple ressemblance des noms). Les entrées techniques de helpers et
`core.config_entries` reliées à une entité sont fusionnées avec la fiche
de cette entité après extraction des références. Une entrée sans
correspondance reste consultable.

Le filtre **Objet inutile** (**Unused object**) sélectionne uniquement les
objets dont **Dépend de** et **Utilisé par** valent zéro ; les liens
d'organisation sont aussi pris en compte. L'absence de référence détectée
ne prouve pas qu'une entité peut être supprimée sans risque.

Les traductions du panneau sont dans `frontend/i18n/fr.json` et
`frontend/i18n/en.json`. La langue suit la préférence utilisateur
Home Assistant ; les fichiers de configuration source ne sont jamais modifiés.

## Correspondances et traçabilité

- Les assistants renommés sont rapprochés par leur identifiant stable de stockage (`config_id` / `unique_id`), leur domaine et leur plateforme. Leur `entity_id` actuel est conservé ; les configurations associées sont fusionnées uniquement dans SQLite.
- Les entités Template YAML dépendent explicitement de leur définition, rapprochée par domaine, plateforme et `unique_id`. Les références YAML/Jinja sont portées par la définition.
- Les tables `objects`, `dependencies` et `errors` contiennent `imported_at`, identique à `analyzed_at` (date UTC ISO 8601 de fin d’analyse). La migration SQLite est automatique ; relancer une analyse pour renseigner les anciens objets.
- La branche `Local-Python` est réservée à l’analyse hors ligne en ligne de commande.
