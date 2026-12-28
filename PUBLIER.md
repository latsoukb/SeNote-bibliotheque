# Publier dans la Bibliothèque de SeNote

Ce dépôt alimente la **Bibliothèque** de SeNote : fascicules, livres, devoirs, annales et documents que les élèves parcourent par matière et par niveau, puis téléchargent dans leurs cahiers.

## La règle

**Aucun document sans source et licence.** Le script `scripts/valider.mjs` le vérifie à chaque poussée. Si la vérification échoue, rien n'est mis en ligne.

Licences admises (`licence.type`) :

| Type | Quand | Champ obligatoire |
|---|---|---|
| `oeuvre-auteur` | Tu l'as écrit, ou son auteur te le confie pour SeNote. | `detail` : qui l'a écrit |
| `autorisation-ecrite` | L'ayant droit (auteur, éditeur, établissement) a donné son accord par écrit. | `detail` : qui a autorisé, quand, et où l'accord est conservé |
| `creative-commons` | Le document est publié sous licence Creative Commons. | `version` : par exemple « CC BY-SA 4.0 » ; respecter l'attribution |
| `sujet-officiel` | Sujet d'examen officiel (BFEM, bac). | `detail` : organisme, session, conditions de réutilisation vérifiées |

**À ne jamais publier** : un manuel scolaire scanné, un document d'un site payant, ou un corrigé d'éditeur sans son autorisation écrite.

**Annales** : avant de publier en nombre des sujets officiels, vérifier auprès de l'organisme (par exemple l'Office du Bac) qu'il autorise leur republication, et noter la réponse dans `detail`.

**Documents payants** : un contrat avec l'éditeur est obligatoire avant toute mise en ligne. Ils restent masqués dans l'application tant que le paiement n'existe pas.

## Ajouter un document

1. Placer le PDF dans `documents/`. Nom en minuscules avec des tirets, par exemple `maths-3e-equations.pdf`. 95 Mo au plus ; un document de quelques Mo est plus confortable sur les tablettes.
2. Ajouter une entrée dans `catalogue.json` (copier une entrée existante) :
   - `id` : le nom du fichier sans `.pdf` ;
   - `type` : `fascicule`, `livre`, `devoir`, `annale` ou `document` ;
   - `matiere` : un identifiant de la liste `matieres` ;
   - `niveaux` : parmi `6e`, `5e`, `4e`, `3e`, `2nde`, `1re`, `tle` ; `series` (lycée) parmi `L`, `S1`, `S2`, `S3`, `Autre` ;
   - `pages` et `taille` (en octets : `stat -f %z fichier.pdf` sur Mac) ;
   - `source`, `lien` (page d'origine, en https), `licence`, `prix`, `publiePar`, `ajouteLe` (AAAA-MM-JJ).
3. Vérifier en local : `node scripts/valider.mjs`.
4. Pousser sur `main`. Le document apparaît sur les tablettes au prochain chargement du catalogue.

## Retirer un document

À la moindre réclamation d'un ayant droit, ou en cas de doute :

1. Supprimer son entrée de `catalogue.json` **et** son fichier dans `documents/`.
2. Pousser sur `main`. Le document disparaît de la Bibliothèque au prochain chargement. Les copies déjà téléchargées dans les cahiers des élèves restent sur leurs tablettes.
3. Si la réclamation porte sur un document resté dans l'historique Git, demander de l'aide pour le purger.

## Le grand catalogue (`catalogue-v2.json`)

Lu par SeNote 2.03 et plus ; `catalogue.json` reste pour les versions plus anciennes. Il est **construit** par
`python3 scripts/importer.py` (ne pas le modifier à la main : ajouter la source autorisée au script).
Pour retirer un document : l'ajouter à `RETRAITS` dans le script, supprimer son PDF, relancer le script.

Après l'importation, `python3 scripts/ranger.py` ajoute le chapitre et la partie de matière (`rubrique` : `tsq`, `dictee`,
`expression-ecrite`…) et note chaque changement dans `scripts/reclassements.json`. Un texte suivi de questions porte
aussi `auteur` (du texte), `bareme` (`[{ "partie", "points" }]`), `duree` en minutes et `corrige` : l'application cache
ce corrigé jusqu'à la copie rendue.

Sources hébergées, et pourquoi : voir `EN-ATTENTE.md`.

## Les dictées à écouter (`documents/dictees/`)

`dictees.json` donne, pour chaque dictée, la classe, le texte (une phrase par ligne) et ses sons : `tout`, `phrases`,
`groupes`. L'application n'affiche que les dictées complètes. `node scripts/valider.mjs` refuse un son absent ou oublié.
Le texte a été relevé à l'écoute puis relu, le pack d'origine n'en contenant pas. Les sons nommés `-rNN` et les phrases
sont découpés dans la lecture entière.
