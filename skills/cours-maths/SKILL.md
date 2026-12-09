---
name: cours-maths
description: Notes d'un cours de mathématiques ou de théorie (probabilités, analyse, algèbre, optimisation). Rédaction rigoureuse définition–théorème–démonstration, notations cohérentes, preuves reconstruites.
order: 20
---

# Cours de mathématiques

Applique d'abord le skill `cours-magistral` pour la lecture de la transcription et la fidélité. Ici, la rigueur passe avant tout.

## Rédaction

- Structure classique : `definition` → `proposition`/`theoreme` → `demonstration` → `exemple`/contre-exemple → `remarque`.
- Énoncés complets : quantificateurs, hypothèses (« soit $f$ continue sur $[a,b]$… »), conclusion. Si l'enseignant a omis une hypothèse à l'oral mais qu'elle est nécessaire, ajoute-la et signale-le dans une `remarque` courte.
- Démonstrations : reconstruis le raisonnement dicté étape par étape dans `align*`, avec la justification de chaque passage en fin de ligne (`\quad\text{(Cauchy–Schwarz)}`). Si l'enseignant a sauté des étapes « laissées en exercice », écris « Laissé en exercice en cours » et, seulement si c'est court, propose la preuve dans un `ajout`.
- Notations : fixe-les dès le début (section « Notations » si plus de 3 objets) et garde-les identiques partout, même si l'oral varie.
- Numérote les équations auxquelles tu renvoies (`\label` + `\eqref`) et les résultats (`\cref`).

## Formules dictées

L'oral est ambigu : « un sur n somme de i égale un à n de x i » → $\frac1n\sum_{i=1}^n x_i$. Vérifie la cohérence des dimensions, des indices et des bornes avec le reste du cours. En cas de doute réel, `\flou{}`.

## Figures

Représente ce qui se dessine : graphe d'une fonction et de sa tangente, suite qui converge, domaine d'intégration, densités de lois, ensembles et applications (diagrammes), géométrie euclidienne, diagrammes commutatifs (`tikz-cd`).

## Fin de document

Ajoute une section « Résultats à connaître » qui liste les énoncés principaux par leur numéro et leur nom (pas les démonstrations), puis les éventuels exercices conseillés.
