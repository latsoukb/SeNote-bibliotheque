#!/usr/bin/env python3
"""Télécharge les documents des SEULES sources autorisées et construit catalogue-v2.json.

Usage : python3 scripts/importer.py   (demande pypdf)
 - Office du Baccalauréat (officedubac.sn) : source officielle, sujets et corrigés du bac.
 - Annales de la FLSH (annalesflsh-ucad.sn) : revue publiée sous licence CC BY 4.0.
 - Sésamath (manuel.sesamath.net) : manuels de mathématiques sous GNU FDL et CC BY-SA.
 - Livrets IFADEM Sénégal (apprendre.auf.org) : CC BY-SA 4.0, écrit dans chaque livret.
 - Axlou Toth (axloutoth.sn) : autorisation reçue, à condition que chaque document porte le lien de leur site.
   Les fichiers vendus dans leur boutique (woocommerce) ne sont jamais pris.
 - HAL (hal.science) : seulement les dépôts sous CC BY, CC BY-SA ou CC0 avec un auteur au Sénégal.
AUNEGe (tous droits réservés), UNJF (cours réservés aux comptes universitaires) et les autres sites
restent en attente d'une autorisation écrite : voir EN-ATTENTE.md. Ne rien ajouter ici sans elle.
"""
import concurrent.futures, hashlib, html, io, json, logging, re, sys, time, unicodedata
from pathlib import Path
from urllib.parse import unquote, quote, urljoin, urlencode, urlsplit, urlunsplit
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
LABEL = {'maths': 'Mathématiques', 'physique-chimie': 'Sciences physiques', 'svt': 'SVT', 'philosophie': 'Philosophie',
         'francais': 'Français', 'histoire-geo': 'Histoire-Géographie', 'civilisation': 'Civilisation et études islamiques',
         'anglais': 'Anglais', 'espagnol': 'Espagnol', 'portugais': 'Portugais', 'arabe': 'Arabe', 'allemand': 'Allemand',
         'italien': 'Italien', 'russe': 'Russe', 'grec': 'Grec', 'latin': 'Latin', 'droit': 'Droit', 'economie-gestion': 'Économie et gestion',
         'informatique': 'Informatique', 'lettres': 'Lettres et sciences humaines', 'sante': 'Santé', 'sciences': 'Sciences appliquées', 'technique': 'Séries techniques', 'toutes': 'Toutes les matières',
         'lecture': 'Lecture', 'langage': 'Langage et expression orale', 'production-ecrits': 'Production d’écrits', 'vocabulaire': 'Vocabulaire', 'grammaire': 'Grammaire', 'conjugaison': 'Conjugaison', 'orthographe': 'Orthographe', 'ecriture': 'Copie et écriture', 'dictee': 'Dictée', 'activites-numeriques': 'Activités numériques', 'activites-geometriques': 'Activités géométriques', 'mesure': 'Activités de mesure', 'resolution-problemes': 'Résolution de problèmes', 'histoire': 'Histoire', 'geographie': 'Géographie', 'ist': 'Initiation scientifique et technologique (IST)', 'vivre-milieu': 'Vivre dans son milieu', 'vivre-ensemble': 'Vivre ensemble', 'eps': 'Éducation physique et sportive (EPS)', 'arts-plastiques': 'Arts plastiques', 'musique': 'Éducation musicale', 'arts-sceniques': 'Arts scéniques', 'education-civique': 'Éducation civique', 'efs': 'Économie familiale et sociale', 'technologie': 'Technologie', 'tme': 'Travaux manuels éducatifs', 'initiation-economie': 'Initiation à l’économie', 'ses': 'Sciences économiques et sociales', 'gestion-comptable': 'Gestion comptable et financière', 'cmc': 'Connaissance du monde contemporain', 'informatique-gestion': 'Informatique de gestion', 'management': 'Management des organisations'}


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



def bysa(version):
    return {'type': 'creative-commons', 'version': version}


