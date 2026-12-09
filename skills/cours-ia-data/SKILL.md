---
name: cours-ia-data
description: Notes d'un cours d'IA, de machine learning, de data ou d'informatique. Met en avant modèles, algorithmes (pseudo-code), complexité, code et schémas d'architecture.
order: 15
---

# Cours d'IA, data et informatique

Applique d'abord tout le skill `cours-magistral` (lecture de la transcription, structure, fidélité). Ce skill ajoute ce qui compte pour un cours technique.

## Pour chaque modèle ou méthode présenté

Organise l'information dans cet ordre quand le cours le permet :

1. **Problème** : entrée, sortie, hypothèses (supervisé ? données i.i.d. ? taille ?).
2. **Modèle** : forme mathématique, paramètres, ce qu'on apprend → `definition`.
3. **Apprentissage** : fonction de coût / objectif, méthode d'optimisation, gradient si dérivé en cours → `proposition` + `demonstration`.
4. **Algorithme** : pseudo-code dans `algorithm` (algorithm2e) si l'enseignant a décrit les étapes.
5. **Complexité** en temps et mémoire si mentionnée (notation $O(\cdot)$, en fonction de $n$, $d$, …).
6. **Hyperparamètres** et leur effet ; **limites** et cas d'échec → `attention`.
7. **Code** : si l'enseignant a montré ou dicté du code, `lstlisting` (Python par défaut), court et commenté.

## Figures attendues

- Architecture (réseau, pipeline de données, encodeur/décodeur) : boîtes `np/box` + flèches, dimensions des tenseurs en `np/label`.
- Fonctions de coût, activations, courbes d'apprentissage : `pgfplots`.
- Frontières de décision, projections, géométrie (PCA, SVM, k-means) : TikZ en 2D avec points et droites.
- Arbres de décision, graphes, automates : `np/node` ou `forest`.
- Tableau comparatif des méthodes vues (biais/variance, coût, interprétabilité) : `booktabs`.

## Termes techniques

Garde le vocabulaire anglais courant quand l'enseignant l'utilise (*dropout*, *batch*, *embedding*), en italique à la première occurrence, avec la traduction française si elle a été donnée. Écris les noms propres correctement (Adam, Kullback–Leibler, Bellman, Transformer).
