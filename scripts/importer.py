#!/usr/bin/env python3
"""Télécharge les documents des SEULES sources autorisées et construit catalogue-v2.json.

Usage : python3 scripts/importer.py   (demande pypdf)
 - Office du Baccalauréat (officedubac.sn) : source officielle, sujets et corrigés du bac.
 - Annales de la FLSH (annalesflsh-ucad.sn) : revue publiée sous licence CC BY 4.0.
AUNEGe (tous droits réservés), UNJF (cours réservés aux comptes universitaires) et les autres sites
restent en attente d'une autorisation écrite : voir EN-ATTENTE.md. Ne rien ajouter ici sans elle.
"""
import concurrent.futures, html, io, json, logging, re, sys, time, unicodedata
from pathlib import Path
from urllib.parse import unquote, quote, urlsplit, urlunsplit
from urllib.request import Request, urlopen
from pypdf import PdfReader

logging.getLogger('pypdf').setLevel(logging.ERROR)
ROOT = Path(__file__).resolve().parent.parent
UA = 'Mozilla/5.0 (compatible; catalogue-scolaire)'
DOCS = {}
RETRAITS = set()  # identifiants retirés à la demande d'un titulaire de droits
ODB = {'type': 'sujet-officiel', 'detail': 'Office du Baccalauréat du Sénégal (officedubac.sn)'}
CCBY = {'type': 'creative-commons', 'version': 'CC BY 4.0'}


def add(url, titre, niveau, matiere, source, genre, annee=None, serie=None, **more):
    url = safe(url)
    if url in DOCS:
        return
    d = dict(titre=titre, niveau=niveau, matiere=matiere, genre=genre, source=source, url=url)
    if annee:
        d['annee'] = annee
    if serie:
        d['serie'] = serie
    d.update(more)
    DOCS[url] = d


def get(url):
    time.sleep(.4)
    with urlopen(Request(url, headers={'User-Agent': UA}), timeout=40) as r:
        return r.read().decode('utf-8', 'replace')


def text(s):
    return re.sub(r'\s+', ' ', html.unescape(re.sub('<[^>]+>', ' ', s))).strip()


def fold(s):
    s = unicodedata.normalize('NFD', unquote(s))
    return re.sub(r'[^a-z0-9]+', ' ', ''.join(c for c in s if not unicodedata.combining(c)).lower()).strip()


def safe(url):
    p = urlsplit(html.unescape(url))
    return urlunsplit((p.scheme, p.netloc, quote(unquote(p.path)), p.query, ''))


def links(page):
    return [(m[1], text(m[2])) for m in re.finditer(r'<a\b[^>]*?href="([^"]+)"[^>]*>(.*?)</a>', page, re.S)]


DOCS = {}


# Ordre des règles : la première qui convient gagne (« Philo STEG » est de la philo, pas de la gestion).
SUBJECTS = [
    ('maths', r'\bmaths?\b|mathemat'),
    ('physique-chimie', r'scph|sc ph|sc phy|sciences? physiques?|\bphysique|chimie|\bpc\b'),
    ('svt', r'\bsvt\b'),
    ('philosophie', r'phi?l?o\b|\bphilo|phio'),
    ('latin', r'\blatin'),
    ('francais', r'\bfr\b|\bfra\b|franc|\bfran\b|\blla\b|dissertation'),
    ('histoire-geo', r'\bhg\b|histoire|\bhge?o\b|geograph'),
    ('civilisation', r'\bciv|islam|\bism\b|etu ?ism|etud islam'),
    ('anglais', r'\bang|\bengl|answer key'),
    ('espagnol', r'\besp|espa|espe|propuesta'),
    ('portugais', r'\bport'),
    ('arabe', r'\bara|arab'),
    ('allemand', r'\ball\b|allemand|allmand|\ball lv'),
    ('italien', r'\bit(a|al|alien)?\b|ital'),
    ('russe', r'\bru(s|sse)?\b'),
    ('grec', r'\bgrec'),
    ('droit', r'\bdroit'),
    ('economie-gestion', r'\beco|sci ?eco|gest|compta|\bgcf\b|\bcmc\b|manag|mang|\borg\b|\bmo\b|\baftg\b|fiscal|commerc'),
    ('informatique', r'inform'),
]
LABEL = {'maths': 'Mathématiques', 'physique-chimie': 'Physique-Chimie', 'svt': 'SVT', 'philosophie': 'Philosophie',
         'francais': 'Français', 'histoire-geo': 'Histoire-Géographie', 'civilisation': 'Civilisation et études islamiques',
         'anglais': 'Anglais', 'espagnol': 'Espagnol', 'portugais': 'Portugais', 'arabe': 'Arabe', 'allemand': 'Allemand',
         'italien': 'Italien', 'russe': 'Russe', 'grec': 'Grec', 'latin': 'Latin', 'droit': 'Droit', 'economie-gestion': 'Économie et gestion',
         'informatique': 'Informatique', 'lettres': 'Lettres et sciences humaines', 'technique': 'Séries techniques', 'toutes': 'Toutes les matières'}


