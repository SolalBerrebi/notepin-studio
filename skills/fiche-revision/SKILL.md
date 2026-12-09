---
name: fiche-revision
description: Fiche de révision dense de 2 à 4 pages à partir d'un cours. Garde seulement ce qui sert à l'examen - définitions, formules, théorèmes, méthodes, pièges - avec un ou deux schémas mémorisables.
order: 50
---

# Fiche de révision

Applique le skill `cours-magistral` pour la lecture et la fidélité, mais vise la compression : l'étudiant doit pouvoir relire la fiche en 10 minutes la veille de l'examen.

## Mise en forme

- Juste après `\notestitle`, passe en deux colonnes pour le corps : `\begin{multicols}{2} ... \end{multicols}` (les figures larges en `figure*` ou hors colonnes).
- Pas de démonstrations, sauf l'idée clé en une ligne si l'enseignant a dit qu'elle tombe à l'examen.
- Une ligne par idée. Formules encadrées (`\boxed{}`) pour les incontournables.
- Encadrés autorisés : `definition`, `theoreme`/`propriete`, `methode`, `attention`. Pas d'`exemple` long : un exemple d'une ligne au plus.
- 2 à 4 pages maximum. Si ça dépasse, coupe d'abord les exemples, puis les remarques.

## Contenu

1. `essentiel` en tête : les 5 points que l'enseignant a présentés comme les plus importants.
2. Une section par grand thème du cours, dans l'ordre du cours.
3. « Pièges classiques » : les erreurs signalées par l'enseignant.
4. « Questions types » : 3 à 6 questions de révision tirées du cours (sans réponse détaillée), signalées comme ajout dans un encadré `ajout`.

## Figure

Un ou deux schémas maximum, choisis pour être mémorisés (la courbe ou l'architecture centrale du cours).
