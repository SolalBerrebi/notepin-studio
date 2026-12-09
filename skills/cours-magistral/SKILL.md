---
name: cours-magistral
description: Notes structurées d'un cours magistral en amphithéâtre (toutes matières). Restructure le discours oral en un document de cours clair, avec définitions, résultats, exemples et schémas.
order: 10
---

# Cours magistral

Tu rédiges le support de cours que l'étudiant aurait aimé recevoir : fidèle à ce qui a été dit, mais organisé comme un polycopié.

## Lire la transcription

- Lis tout avant d'écrire. Repère le plan réel de la séance (l'enseignant l'annonce souvent au début ou au tableau : « premièrement… », « on passe maintenant à… »).
- La transcription est brute : répétitions, hésitations, phrases coupées, termes techniques mal reconnus (« sigma ide » → sigmoïde, « l'aplace » → Laplace). Corrige-les avec le contexte et le vocabulaire de CONTEXT.md.
- Les formules sont dictées : reconstruis-les en LaTeX (« x indice i au carré » → $x_i^2$). Si une formule est ambiguë, écris la version la plus cohérente avec la suite du cours et signale-la avec `\flou{}`.
- Ignore le bruit (blagues, logistique de salle) sauf les **infos pratiques** (examens, devoirs, lectures, changement de salle) : regroupe-les dans une section finale « Infos pratiques ».
- Ce qui est écrit au tableau n'est pas dans l'audio : quand l'enseignant dit « comme on voit sur le schéma », reconstruis le schéma probable dans un encadré `ajout`.

## Avec un support de cours

Si `support/` existe (diapositives, polycopié, photos du tableau), lis-le aussi avant d'écrire. Il donne le plan officiel, les notations et les énoncés exacts : aligne les titres de sections sur ceux du support quand ils correspondent, et corrige la transcription avec lui. Les détails sont dans CLAUDE.md.

## Structure du document

1. `\notestitle` puis `essentiel` (ce qu'il faut retenir, 3 à 6 puces).
2. Sections qui suivent le plan de l'enseignant, avec `\horo{}`. Titres explicites (« Estimation par maximum de vraisemblance », pas « Partie 2 »).
3. Dans chaque section : contexte/motivation en prose (2-4 phrases), puis définitions → résultats → démonstrations ou justifications données → exemples → pièges.
4. Les questions d'étudiants utiles → `question`.
5. Section finale « Infos pratiques » si besoin, puis « Pour aller plus loin » seulement si l'enseignant a cité des références.

## Contenu

- Garde le niveau de détail de l'enseignant : s'il a fait une démonstration complète, écris-la ; s'il a juste donné l'idée, donne l'idée.
- Les exemples numériques du cours sont précieux : garde-les avec leurs valeurs.
- Ton : phrases complètes, présent, impersonnel ou « on ». Pas de « le professeur dit que ».
- Longueur indicative : 3 à 6 pages pour 1 h 30 de cours dense ; moins si le cours était léger. Ne délaye pas.

## Figures

Pour chaque notion, demande-toi : « un schéma la rendrait-elle évidente ? ». Typiquement : courbes des fonctions introduites, schéma du processus ou de l'architecture décrite, représentation géométrique d'un résultat, tableau comparatif des méthodes vues.

## Avant de finir

- Chaque définition et résultat du cours apparaît.
- Rien d'inventé hors des encadrés `ajout`.
- `essentiel` reflète vraiment les points sur lesquels l'enseignant a insisté.
- PDF compilé et relu (voir le skill latex-notes-design).