def subject(*hints):
    for h in hints:
        f = fold(h)
        for key, rx in SUBJECTS:
            if re.search(rx, f):
                return key
    return 'technique'


SERIES = ['S1A', 'S2A', 'S1', 'S2', 'S3', 'S4', 'S5', 'L-AR', "L'1", 'L1', 'L2', 'LA', 'STEG', 'STIDD', 'T1', 'T2', 'F6']


def series(label, name):
    f = ' ' + fold(label + ' ' + name) + ' '
    found = [s for s in SERIES if f' {fold(s)} ' in f]
    if not found and re.search(r' (s1s3|s1s2|s4s5|s1as2a|s1s1a|s2s2a|las1a) ', f):
        found = re.findall(r'S\dA?', re.search(r' (s1s3|s1s2|s4s5|s1as2a|s1s1a|s2s2a|las1a) ', f)[1].upper())
    if not found:
        found = [s for s in ('L', 'S') if f' {s.lower()} ' in f]
    return ', '.join(found[:4])


def office_du_bac():
    posts = json.loads(get('https://officedubac.sn/wp-json/wp/v2/posts?per_page=100&_fields=link,title,content'))
    for p in posts:
        title, body = text(p['title']['rendered']), p['content']['rendered']
        year = re.search(r'20[12]\d', title)
        year = int(year[0]) if year else (2023 if p['link'].endswith('/1251/') else None)
        if title == '' or not year or body.count('.pdf') < 10:
            continue
        page_corr = fold(title).startswith('corrig')
        tech = 'bac tech' in fold(title)
        for url, label in links(body):
            if not url.lower().split('?')[0].endswith('.pdf'):
                continue
            name = unquote(url.rsplit('/', 1)[-1])[:-4]
            lab, f = fold(label), fold(label + ' ' + name)
            corr = page_corr or bool(re.match(r'(corr|grille)', lab)) or 'corrig' in fold(name)
            mat = subject(label, name)
            ser = series(label, name)
            group = '2e groupe' if re.search(r'2nd ?gr|2e ?(gr|tour|groupe)|second|2eme|2g\b', f) else '1er groupe'
            remp = bool(re.search(r'\bremp|\brempl|remplacement|\br 1e|\b1er gr r\b', f)) or bool(re.search(r'[-_]R[-_.]', name + '.'))
            what = ('Grille de correction' if lab.startswith('grille') else 'Corrigé') if corr else 'Sujet'
            subj = LABEL[mat]
            if mat == 'technique':
                subj = re.sub(r'(?i)^(epr(euve)?|corr(ige)?|grille)[ -]*|[ -]*(1er|2nd)[ -]?gr.*$', '', label).replace('-', ' ').strip() or 'Épreuve technique'
            titre = ' · '.join(x for x in (f'{what} Bac {year}', subj, ser and f'série {ser}', group, remp and 'remplacement', tech and 'technique') if x)
            add(url, titre, 'bac', mat, 'Office du Bac', 'corrige' if corr else 'sujet', year, ser,
                pair=f'{year}|{mat}|{ser}|{group}|{int(remp)}')




