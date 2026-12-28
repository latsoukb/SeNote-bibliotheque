// Vérifie catalogue.json : aucun document sans source ni licence valide (décision 5).
// Usage : node scripts/valider.mjs   (code de sortie 1 en cas d'erreur)
import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const TYPES = ['fascicule', 'livre', 'devoir', 'annale', 'document'];
const NIVEAUX = ['6e', '5e', '4e', '3e', '2nde', '1re', 'tle'];
const SERIES = ['L', 'S1', 'S2', 'S3', 'Autre'];
const LICENCES = {
  'oeuvre-auteur': ['detail'],
  'autorisation-ecrite': ['detail'],
  'creative-commons': ['version'],
  'sujet-officiel': ['detail'],
};
const ID = /^[a-z0-9]+(-[a-z0-9]+)*$/;

const errors = [];
const err = (where, msg) => errors.push(`${where} : ${msg}`);
const text = (v) => typeof v === 'string' && v.trim().length > 0;

let cat;
try {
  cat = JSON.parse(fs.readFileSync(path.join(root, 'catalogue.json'), 'utf8'));
} catch (e) {
  console.error(`catalogue.json illisible : ${e.message}`);
  process.exit(1);
}

const matieres = new Set();
for (const m of cat.matieres || []) {
  if (!ID.test(m.id || '')) err('matieres', `identifiant invalide « ${m.id} »`);
  if (!text(m.libelle)) err(`matiere ${m.id}`, 'libellé manquant');
  if (!/^#[0-9a-f]{6}$/i.test(m.couleur || '')) err(`matiere ${m.id}`, 'couleur invalide (#rrggbb)');
  matieres.add(m.id);
}

const ids = new Set();
for (const [i, d] of (cat.documents || []).entries()) {
  const w = `document ${d.id || `n° ${i + 1}`}`;
  if (!ID.test(d.id || '')) err(w, 'identifiant invalide (minuscules, chiffres, tirets)');
  if (ids.has(d.id)) err(w, 'identifiant en double');
  ids.add(d.id);
  if (!text(d.titre)) err(w, 'titre manquant');
  if (!TYPES.includes(d.type)) err(w, `type inconnu « ${d.type} » (${TYPES.join(', ')})`);
  if (!matieres.has(d.matiere)) err(w, `matière inconnue « ${d.matiere} »`);
  if (!Array.isArray(d.niveaux) || !d.niveaux.length || d.niveaux.some((n) => !NIVEAUX.includes(n)))
    err(w, `niveaux invalides (${NIVEAUX.join(', ')})`);
  if (!Array.isArray(d.series) || d.series.some((s) => !SERIES.includes(s))) err(w, 'séries invalides');
  if (!Number.isInteger(d.pages) || d.pages < 1) err(w, 'nombre de pages invalide');

  // Droits : jamais de document sans source ni licence.
  if (!text(d.source)) err(w, 'SOURCE MANQUANTE : aucun document sans source');
  const lic = d.licence || {};
  if (!LICENCES[lic.type]) {
    err(w, `LICENCE MANQUANTE OU INCONNUE : ${Object.keys(LICENCES).join(', ')}`);
  } else {
    for (const champ of LICENCES[lic.type]) {
      if (!text(lic[champ])) err(w, `licence ${lic.type} : champ « ${champ} » obligatoire`);
    }
  }

  const prix = d.prix || {};
  if (prix.gratuit !== true) {
    if (prix.gratuit !== false || !(prix.montant > 0) || !text(prix.devise))
      err(w, 'prix invalide : { "gratuit": true } ou { "gratuit": false, "montant": …, "devise": "XOF" }');
  }
  if (!text(d.publiePar)) err(w, 'publiePar manquant');
  if (!/^\d{4}-\d{2}-\d{2}$/.test(d.ajouteLe || '')) err(w, 'ajouteLe invalide (AAAA-MM-JJ)');

  // Fichier présent, PDF, taille exacte.
  if (!text(d.fichier) || !d.fichier.startsWith('documents/') || !d.fichier.endsWith('.pdf')) {
    err(w, 'fichier invalide (documents/….pdf)');
  } else {
    const f = path.join(root, d.fichier);
    if (!fs.existsSync(f)) err(w, `fichier absent : ${d.fichier}`);
    else {
      const size = fs.statSync(f).size;
      if (size !== d.taille) err(w, `taille ${d.taille} déclarée, ${size} réelle`);
      if (size > 95 * 1024 * 1024) err(w, 'fichier trop lourd (95 Mo au plus)');
      if (fs.readFileSync(f).subarray(0, 5).toString() !== '%PDF-') err(w, 'ce fichier n’est pas un PDF');
    }
  }
}

// catalogue-v2.json : le grand catalogue (niveau, matière, année, sujet ou corrigé), lu par SeNote 2.03 et plus.
const RANGS = ['elementaire', 'cfee', 'college', 'bfem', 'lycee', 'bac', 'universite'];
const GENRES = ['sujet', 'corrige', 'cours', 'lecon', 'fascicule', 'exercices', 'devoir', 'composition', 'blanc', 'fiche', 'article', 'these'];
const RUBRIQUES = ['tsq', 'dictee', 'expression-ecrite', 'lecture', 'grammaire', 'conjugaison', 'vocabulaire', 'expression-orale', 'image', 'langues-nationales'];
const big = JSON.parse(fs.readFileSync(path.join(root, 'catalogue-v2.json'), 'utf8'));
const bigIds = new Set();
for (const d of big.documents) {
  const w = `v2 ${d.id}`;
  if (!ID.test(d.id || '') || bigIds.has(d.id)) err(w, 'identifiant invalide ou en double');
  bigIds.add(d.id);
  if (!text(d.titre)) err(w, 'titre manquant');
  if (!RANGS.includes(d.niveau)) err(w, `niveau inconnu « ${d.niveau} »`);
  const CLASSES = ['ci', 'cp', 'ce1', 'ce2', 'cm1', 'cm2', '6e', '5e', '4e', '3e', '2nde', '1re', 'tle'];
  if (d.niveau !== 'universite' && !CLASSES.includes(d.classe)) err(w, `classe inconnue « ${d.classe} »`);
  if (!big.matieres[d.matiere]) err(w, `matière inconnue « ${d.matiere} »`);
  if (!GENRES.includes(d.genre)) err(w, `nature inconnue « ${d.genre} »`);
  if (d.annee !== undefined && !(d.annee >= 1990 && d.annee <= 2100)) err(w, 'année invalide');
  if (d.niveau === 'universite' && (!text(d.filiere) || !text(d.cycle))) err(w, 'filière et cycle obligatoires à l’université');
  if (d.rubrique !== undefined && !RUBRIQUES.includes(d.rubrique)) err(w, `rubrique inconnue « ${d.rubrique} »`);
  if (d.chapitre !== undefined && !text(d.chapitre)) err(w, 'chapitre vide');
  if (/Lecture Pour Tous/.test(d.source) && d.rubrique !== 'langues-nationales') err(w, 'document non rangé : lancer scripts/ranger.py');
  // CFEE et BFEM : réservés aux vrais sujets et corrigés d'examen.
  if (['cfee', 'bfem'].includes(d.niveau) && !['sujet', 'corrige'].includes(d.genre)) err(w, `niveau ${d.niveau} réservé aux épreuves : lancer scripts/ranger.py`);
  // Un texte suivi de questions dit toujours d'où vient son texte, et ce que vaut chaque partie.
  if (d.rubrique === 'tsq' && d.genre !== 'corrige') {
    if (!['6e', '5e', '4e', '3e'].includes(d.classe) || d.matiere !== 'francais') err(w, 'TSQ : Français, de la 6e à la 3e');
    if (!text(d.auteur)) err(w, 'TSQ : auteur du texte manquant');
    if (!Array.isArray(d.bareme) || !d.bareme.length || d.bareme.some((b) => !text(b.partie) || !(b.points > 0))) err(w, 'TSQ : barème par partie manquant');
  }
  if (d.corrige && !big.documents.some((x) => x.id === d.corrige && x.genre === 'corrige')) err(w, 'corrigé introuvable');
  if (!text(d.source)) err(w, 'SOURCE MANQUANTE');
  if (!/^https:\/\/\S+$/.test(d.lien || '')) err(w, 'LIEN DE LA SOURCE MANQUANT');
  const lic = d.licence || {};
  if (!LICENCES[lic.type] || LICENCES[lic.type].some((c) => !text(lic[c]))) err(w, 'LICENCE MANQUANTE OU INCOMPLÈTE');
  if (d.prix?.gratuit !== true) err(w, 'seuls les documents gratuits sont publiés');
  const f = path.join(root, String(d.fichier));
  if (!/^documents\/([a-z0-9-]+\/)?[a-z0-9-]+\.pdf$/.test(d.fichier || '') || !fs.existsSync(f)) err(w, `fichier absent ou mal nommé : ${d.fichier}`);
  else {
    if (fs.statSync(f).size !== d.taille || d.taille > 95 * 1024 * 1024) err(w, 'taille fausse ou fichier trop lourd');
    if (fs.readFileSync(f).subarray(0, 5).toString() !== '%PDF-') err(w, 'ce fichier n’est pas un PDF');
  }
}

// Fichiers orphelins : un PDF qui n'est plus à aucun catalogue doit être retiré du dépôt.
const declared = new Set([...(cat.documents || []), ...big.documents].map((d) => d.fichier));
for (const f of fs.readdirSync(path.join(root, 'documents'), { recursive: true })) {
  if (String(f).endsWith('.pdf') && !declared.has(`documents/${f}`)) err('documents/', `fichier hors catalogue : ${f}`);
}

// Dictées : complètes, sons présents, aucun fichier oublié.
const dossier = path.join(root, 'documents/dictees');
if (fs.existsSync(dossier)) {
  const { dictees } = JSON.parse(fs.readFileSync(path.join(dossier, 'dictees.json'), 'utf8'));
  const vus = new Set();
  for (const d of dictees) {
    if (!text(d.texte) || !text(d.titre) || !text(d.classe)) err(`dictée ${d.id}`, 'texte, titre ou classe manquant');
    for (const lecture of ['tout', 'phrases', 'groupes']) {
      const sons = d.sons?.[lecture] || [];
      if (!sons.length) err(`dictée ${d.id}`, `aucun son « ${lecture} »`);
      for (const f of sons) {
        vus.add(f);
        if (!/^[\w-]+\.mp3$/.test(f) || !fs.existsSync(path.join(dossier, f))) err(`dictée ${d.id}`, `son absent : ${f}`);
      }
    }
    if (d.sons?.phrases?.length !== d.texte.split('\n').length) err(`dictée ${d.id}`, 'autant de sons que de phrases attendu');
  }
  for (const f of fs.readdirSync(dossier)) if (f.endsWith('.mp3') && !vus.has(f)) err('dictées', `son non utilisé : ${f}`);
  console.log(`✓ ${dictees.length} dictée(s) lue(s).`);
}

if (errors.length) {
  console.error(`✗ ${errors.length} erreur(s) :\n- ${errors.join('\n- ')}`);
  process.exit(1);
}
console.log(`✓ Catalogues valides : ${(cat.documents || []).length} et ${big.documents.length} document(s).`);