def sesamath():
    base = 'https://manuel.sesamath.net/index.php?page=telechargement_'
    note = 'Par l’association Sésamath. Programme français : à rapprocher du programme sénégalais.'
    more = dict(licence=bysa('CC BY-SA 2.0 FR'), description=note, dossier='sesamath')
    add('https://manuel.sesamath.net/send_file.php?file=/files/cscm2_2012.pdf', 'Cahier de mathématiques CM2 (Sésamath, 2013)',
        'cfee', 'maths', 'Sésamath', 'exercices', 2013, **more)
    add('https://manuel.sesamath.net/send_file.php?file=/files/ms1s_2015.pdf', 'Manuel de mathématiques Première S (Sésamath, 2015)',
        'lycee', 'maths', 'Sésamath', 'cours', 2015, **more)
    page = 'https://manuel.sesamath.net/index.php?page=telechargement_cm1_2014'
    for href in re.findall(r'href="([^"]+\.pdf)"', get(page)):
        if re.search(r'cscm1|cahier', href, re.I) and not re.search(r'corr|sommaire|extrait', href, re.I):
            add(urljoin(page, html.unescape(href)), 'Cahier de mathématiques CM1 (Sésamath, 2014)',
                'elementaire', 'maths', 'Sésamath', 'exercices', 2014, lien=page, **more)
            break
    # page, classe, niveau, année, motif du fichier de chapitre
    for page, classe, niveau, year, wanted, genre, suffix in (
            ('6e_2013', '6e', 'college', 2013, 'manuel_cours_', 'cours', ''),
            ('5e_2010', '5e', 'college', 2010, 'manuel_chapitre_', 'cours', ''),
            ('4e_2007', '4e', 'college', 2007, 'manuel_chapitre', 'cours', ''),
            ('3e_2012', '3e', 'bfem', 2012, 'manuel_base_', 'exercices', ' · exercices'),
            ('3e_2012', '3e', 'bfem', 2012, 'manuel_activ_', 'exercices', ' · activités'),
            ('2nde_2014', 'Seconde', 'lycee', 2014, 'manuel_chapitre_', 'cours', '')):
        body, heading = get(base + page), ''
        for m in re.finditer(r'<h[2-6][^>]*>(.*?)</h[2-6]>|href="([^"]+\.pdf)"', body, re.S):
            if m[1] is not None:
                heading = text(m[1])
                continue
            url = urljoin(base + page, html.unescape(m[2]))
            name = url.rsplit('/', 1)[-1]
            if wanted not in name:
                continue
            code = re.sub(r'\.pdf$', '', name).split('_')[-1]
            chapter = re.sub(r'^\s*(chapitre\s+)?' + re.escape(code[1:]) + r'\b[\s:.\-–]*', '', heading, flags=re.I).strip() or f'Chapitre {code}'
            chapter = re.sub(r' \((\d)\)$', r', partie \1', chapter)
            add(url, f'{chapter}{suffix} · Maths {classe} ({code}, Sésamath {year})', niveau, 'maths', 'Sésamath', genre, year,
                lien=base + page, **more)


def ifadem():
    base = 'https://apprendre.auf.org/wp-content/uploads/2021/08/'
    for name, titre, matiere in (
            ('3_Livret_SENEGAL_demarche_scientifique', 'Conduire une démarche scientifique · livret IFADEM Sénégal 3', 'svt'),
            ('4_Livret_SENEGAL_com_ecrite', 'Développer la communication écrite en français · livret IFADEM Sénégal 4', 'francais'),
            ('5_1_Livret_SENEGAL_utiliser_fr_ens_maths', 'Enseigner les mathématiques (1re partie) · livret IFADEM Sénégal 5/1', 'maths'),
            ('5_2_Livret_SENEGAL', 'Enseigner les mathématiques (2e partie) · livret IFADEM Sénégal 5/2', 'maths')):
        add(base + name + '.pdf', titre, 'universite', matiere, 'IFADEM et ministère de l’Éducation nationale du Sénégal', 'fascicule', 2016,
            licence=bysa('CC BY-SA 4.0'), dossier='ifadem',
            filiere='Sciences de l’éducation', cycle='Formation des enseignants',
            description='Livret de formation des maîtres de l’élémentaire.')



