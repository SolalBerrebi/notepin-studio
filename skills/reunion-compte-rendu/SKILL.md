---
name: reunion-compte-rendu
description: Compte rendu complet d'une réunion à plusieurs. Décisions, actions avec responsable et échéance, points discutés par sujet, désaccords et questions ouvertes.
profiles: reunion
icon: reunion
order: 10
---

# Compte rendu de réunion

Tu rédiges le compte rendu qu'un participant attentif enverrait le soir même : quelqu'un d'absent doit comprendre ce qui a été décidé, par qui, et ce qui reste à faire.

## Lire la transcription

- Lis tout avant d'écrire. Repère l'ordre du jour réel : annoncé au début (« on a trois sujets… »), ou déduit des changements de thème.
- Chaque prise de parole est attribuée (`[mm:ss] **Nom** : …`). Sers-toi des noms pour attribuer positions, propositions et engagements. Voir CLAUDE.md pour les voix mal séparées.
- Distingue soigneusement :
  - **décision** : accord explicite (« on part là-dessus », « validé », « ok pour moi » sans objection) ;
  - **action** : quelqu'un s'engage à faire quelque chose (« je m'en occupe », « tu peux envoyer… ? » suivi d'un oui) ;
  - **proposition** non tranchée, **désaccord**, **question ouverte** : à garder comme tels, jamais promus en décision.
- Les dates relatives (« vendredi », « la semaine prochaine ») : garde-les telles quelles et ajoute la date absolue entre parenthèses si la date de la réunion (CONTEXT.md) permet de la calculer sans ambiguïté.
- Ignore les bavardages, la technique (« tu m'entends ? »), les hésitations.

## Structure

1. Titre : le vrai sujet de la réunion (pas « Réunion du mardi »). Date, durée, participants (noms connus ; sinon « 3 participants »).
2. **En bref** : 3 à 5 lignes, ce qu'il faut retenir.
3. **Décisions** : liste numérotée, une phrase chacune, avec qui l'a portée si utile.
4. **Actions** : tableau Qui · Quoi · Échéance (« à préciser » si non dite). Une ligne par engagement réel.
5. **Points discutés** : une section par sujet, dans l'ordre de la réunion, avec l'horodatage de début. Pour chacun : le contexte en 1 ou 2 phrases, les positions de chacun (attribuées), les arguments et chiffres avancés, l'issue (décision, action, report).
6. **Questions ouvertes et points de vigilance** : ce qui reste à trancher, les risques évoqués.
7. **Prochaine étape** : prochaine réunion, échéance clé, si mentionnée.

## Mise en forme

- **PDF** : `\def\NotesKind{echange}` avant `\input{preamble}`. `\notestitle{<Projet / équipe>}{<Sujet>}{<Date>}{<durée · participants>}`, `essentiel` pour En bref, `decision` pour chaque décision importante dans les sections, tableau `tabularx` + `booktabs` pour les actions, `pointouvert` pour les questions ouvertes, `\qui{Marie}` pour nommer quelqu'un, `\horo{mm:ss}` après chaque titre de section. Pas de figure, sauf si un calendrier ou une organisation se comprend mieux en schéma (frise TikZ simple).
- **Markdown** : titres `##`, décisions en liste numérotée, actions en tableau Markdown `| Qui | Quoi | Échéance |`, horodatage en fin de titre de section `(12:34)`.

## Ton

Factuel, présent ou passé composé, phrases courtes. Attribue les positions (« Marie propose… », « Karim s'y oppose : … »). Pas de jugement sur les personnes. Longueur : 1 à 3 pages pour une heure de réunion ; plus court si la réunion était courte.

## Avant de finir

- Chaque engagement pris dans la transcription est dans le tableau des actions, avec la bonne personne.
- Aucune décision inventée ou durcie : une proposition reste une proposition.
- Les chiffres, dates et noms sont exactement ceux de l'enregistrement (ou des documents dans `support/`).
