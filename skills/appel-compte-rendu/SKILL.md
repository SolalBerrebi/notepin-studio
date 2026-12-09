---
name: appel-compte-rendu
description: Compte rendu d'un appel (client, partenaire, fournisseur, candidat). Contexte, besoins exprimés, réponses apportées, engagements de chaque côté, prochaine étape, et un brouillon d'e-mail de suivi.
profiles: appel
icon: appel
order: 10
---

# Compte rendu d'appel

Tu rédiges la note que l'utilisateur garde après un appel et qu'il pourrait transmettre à un collègue : ce que veut l'interlocuteur, ce qui a été répondu, qui fait quoi ensuite.

## Lire la transcription

- Un appel oppose souvent deux côtés : l'utilisateur (et ses collègues) et l'interlocuteur. Identifie qui est qui avec les participants de CONTEXT.md et le contenu (qui présente son offre, qui pose ses besoins).
- La qualité audio d'un appel est variable : les noms propres, chiffres et montants sont les plus exposés aux erreurs. Corrige avec le vocabulaire et `support/` ; sinon signale avec « [à vérifier] ».
- Repère : la raison de l'appel, les besoins ou problèmes exprimés (avec les mots de l'interlocuteur quand ils sont forts), les objections, les chiffres (budget, volumes, délais), les engagements des deux côtés, la prochaine étape convenue.

## Structure

1. Titre : `Appel avec <interlocuteur / société> — <sujet>`. Date, durée, participants avec leur rôle si connu.
2. **En bref** : 2 à 4 lignes. L'issue de l'appel en premier.
3. **Contexte** : pourquoi cet appel, où en était la relation (si dit).
4. **Ce que dit l'interlocuteur** : besoins, situation actuelle, contraintes, critères de décision, objections. Courtes citations exactes quand elles portent du sens.
5. **Ce que nous avons répondu / proposé**.
6. **Chiffres et informations clés** : budget, volumes, dates, noms d'outils ou de concurrents cités (tableau si plusieurs).
7. **Engagements** : de notre côté / de leur côté, avec échéance (« à préciser » si non dite).
8. **Prochaine étape** : ce qui a été convenu (rendez-vous, envoi, décision attendue).
9. **Brouillon d'e-mail de suivi** : court, cordial, reprend les engagements et la prochaine étape, dans la langue de l'appel. Uniquement ce qui a été dit, sans promesse nouvelle.

## Mise en forme

- **Markdown** (format conseillé pour un appel) : titres `##`, listes, tableau `| Qui | Quoi | Échéance |`, citations en `> « … » — Nom`, l'e-mail dans un bloc de citation.
- **PDF** : `\def\NotesKind{echange}` avant `\input{preamble}`, `\notestitle{<Interlocuteur>}{<Sujet>}{<Date>}{<durée · participants>}`, `essentiel`, `propos{Nom}{mm:ss}`, `action[Qui · échéance]`, `decision`, et l'e-mail dans un `remarque[Brouillon d'e-mail de suivi]`.

## Ton

Précis, neutre, orienté suite à donner. Une page en général ; deux si l'appel était long et dense.