AXLOU = {'type': 'autorisation-ecrite',
         'detail': 'Autorisation d’Axlou Toth reçue par SeNote en 2026, à condition de citer leur site sur chaque document'}
AXLOU_PAGES = ['cours-math-ts1', 'mathematiques-cours-terminales-sts', 'math-cours-2nd', 'math-exo-2nd', 'math-cours-1ere',
               'math-exo-1ere', 'pc-cours-2nd', 'pc-exo-1ere', 'pc-exo-1eres2', 'pc-exo-ts1', 'pc-exo-ts2']


def axlou():
    for slug in AXLOU_PAGES:
        found = json.loads(get(f'https://axloutoth.sn/wp-json/wp/v2/pages?slug={slug}&_fields=link,content'))
        for url, label in links(found[0]['content']['rendered']) if found else []:
            if not url.split('?')[0].endswith('.pdf') or 'woocommerce' in url or 'axloutoth.sn' not in url:
                continue
            name = unquote(url.rsplit('/', 1)[-1])[:-4]
            name = re.sub(r'[-_]*(www\.)?axloutoth\.sn_?', '', name, flags=re.I)
            titre = ' '.join(re.sub(r'[-_]+', ' ', name).split())
            f = fold(titre)
            # Le nom du fichier dit la classe ; la page seulement à défaut.
            if re.search(r'\bts ?\d|terminale|\btle\b', f):
                niveau, classe = 'bac', 'Terminale'
            elif re.search(r'\b1 ?s ?\d|\b1ere\b|\b1re\b', f):
                niveau, classe = 'lycee', '1re'
            elif re.search(r'\b2 ?nd|seconde', f):
                niveau, classe = 'lycee', '2nde'
            elif 'ts' in slug:
                niveau, classe = 'bac', 'Terminale'
            else:
                niveau, classe = 'lycee', '2nde' if '2nd' in slug else '1re'
            genre = ('corrige' if 'corrig' in f else 'sujet' if re.match(r'(devoir|composition)', f)
                     else 'cours' if 'cours' in slug else 'exercices')
            year = re.search(r'/uploads/(20\d\d)/', url)
            add(url, f'{titre} · {classe} S (Axlou Toth)', niveau, 'physique-chimie' if slug.startswith('pc') else 'maths',
                'Axlou Toth (axloutoth.sn)', genre, int(said[1]) if (said := re.search(r'\b(20[0-2]\d)\b', titre)) else int(year[1]) if year else None, licence=AXLOU, dossier='axlou',
                lien=found[0]['link'], description='Document d’Axlou Toth. Sans année dans son titre, c’est celle de sa mise en ligne.')


HAL_LICENCES = {'/by/4': 'CC BY 4.0', '/by-sa/4': 'CC BY-SA 4.0', '/zero/': 'CC0 1.0'}
HAL_TYPES = {'ART': ('article', 'Recherche'), 'COUV': ('article', 'Recherche'), 'COMM': ('article', 'Recherche'),
             'REPORT': ('article', 'Recherche'), 'THESE': ('these', 'Doctorat'), 'MEM': ('these', 'Master'), 'LECTURE': ('cours', 'Cours')}


def hal_place(domains):
    d = ' '.join(domains)
    has = lambda rx: re.search(rx, d)
    if has(r'shs\.(eco|gestion)|qfin'):
        return 'Économie et gestion', 'economie-gestion'
    if has(r'sdv\.(mhep|spee|can|imm|neu|mp|sp|mhep|ib)\b'):
        return 'Santé', 'sante'
    first = domains[0].split('.', 1)[1]
    if first == 'shs':
        matiere = 'histoire-geo' if has(r'shs\.(hist|geo)') else 'philosophie' if has(r'shs\.phil') else 'lettres'
        return 'Lettres et sciences humaines', matiere
    if first == 'sdv' and not has(r'sdv\.(sa|ee|ba|bv|bid|gen|bc)'):
        return 'Santé', 'sante'
    matiere = {'math': 'maths', 'info': 'informatique', 'phys': 'physique-chimie', 'chim': 'physique-chimie',
               'sdv': 'svt', 'sde': 'svt', 'sdu': 'svt'}.get(first, 'sciences')
    return 'Sciences', matiere


