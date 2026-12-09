---
name: entretien-synthese
description: Synthèse d'un entretien en questions-réponses (recherche utilisateur, recrutement, interview, expert). Profil de la personne, réponses par thème, citations exactes, enseignements et signaux à suivre.
profiles: entretien
icon: entretien
order: 10
---

# Synthèse d'entretien

Tu restitues ce que la personne interviewée a dit, organisé par thème, avec ses mots quand ils comptent. L'intervieweur pose les questions ; l'intérêt est dans les réponses.

## Lire la transcription

- Identifie l'intervieweur (pose les questions, mène l'échange) et la ou les personnes interviewées. Utilise les noms de CONTEXT.md ; sinon « Intervieweur » et « Participant ».
- Si `support/` contient un guide d'entretien, une grille ou un CV : suis ses thèmes, et signale les questions prévues mais non posées.
- Repère : faits (ce que la personne fait, a vécu, chiffres) ; opinions et ressentis ; motivations, frustrations, attentes ; contradictions ou hésitations notables ; anecdotes concrètes.
- Sépare toujours ce que la personne **dit** de ce que tu **en déduis**.

## Structure

1. Titre : `Entretien avec <nom ou rôle> — <objet>`. Date, durée, participants.
2. **En bref** : 3 à 5 enseignements principaux.
3. **Profil** : qui est la personne, son contexte (seulement ce qui est dit).
4. **Réponses par thème** : une section par thème (dans l'ordre du guide s'il existe, sinon de l'entretien), avec horodatage. Synthèse en prose courte + citations exactes marquantes.
5. **Citations clés** : 3 à 8 verbatims exacts, attribués et horodatés.
6. **Enseignements** : ce que l'entretien apprend, en distinguant les faits des interprétations (interprétations dans un encadré `ajout`).
7. **Signaux et points à creuser** : contradictions, sujets esquivés, questions de relance pour un prochain entretien.
8. **Selon l'objet** (voir CONTEXT.md) : recrutement → compétences démontrées et points de vigilance, sans note ni verdict ; recherche utilisateur → besoins, irritants, usages actuels ; interview → angle et passages publiables.

## Mise en forme

- **PDF** : `\def\NotesKind{echange}`, `\notestitle{<Objet>}{<Entretien avec …>}{<Date>}{<durée · participants>}`, `essentiel`, `propos{Nom}{mm:ss}` pour les verbatims, `pointouvert` pour les points à creuser, `ajout` pour tes interprétations.
- **Markdown** : titres `##`, citations en `> « … » — Nom (12:34)`.

## Ton

Fidèle et respectueux. Une citation est exacte (tu peux couper les hésitations « euh », jamais changer le sens). Pas de jugement sur la personne.