def flsh():
    base = 'https://annalesflsh-ucad.sn/'
    pages = {'arciv-2/': 'ARCIV', 'ethos-2/': 'ETHOS',
             '2026/01/12/numero-de-serie-en-ligne-arciv-numero-54-a/': 'ARCIV 54/A',
             '2025/03/17/numero-de-serie-en-ligne-ethos-numero-54-b/': 'ETHOS 54/B',
             '2026/01/12/numeroenlignearciv/': '55 A et B',
             '2026/01/12/numero-de-serie-en-ligne-arciv-ethos-numero-55-a-b/': '55 A et B'}
    for path, issue in pages.items():
        for url, label in links(get(base + path)):
            name = unquote(url.rsplit('/', 1)[-1])[:-4]
            if not url.lower().endswith('.pdf') or re.search(r'(?i)couverture|table', name):
                continue
            label = re.sub(r'(?i)^cliquez ici\s*:\s*', '', label)
            span = re.fullmatch(r'ANNALES_(\d{4})-(\d+)-(\d+)', name)
            year = re.search(r'\b(20\d\d)\b', label)
            if span:
                year, titre = int(span[1]), f'Annales FLSH 55 A et B ({span[1]}) · pages {span[2]} à {span[3]}'
            elif year:
                year, titre = int(year[1]), f'Annales FLSH · {label.replace("ANNALES ", "")}'
            else:
                year = 2025 if issue == '55 A et B' else 2024
                who = re.sub(r'[-_]+', ' ', name).title().replace(' Et ', ' et ')
                titre = f'Article de {who} · Annales {issue}'
            add(url, titre, 'universite', 'lettres', 'Annales FLSH (UCAD)', 'article', year,
                filiere='Lettres et sciences humaines', cycle='Recherche', licence=CCBY)


def fetch(d):
    group = 'odb' if d['source'] == 'Office du Bac' else 'flsh'
    stem = re.sub(r'[^a-z0-9]+', '-', fold(unquote(d['url'].rsplit('/', 1)[-1])[:-4])).strip('-') or 'document'
    prefix = f"{d.get('annee', 'sans-annee')}-{stem}"
    path = ROOT / 'documents' / group / f'{prefix}.pdf'
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        for attempt in (1, 2, 3):
            try:
                with urlopen(Request(d['url'], headers={'User-Agent': UA}), timeout=90) as r:
                    data = r.read()
                break
            except Exception as e:
                if attempt == 3:
                    return d, None, f'{e}'
                time.sleep(3 * attempt)
        if not data.startswith(b'%PDF-'):
            return d, None, 'pas un PDF'
        path.write_bytes(data)
        time.sleep(.3)
    try:
        pages = len(PdfReader(io.BytesIO(path.read_bytes())).pages)
        assert pages > 0
    except Exception as e:
        path.unlink()
        return d, None, f'PDF illisible : {e}'
    return d, path, pages


office_du_bac()
for d in DOCS.values():
    d['licence'] = ODB
flsh()
out, seen, failed = [], {}, []
with concurrent.futures.ThreadPoolExecutor(3) as pool:
    for d, path, info in pool.map(fetch, list(DOCS.values())):
        if not path:
            failed.append((d['url'], info))
            continue
        data = path.read_bytes()
        if data in seen:  # le même fichier sous deux liens : une seule entrée
            if seen[data] != path:
                path.unlink()
            continue
        seen[data] = path
        e = {k: v for k, v in d.items() if k not in ('url', 'pair')}
        e.update(id=f"{path.parent.name}-{path.stem}", fichier=str(path.relative_to(ROOT)), taille=len(data), pages=info,
                 origine=d['url'], prix={'gratuit': True}, publiePar='latsoukb', ajouteLe=time.strftime('%Y-%m-%d'))
        e['_pair'] = d.get('pair')
        out.append(e)