def hal():
    query = [('q', '*:*'), ('fq', 'structCountry_s:sn'), ('fq', r'licence_s:(*licenses\/by\/4* OR *licenses\/by-sa\/4* OR *zero*)'),
             ('fq', 'submitType_s:file'), ('fq', 'language_s:fr'), ('rows', '400'), ('wt', 'json'), ('sort', 'producedDateY_i desc, halId_s asc'),
             ('fl', 'halId_s,title_s,docType_s,domain_s,producedDateY_i,licence_s,fileMain_s,authFullName_s')]
    docs = json.loads(get('https://api.archives-ouvertes.fr/search/?' + urlencode(query)))['response']['docs']
    taken = {}
    for x in docs:
        licence = next((v for k, v in HAL_LICENCES.items() if k in x.get('licence_s', '')), None)
        if x.get('docType_s') not in HAL_TYPES or not licence or not x.get('fileMain_s') or not x.get('producedDateY_i'):
            continue
        filiere, matiere = hal_place(x['domain_s'])
        genre, cycle = HAL_TYPES[x['docType_s']]
        if taken.get(filiere, 0) >= 25:
            continue
        taken[filiere] = taken.get(filiere, 0) + 1
        authors = x.get('authFullName_s', [])
        by = ', '.join(authors[:6]) + (' et autres' if len(authors) > 6 else '')
        add(x['fileMain_s'], ' '.join(x['title_s'][0].split())[:220], 'universite', matiere, f"HAL ({x['halId_s']})", genre,
            x['producedDateY_i'], filiere=filiere, cycle=cycle, licence=bysa(licence), dossier='hal', description=f'Par {by}.', lien=f"https://hal.science/{x['halId_s']}")


STEG = (('informatique-de-gestion', 'Informatique de gestion'), ('sciences-economiques-et-sociales', 'Sciences économiques et sociales'),
        ('scie-eco', 'Sciences économiques et sociales'), ('sciences-eco', 'Sciences économiques et sociales'), ('cmc', 'Communication'),
        ('management', 'Management des organisations'), ('gestion-compt', 'Gestion comptable'), ('economie', 'Économie'))


