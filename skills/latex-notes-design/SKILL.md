---
name: latex-notes-design
description: Mise en page LaTeX des notes Notepin Studio (cours, réunions, appels, entretiens) : préambule, encadrés, horodatage, figures TikZ/pgfplots. À utiliser pour toute note produite au format PDF.
---

# Mise en page des notes (LaTeX)

`preamble.tex` est déjà à la racine du dossier : ne le modifie pas, ne le recopie pas. `example.tex` (dans ce skill) montre un rendu complet : lis-le une fois pour voir le style attendu.

## Squelette

```latex
\documentclass[11pt,a4paper]{article}
\def\NotesLanguage{french}      % ou english selon CONTEXT.md
\input{preamble}
\begin{document}
\notestitle{<Matière>}{<Titre de la séance>}{<Date en toutes lettres>}{<Séance n · durée · enseignant si connu>}

\begin{essentiel} ... 3 à 6 puces ... \end{essentiel}

\section{...}\horo{02:15}
...
\end{document}
```

- Le titre de séance se déduit du contenu (pas « Cours du lundi ») : le vrai sujet traité.
- `\horo{mm:ss}` place l'horodatage dans la marge, juste après un `\section` ou `\subsection`. Prends l'heure de début du bloc `## [mm:ss – mm:ss]` de transcript.md où commence cette partie (précision de ±10 min : c'est un repère pour réécouter). Si la transcription est découpée en prises de parole (`[mm:ss] **Nom** : …`), prends l'heure exacte de la prise de parole où commence la partie.
- Réunion, appel, entretien : ajoute `\def\NotesKind{echange}` juste avant `\input{preamble}` (libellés « En bref », « Complément (ajouté, pas dit pendant l'échange) »). Dans `\notestitle`, le 1er argument est le projet ou l'interlocuteur, le 4e la durée et les participants.
- `\flou{passage peu clair à 34:10}` signale un passage inaudible ou ambigu.

## Encadrés disponibles

| Environnement | Quand |
|---|---|
| `definition[titre]` | définition formelle annoncée par l'enseignant (numérotée) |
| `theoreme`, `proposition`, `lemme`, `corollaire` `[titre]` | résultats (numérotés) |
| `propriete[titre]` | propriété courte, non numérotée |
| `demonstration[idée]` | preuve ; juste après le résultat |
| `exemple[titre]` | exemple ou application du cours |
| `methode[titre]` | recette, démarche type, « comment faire » |
| `intuition` | l'explication avec les mains donnée par l'enseignant |
| `attention` | piège, erreur fréquente, point sur lequel l'enseignant insiste |
| `remarque` | précision, digression utile |
| `question` | question d'un étudiant et réponse de l'enseignant |
| `ajout[titre]` | **tout ce que tu ajoutes toi-même** (rappel, schéma explicatif, intuition non dite) |
| `essentiel` | synthèse en tête de document (3 à 6 puces) |
| `decision` | décision prise en réunion ou en appel |
| `action[Qui · échéance]` | engagement de quelqu'un (une action par encadré ; pour une liste, préfère un tableau) |
| `pointouvert` | question restée sans réponse, point à trancher |
| `propos{Nom}{mm:ss}` | citation exacte d'un intervenant (2e argument vide `{}` si pas d'horodatage) |

Dans le texte, `\qui{Marie}` met en valeur le nom d'un intervenant.

N'imbrique pas d'encadrés. Un encadré = une idée ; le texte courant relie les idées.

## Figures

Une figure doit faire comprendre quelque chose, jamais décorer. Vise une figure par notion difficile, souvent 2 à 6 par séance.

| Notion | Outil |
|---|---|
| fonction, courbe, loi de probabilité, convergence | `pgfplots` avec `np/axis` |
| processus, pipeline, architecture, algorithme | TikZ : `np/box=<couleur>`, `np/arrow`, `positioning` |
| graphe, réseau de neurones, automate, arbre | TikZ : `np/node`, `np/arrow` ; `forest` pour les arbres |
| géométrie, vecteurs, projections | TikZ en coordonnées, `np/hl` pour l'élément clé |
| diagramme commutatif | `tikz-cd` |
| tableau de comparaison | `tabularx` + `booktabs` |
| données numériques réelles | `pgfplots` avec `\addplot table`, ou `python3` → `figures/*.pdf` (matplotlib) seulement si indispensable |

Styles fournis : couleurs `accent`, `c1`…`c5`, `muted`, `ink` ; styles TikZ `np/box=<couleur>`, `np/node=<couleur>`, `np/arrow`, `np/dashed`, `np/hl`, `np/label`, `np/brace` ; style pgfplots `np/axis` (plus `np/dashed`, `np/hl` dans les tracés).

Règles : largeur ≤ `0.85\linewidth`, `\centering`, une légende (`\caption`) qui dit ce qu'il faut voir, placement `[h]` ou `[ht]`. Ne mets des valeurs numériques dans une figure que si elles viennent du cours ou d'un calcul exact.

## Support de cours (si `support/` existe)

- Page d'un PDF : `\includegraphics[page=7,width=0.8\linewidth]{support/cours.pdf}` dans une `figure`, légende « Diapositive 7 du support ». À réserver aux schémas trop riches pour être redessinés ; un schéma simple se redessine en TikZ avec les styles `np/…`.
- Photo du tableau : `\includegraphics[width=0.7\linewidth]{support/photo.jpg}`, seulement si elle est lisible ; sinon redessine.
- Renvoi vers une diapositive dans la marge : `\marginnote{\scriptsize diapo 7}` à côté du passage concerné.

## Maths et code

Raccourcis : `\R \N \Z \Q \C \Esp \Prob \Var \Cov \argmin \argmax \tr \abs{} \norm{} \ps{u}{v} \dd \transp \vect{}`. `mathtools` est chargé. Unités : `\qty{3}{\milli\second}`, nombres : `\num{12345,6}`.
Code : `\begin{lstlisting}[language=Python] ... \end{lstlisting}` (pas d'accents dans le code). Pseudo-code : environnement `algorithm` d'algorithm2e (mots-clés déjà traduits).

## Vérification

1. Compile avec la commande donnée dans CLAUDE.md jusqu'à zéro erreur (`tail -n 40 notes.log` en cas d'échec).
2. Relis `notes.pdf` avec l'outil Read (les pages s'affichent en image) : figures lisibles, pas de chevauchement de texte, pas de débordement dans la marge, encadrés bien coupés.
3. Corrige et recompile si besoin.