# Le code officiel imprimé sur l'épreuve (ex. 2025GL06NA0111) fait foi : session normale (N) ou de
# remplacement (R), 1er (A) ou 2e groupe (B), et le même code sur le sujet et son corrigé.
CODE = re.compile(r'20\d\d\s?G[A-Z]\s?\d\d\s?[NR]\s?[AB]\s?\d{4}')
MAL_CLASSES = {'ARA-LVII': 'arabe', 'PORT-LV2-2E-GR-': 'portugais', 'Sujet-SVT-S1-2E-TOUR-2025': 'svt'}
for e in out:
    if e['source'] != 'Office du Bac':
        continue
    name = unquote(e['origine'].rsplit('/', 1)[-1])[:-4]
    if name in MAL_CLASSES and e['matiere'] != MAL_CLASSES[name]:
        e['titre'] = e['titre'].replace(LABEL[e['matiere']], LABEL[MAL_CLASSES[name]])
        e['matiere'] = MAL_CLASSES[name]
        e['_pair'] = None
    lv = re.search(r'\blv ?(1|2|ii|i)\b', fold(name))
    if lv:
        n = '2' if lv[1] in ('2', 'ii') else '1'
        e['titre'] = e['titre'].replace(LABEL[e['matiere']], f"{LABEL[e['matiere']]} LV{n}", 1)
        if e['_pair']:
            e['_pair'] += '|lv' + n
    code = CODE.search(PdfReader(str(ROOT / e['fichier'])).pages[0].extract_text() or '')
    if code:
        code = re.sub(r'\s', '', code[0])
        session, groupe = code[-6], code[-5]
        titre = e['titre'].replace(' · remplacement', '')
        titre = re.sub(r'(1er|2e) groupe', '1er groupe' if groupe == 'A' else '2e groupe', titre)
        if session == 'R':
            titre = re.sub(r'((1er|2e) groupe)', r'\1 · remplacement', titre)
        e['titre'] = titre
        e['_pair'] = code

# Un sujet et son corrigé : reliés seulement quand il n'y a aucun doute (un de chaque).
pairs = {}
for e in out:
    if e['_pair']:
        pairs.setdefault(e['_pair'], {}).setdefault(e['genre'], []).append(e)
for p in pairs.values():
    if len(p.get('sujet', [])) == 1 and len(p.get('corrige', [])) == 1:
        p['sujet'][0]['corrige'] = p['corrige'][0]['id']

# Les exemples écrits pour SeNote (catalogue.json) figurent aussi dans le grand catalogue.
old = json.loads((ROOT / 'catalogue.json').read_text())
for d in old['documents']:
    e = {k: d[k] for k in ('id', 'titre', 'matiere', 'fichier', 'taille', 'pages', 'source', 'licence', 'prix', 'publiePar', 'ajouteLe', 'niveaux', 'exemple', 'description', 'duree') if k in d}
    e.update(niveau='bfem' if '3e' in d['niveaux'] else 'college', genre='sujet' if d['type'] in ('devoir', 'annale') else 'fascicule', _pair=None)
    out.append(e)
    LABEL.setdefault(d['matiere'], next(m['libelle'] for m in old['matieres'] if m['id'] == d['matiere']))
out = [e for e in out if e['id'] not in RETRAITS]

out.sort(key=lambda e: (e['niveau'], e['matiere'], -e.get('annee', 0), e['titre'], e['id']))
for e in out:
    e.pop('_pair', None)
# Deux fichiers différents sous le même titre (nouvelle version publiée par la source) : numérotés.
count = {}
for e in sorted(out, key=lambda e: e['fichier']):
    count[e['titre']] = count.get(e['titre'], 0) + 1
    if count[e['titre']] > 1:
        e['titre'] += f" ({count[e['titre']]})"
used = {e['matiere'] for e in out}
body = ',\n'.join(json.dumps(e, ensure_ascii=False, separators=(',', ':')) for e in out)
(ROOT / 'catalogue-v2.json').write_text('{"majLe":"%s",\n"matieres":%s,\n"documents":[\n%s\n]}\n' % (
    time.strftime('%Y-%m-%d'), json.dumps({k: v for k, v in LABEL.items() if k in used}, ensure_ascii=False), body))
print(len(out), 'documents', sum(e['taille'] for e in out) // 1000000, 'Mo ; échecs', len(failed))
for f in failed:
    print(' ', *f)
