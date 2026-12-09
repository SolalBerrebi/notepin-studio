---
name: seminaire
description: Notes d'un séminaire, d'une conférence ou d'une intervention invitée. Restitue la thèse, l'argumentation, les résultats présentés, les questions-réponses et les références.
order: 40
---

# Séminaire et conférence

Applique le skill `cours-magistral` pour la lecture de la transcription. Une conférence défend une idée : ta note doit la rendre claire et la situer.

## Structure

1. `\notestitle` : en 4e argument, l'intervenant et son affiliation s'ils sont dits.
2. `essentiel` : la thèse en une phrase, puis 3 à 5 points clés.
3. « Contexte et problème » : pourquoi le sujet compte, l'état de l'art évoqué.
4. « Contribution » : l'approche proposée, avec un schéma d'ensemble (TikZ) si une méthode ou une architecture est décrite.
5. « Résultats » : chiffres et comparaisons annoncés, exactement comme dits (tableau `booktabs` si plusieurs). N'invente aucun chiffre ; les valeurs mal entendues → `\flou{}`.
6. « Limites et perspectives » selon l'intervenant.
7. « Questions du public » : chaque échange dans un encadré `question`.
8. « Références citées » : articles, auteurs, outils mentionnés, sous forme de liste (nom + année si dite).

## Ton

Distingue ce que l'intervenant affirme (« selon l'intervenant… ») de ce qui est établi. Ton analyse personnelle, si utile, va dans un `ajout` à la fin (« Lien avec le cours de … » uniquement si CONTEXT.md en parle).
