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

// Fichiers orphelins : un PDF qui n'est plus au catalogue doit être retiré du dépôt.
const declared = new Set((cat.documents || []).map((d) => d.fichier));
for (const f of fs.readdirSync(path.join(root, 'documents'))) {
  if (!declared.has(`documents/${f}`)) err('documents/', `fichier hors catalogue : ${f}`);
}

if (errors.length) {
  console.error(`✗ ${errors.length} erreur(s) :\n- ${errors.join('\n- ')}`);
  process.exit(1);
}
console.log(`✓ Catalogue valide : ${(cat.documents || []).length} document(s), ${matieres.size} matière(s).`);