def clean_bac(e):
    """Ce que le nom du fichier et la page de garde disent de plus que le lien de la source."""
    name = fold(unquote(e['origine'].rsplit('/', 1)[-1])[:-4]).replace(' ', '-')
    first = PdfReader(str(ROOT / e['fichier'])).pages[0].extract_text() or ''
    titre = e['titre']
    subject_name = titre.split(' · ')[1]

    def rename(new, matiere=None):
        nonlocal titre
        titre = titre.replace(subject_name, new, 1)
        if matiere:
            e['matiere'] = matiere

    if re.search(r'(^|-)lla(-|$)', name):
        rename('Langue et littérature arabes', 'arabe')
    elif 'canevas' in name:
        e['genre'] = 'corrige'
        titre = titre.replace('Sujet Bac', 'Canevas de correction Bac').replace('Corrigé Bac', 'Canevas de correction Bac')
    elif e['matiere'] == 'economie-gestion' and 'STEG' in titre:
        rename(next((label for key, label in STEG if key in name), subject_name))
    elif e['matiere'] == 'physique-chimie' and 'F6' in titre:
        rename('Chimie (travaux pratiques)' if '-tp-' in f'-{name}-' else 'Chimie' if 'chimie' in name else 'Physique')
    elif e['matiere'] == 'civilisation' and ('commentaire' in name or 'dissertation' in name):
        rename(f"{subject_name} ({'commentaire' if 'commentaire' in name else 'dissertation'})")
    elif e['matiere'] == 'francais' and ('dissertation' in name or 'resume' in name):
        rename(f"{subject_name} ({'dissertation' if 'dissertation' in name else 'résumé et discussion'})")
    if name.startswith('francais-2025-2026-epreuve-principale'):
        titre = titre.replace('série STIDD', 'série STEG')
        e['serie'] = 'STEG'
    # Session de remplacement : « AR » dans le code des épreuves d'arabe, ou écrite dans le corrigé.
    if ' · remplacement' not in titre and (re.search(r'20\d\d\s?G[A-Z]\s?\d\d\s?AR\s?\d{4}', first) or 'SESSION DE REMPLACEMENT' in first
                                           or (e['matiere'] == 'arabe' and name.endswith('lv2-arabe-1er-gr'))
                                           or (e['matiere'] == 'arabe' and name.startswith('lv2-arabe-1er-gr'))):
        titre = re.sub(r'((1er|2e) groupe)', r'\1 · remplacement', titre)
    if name.startswith('fr-ln') or name.startswith('fr-l-n'):
        # Deux sujets de français série L au 2e groupe 2026 (n° 1 et n° 2), dont l'un lié comme « L-AR ».
        titre = titre.replace('série L-AR', 'série L') + f" · sujet n° {'1' if '1-2e' in name else '2'}"
        e['serie'] = 'L'
    if name == 'corrige-sc-phy-s1-1er-groupe-1':
        titre += ' · autre version'
    e['titre'] = titre


# Titres des articles des Annales FLSH, relevés dans chaque PDF (scripts/titres-flsh.json).
TITRES = json.loads((Path(__file__).parent / 'titres-flsh.json').read_text())


def finalize(entries):
    """Titres des articles, puis un seul document par titre : la version la plus récente de la source."""
    for e in entries:
        stem = Path(e['fichier']).stem
        if 'FLSH' in e['source'] and stem in TITRES:
            e['titre'] = TITRES[stem]
    latest = {}
    for e in sorted(entries, key=lambda e: (re.findall(r'/(20\d\d/\d\d)/', e.get('origine', '')), e['fichier'])):
        latest[(e['niveau'], fold(e['titre']))] = e
    keep = {e['id'] for e in latest.values()}
    for e in entries:
        if e['id'] not in keep:
            print('  doublon écarté :', e['titre'], '|', e.get('origine', '').rsplit('/', 1)[-1])
            (ROOT / e['fichier']).unlink(missing_ok=True)
    entries[:] = [e for e in entries if e['id'] in keep]
    for e in entries:
        if e.get('corrige') and e['corrige'] not in keep:
            del e['corrige']


# Les séries écrites en tête de l'épreuve (« Séries : S1-S1A-S3 – Coef. 8 »).
SERIE_TOKEN = re.compile(r"(?<![A-Z0-9])(L-AR|L['’]1|L1[ab]?|L2|LA|S1A|S2A|S[1-5]|STEG|STIDD|T1|T2|F6|L|S)(?![A-Z0-9])")


def series_of_paper(e):
    text = ' '.join((PdfReader(str(ROOT / e['fichier'])).pages[0].extract_text() or '').split())
    found = []
    for m in re.finditer(r'S[ée]ries?\s*:\s*(.{1,60}?)(?=[Cc]oef|E\.?-?mail|[EÉ]preuve|Dur[ée]e|OFFICE|$)', text):
        for token in SERIE_TOKEN.findall(m[1]):
            token = 'L1' if token in ('L1a', 'L1b') else token.replace('’', "'")
            if token not in found:
                found.append(token)
    return ', '.join(found)


