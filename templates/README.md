# Gabarits LaTeX

Chaque fichier `.tex` de ce dossier apparaît dans le menu « Gabarit » de Notepin Studio.

Quand tu choisis un gabarit, il est copié en `template.tex` dans le dossier de travail de la note, et Claude s'en sert comme base de `notes.tex` : il garde ton préambule et tes commandes, et remplace le contenu d'exemple.

Deux façons d'écrire un gabarit :

1. **Partir du style Notepin** (recommandé) : fais `\input{preamble}` puis surcharge ce que tu veux (couleurs, polices, en-têtes). Exemple : `impression-noir-et-blanc.tex`.
2. **Ton propre préambule complet** : colle ton gabarit habituel tel quel. Claude utilisera tes environnements à la place des encadrés Notepin ; mets un petit exemple de chaque environnement dans le corps pour qu'il comprenne lesquels utiliser.

Pour changer le style par défaut de toutes les notes, modifie `skills/latex-notes-design/preamble.tex`.
