# Utilisation

Ouvrir « Dépendances » dans la barre latérale. Cliquer **Analyser** pour lire les fichiers
Home Assistant et créer l'index. Filtrer par domaine, portée de catégorie ou recherche.
Cliquer sur un objet pour consulter les propriétés, sa configuration et ses relations.
Cliquer sur un identifiant dans « Dépend de » ou « Utilisé par » pour naviguer.
Le symbole ⚠ indique une référence absente de l'inventaire.

L'analyse ne modifie pas les entités, les automatisations ou les helpers.

La même recherche accepte un fragment de code YAML/Jinja. Les retours à la ligne et
les suites d'espaces sont normalisés pour la comparaison ; la fiche met les
occurrences en gras. Après mise à jour, relancer **Analyser** pour remplir le code
source dans la base.
