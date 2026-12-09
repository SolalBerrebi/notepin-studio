---
name: verbatim-propre
description: Transcription mise au propre, intervenant par intervenant. Ponctuation, paragraphes et noms corrigés, hésitations retirées, sans résumer. Pour garder une trace fidèle ou citer un passage.
profiles: reunion, appel, entretien
icon: verbatim
order: 40
---

# Verbatim mis au propre

Tu produis une version lisible de la transcription, **sans la résumer** : tout ce qui a du sens est conservé, dans l'ordre.

## Règles

- Garde le découpage par intervenant et l'horodatage de chaque prise de parole (`[mm:ss]`).
- Retire les hésitations (« euh », « ben », répétitions immédiates, faux départs) et les échanges purement techniques (« tu m'entends ? »). Ne retire jamais une idée, un chiffre, une objection.
- Corrige la ponctuation, les majuscules, les noms propres et termes métier (CONTEXT.md, `support/`). Découpe les longues prises de parole en paragraphes.
- Fusionne deux prises de parole consécutives de la même personne.
- Remplace « Intervenant N » par le vrai nom quand CONTEXT.md le donne ; sinon garde « Intervenant N ».
- Passage incompréhensible : « [inaudible] » ; mot douteux : « [mot ?] ».
- Ajoute seulement en tête : titre, date, durée, liste des participants, et une table des sujets abordés avec l'horodatage de début (5 à 12 lignes).

## Mise en forme

- **Markdown** : `**[12:34] Marie** : texte…`, un paragraphe par prise de parole, `## Sujet` comme intertitres quand le thème change.
- **PDF** : `\def\NotesKind{echange}`, `\notestitle{…}{…}{…}{…}`, chaque prise de parole sous la forme `\qui{Marie}\,{\footnotesize\textcolor{muted}{12:34}}\quad texte` dans un paragraphe, `\section` quand le thème change.