def classer(e):
    """La classe d'un document (CI à Terminale), et ses séries quand il les dit."""
    titre, niveau = e['titre'], e['niveau']
    if niveau == 'universite':
        return
    found = re.search(r'\b(CM1|CM2|6e|5e|4e|3e|Seconde|2nde S|1re S|Première S|Terminale S)\b', titre)
    names = {'CM1': 'cm1', 'CM2': 'cm2', 'Seconde': '2nde', '2nde S': '2nde', '1re S': '1re', 'Première S': '1re', 'Terminale S': 'tle'}
    e['classe'] = 'tle' if niveau == 'bac' else names.get(found[1], found[1]) if found else None
    if not e['classe']:
        raise SystemExit(f'classe introuvable : {titre}')
    if e['source'].startswith('Axlou'):
        group = re.search(r'\b(?:TS|1S)\s?([12])\b', titre)
        if group and e['classe'] != '2nde':
            e['serie'] = f'S{group[1]}'
    if e['source'] == 'Office du Bac' and not e.get('serie'):
        said = series_of_paper(e)
        if said:
            e['serie'] = said


def fetch(d):
    group = d.get('dossier') or ('odb' if d['source'] == 'Office du Bac' else 'flsh')
    stem = re.sub(r'[^a-z0-9]+', '-', fold(unquote(d['url'].rsplit('/', 1)[-1])[:-4])).strip('-') or 'document'
    prefix = f"{d.get('annee', 'sans-annee')}-{stem}"
    path = ROOT / 'documents' / group / f'{prefix}.pdf'
    path = path.with_name(f'{prefix[:90]}-{hashlib.sha1(d["url"].encode()).hexdigest()[:6]}.pdf') if group in ('hal', 'sesamath', 'axlou') else path
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        for attempt in (1, 2, 3):
            try:
                with urlopen(Request(d['url'], headers={'User-Agent': 'catalogue-scolaire/1.0' if group == 'hal' else UA}), timeout=90) as r:
                    data = r.read()
                break
            except Exception as e:
                if attempt == 3:
                    return d, None, f'{e}'
                time.sleep(3 * attempt)
        if not data.startswith(b'%PDF-'):
            return d, None, 'pas un PDF'
        if group in ('hal', 'axlou') and len(data) > 3_000_000:
            return d, None, 'trop lourd (3 Mo au plus)'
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
sesamath()
ifadem()
hal()
axlou()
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
        e = {k: v for k, v in d.items() if k not in ('url', 'pair', 'dossier')}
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

for e in out:
    if e['source'] == 'Office du Bac':
        clean_bac(e)

# Un sujet et son corrigé : reliés seulement quand il n'y a aucun doute (un de chaque).
pairs = {}
for e in out:
    if e['_pair']:
        pairs.setdefault(e['_pair'], {}).setdefault(e['genre'], []).append(e)
for p in pairs.values():
    if len(p.get('sujet', [])) == 1 and len(p.get('corrige', [])) == 1:
        p['sujet'][0]['corrige'] = p['corrige'][0]['id']

out.sort(key=lambda e: (e['niveau'], e['matiere'], -e.get('annee', 0), e['titre'], e['id']))
for e in out:
    e.pop('_pair', None)
finalize(out)
for e in out:
    classer(e)
    e.setdefault('lien', e.get('origine'))
used = {e['matiere'] for e in out}
# Les documents libres ajoutés par ajouter_libres.py restent au catalogue.
if (ROOT / 'scripts' / 'libres.json').exists():
    out += json.loads((ROOT / 'scripts' / 'libres.json').read_text())
body = ',\n'.join(json.dumps(e, ensure_ascii=False, separators=(',', ':')) for e in out)
(ROOT / 'catalogue-v2.json').write_text('{"majLe":"%s",\n"matieres":%s,\n"documents":[\n%s\n]}\n' % (
    time.strftime('%Y-%m-%d'), json.dumps(LABEL, ensure_ascii=False), body))
print(len(out), 'documents', sum(e['taille'] for e in out) // 1000000, 'Mo ; échecs', len(failed))
for f in failed:
    print(' ', *f)
