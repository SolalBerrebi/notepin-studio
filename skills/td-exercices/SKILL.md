---
name: td-exercices
description: Notes d'une séance de TD ou de correction d'exercices. Produit pour chaque exercice l'énoncé reconstitué, la correction pas à pas, la méthode réutilisable et les erreurs fréquentes.
order: 30
---

# TD et exercices corrigés

Applique le skill `cours-magistral` pour la lecture de la transcription. En TD, l'énoncé est souvent sur la feuille et pas dans l'audio : reconstitue-le à partir de ce qui est dit.

## Pour chaque exercice

```latex
\section{Exercice 2 — <sujet>}\horo{18:40}
\begin{remarque}[Énoncé (reconstitué)] ... \end{remarque}
<correction en étapes numérotées>
\begin{methode}[À retenir] la démarche réutilisable \end{methode}
\begin{attention} l'erreur que l'enseignant a signalée \end{attention}
```

- Énoncé : écris ce qu'on peut déduire avec certitude ; marque les parties incertaines avec `\flou{énoncé partiel}`. Si l'étudiant a mis l'énoncé dans ses consignes (CONTEXT.md), utilise-le tel quel.
- Correction : étapes numérotées (`enumerate`), calculs complets dans `align*`, résultat final mis en évidence (`\boxed{}`).
- Quand plusieurs méthodes ont été évoquées, présente celle de l'enseignant d'abord, l'autre ensuite.
- Si un exercice n'a pas été corrigé jusqu'au bout, arrête-toi où l'enseignant s'est arrêté et écris « Fin de la correction non traitée en séance ».

## Figures

Une figure quand l'exercice est visuel : géométrie, graphe de fonction, arbre de probabilités, schéma de circuit, tableau de variations (TikZ), table de vérité.

## Fin de document

Section « Méthodes de la séance » : la liste des encadrés `methode`, en une ligne chacun. C'est ce que l'étudiant relira avant l'examen.
