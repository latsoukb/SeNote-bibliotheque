#!/usr/bin/env python3
"""Ajoute des documents sous licence Creative Commons, vérifiée DANS chaque fichier.

Usage : python3 scripts/ajouter_libres.py   (demande pypdf et Pillow)
 - « Lecture Pour Tous » (senprof.education.sn) : livrets et manuels CI, CP, CE1 en langues nationales, CC BY.
 - Université Virtuelle Africaine : module d'électricité et magnétisme, CC BY 2.5.
Les images sont réduites pour la tablette (adaptation permise par la licence, et signalée sur chaque fiche).
Un fichier où la licence n'est pas écrite est écarté. Résultat : documents/ et scripts/libres.json.
"""
import html, json, re, time, urllib.parse, urllib.request
from pathlib import Path
import io, logging, unicodedata, pypdf
from pypdf.generic import StreamObject
from PIL import Image
logging.getLogger('pypdf').setLevel(logging.ERROR)
def compress(data, width=1100, quality=45, floor=25_000):
    """Réduit les images (CC BY autorise l'adaptation) ; rend l'original si rien n'est gagné."""
    w = pypdf.PdfWriter(clone_from=io.BytesIO(data))
    done, kinds = set(), {}
    for page in w.pages:
        for img in page.images:
            ref = getattr(img, 'indirect_reference', None)
            if ref is None or ref.idnum in done:
                continue
            done.add(ref.idnum)
            try:
                im = img.image
                o = ref.get_object()
                if '/SMask' in o or '/Mask' in o or im.mode in ('1', 'P') or len(o._data) < floor:
                    kinds['gardée'] = kinds.get('gardée', 0) + 1
                    continue
                if im.mode not in ('RGB', 'L'):
                    im = im.convert('RGB')
                if max(im.size) > width:
                    k = width / max(im.size)
                    im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
                buf = io.BytesIO(); im.save(buf, 'JPEG', quality=quality, optimize=True)
                if buf.tell() >= len(o._data):
                    continue
                img.replace(im, quality=quality, optimize=True)
                kinds['réduite'] = kinds.get('réduite', 0) + 1
            except Exception as e:
                kinds[type(e).__name__] = kinds.get(type(e).__name__, 0) + 1
    # Les flux laissés bruts par l'éditeur : compression sans aucune perte.
    for i, obj in enumerate(w._objects):
        if isinstance(obj, StreamObject) and '/Filter' not in obj:
            packed = obj.flate_encode(9)
            packed.indirect_reference = obj.indirect_reference
            w._objects[i] = packed
    w.compress_identical_objects()
    out = io.BytesIO(); w.write(out)
    return (out.getvalue() if out.tell() < len(data) else data), kinds


ROOT = Path(__file__).resolve().parent.parent
UA = {'User-Agent': 'catalogue-scolaire/1.0'}
B = 'https://senprof.education.sn/PROGRAMME%20LECTURE%20POUR%20TOUS/documentation'
LANGUES = {'wolof': 'wolof', 'pulaar': 'pulaar', 'seereer': 'seereer'}


def get(url, binary=True, timeout=600):
    for attempt in (1, 2, 3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                data = r.read()
            return data if binary else data.decode('utf-8', 'replace')
        except Exception:
            if attempt == 3:
                raise
            time.sleep(5 * attempt)


def walk(url, out, depth=0):
    try:
        page = get(url + '/', False, 60)
    except Exception as e:
        print('dossier illisible', url, e)
        return
    for cls, href in re.findall(r'<li class="child ([^"]+)">\s*<a class="lnkResource" href="([^"]+)"', page):
        full = url + '/' + urllib.parse.quote(urllib.parse.unquote(html.unescape(href)))
        if 'folder' in cls and depth < 5:
            walk(full, out, depth + 1)
        elif full.lower().endswith('.pdf'):
            out.append(full)


def licence_of(reader):
    pages = list(reader.pages)
    for page in pages[:10] + pages[-3:]:
        text = ' '.join((page.extract_text() or '').split())
        m = re.search(r'Creative Commons Attribution (\d\.\d) IGO', text) or re.search(r'CC BY (\d\.\d) IGO', text)
        if m:
            return f'CC BY {m[1]} IGO'
        m = re.search(r'creativecommons\.org/licenses/by/(\d\.\d)', text)
        if m:
            return f'CC BY {m[1]}'
    return None


def classify(path):
    """Titre, classe et nature d'après le chemin ; None pour ce qui s'adresse aux enseignants (guides, outils de classe)."""
    low = path.lower()
    if 'guide' in low or 'terminolog' in low:
        return None
    lang = next((v for k, v in LANGUES.items() if k in low), None)
    deco = re.search(r'livret deco (\d) .*niveau (\d)', low)
    if deco:
        classe = {'1': 'ci', '2': 'cp'}.get(deco[2])
        return classe and (f'Livret décodable {deco[1]}, niveau {deco[2]}', classe, 'exercices', lang or 'wolof')
    classe = path.split('/')[0].lower()
    if classe not in ('ci', 'cp', 'ce1') or not lang:
        return None
    if 'livret' in low and 'maison' in low:
        return 'Livret de maison', classe, 'exercices', lang
    if 'manuel' in low:
        return 'Manuel de classe', classe, 'cours', lang
    if 'récits' in low or 'recits' in low:
        return 'Cahier de récits', classe, 'cours', lang
    grade = re.search(r'niveau (\d)', low)
    if 'gradu' in low and grade:
        return f'Livret gradué, niveau {grade[1]}', classe, 'cours', lang
    return None


def keep(entries, skipped, url, stem, folder, **entry):
    path = ROOT / 'documents' / folder / f'{stem}.pdf'
    path.parent.mkdir(parents=True, exist_ok=True)
    meta = path.with_suffix('.json')
    if path.exists() and meta.exists():
        entries.append(json.loads(meta.read_text()))
        return
    try:
        data = get(url)
        reader = pypdf.PdfReader(io.BytesIO(data))
        licence = licence_of(reader)
        if not licence:
            skipped.append((url, 'licence non écrite dans le fichier'))
            return
        small, _ = compress(data)
        if len(small) > 5_000_000:  # le dépôt publié ne doit pas dépasser 1 Go
            small, _ = compress(small, width=850, quality=32, floor=8_000)
        path.write_bytes(small)
    except Exception as e:
        skipped.append((url, f'{type(e).__name__} {e}'[:160]))
        return
    year = re.search(r'(?:Année|Édition) (20\d\d)', ' '.join((p.extract_text() or '') for p in reader.pages[:6]))
    entry.update(id=f'{folder}-{stem}', fichier=str(path.relative_to(ROOT)), taille=len(small), pages=len(reader.pages),
                 origine=url, licence={'type': 'creative-commons', 'version': licence}, prix={'gratuit': True},
                 publiePar='latsoukb', ajouteLe=time.strftime('%Y-%m-%d'))
    if year:
        entry['annee'] = int(year[1])
    meta.write_text(json.dumps(entry, ensure_ascii=False))
    entries.append(entry)
    print(f'{len(data) // 1000:>7} ko -> {len(small) // 1000:>5} ko  {entry["titre"]}', flush=True)


def slug(s):
    s = unicodedata.normalize('NFD', urllib.parse.unquote(s))
    return re.sub(r'[^a-z0-9]+', '-', ''.join(c for c in s if not unicodedata.combining(c)).lower()).strip('-')[:90]


def main():
    urls, entries, skipped = [], [], []
    walk(B, urls)
    print(len(urls), 'fichiers trouvés', flush=True)
    for url in urls:
        rel = urllib.parse.unquote(url[len(B) + 1:])
        found = classify(rel)
        if not found:
            continue
        what, classe, genre, lang = found
        folder = url.rsplit('/', 1)[0] + '/'
        keep(entries, skipped, url, slug(rel.rsplit('/', 1)[-1][:-4]), 'lpt',
             titre=f'{what} {classe.upper()} · lecture en {lang} (Lecture Pour Tous)', niveau='elementaire', classe=classe,
             matiere='lecture', genre=genre, source='Lecture Pour Tous (ministère de l’Éducation nationale et USAID)', lien=folder,
             description=f'En {lang}. Images réduites pour la tablette.')
    avu = 'https://maths-simplifie.meabilis.fr/mbFiles/documents/electricite-et-magnetisme.pdf'
    keep(entries, skipped, avu, 'electricite-et-magnetisme', 'avu',
         titre='Électricité et magnétisme II (Université Virtuelle Africaine)', niveau='universite', filiere='Sciences', cycle='Licence',
         matiere='physique-chimie', genre='cours', source='Université Virtuelle Africaine (H. Rasolondramanitra)',
         lien='https://maths-simplifie.meabilis.fr/mbFiles/documents/electricite-et-magnetisme.pdf',
         description='Module de l’AVU. Images réduites pour la tablette.')
    for meta in (ROOT / 'documents').glob('*/*.json'):
        meta.unlink()
    (ROOT / 'scripts' / 'libres.json').write_text(json.dumps(entries, ensure_ascii=False, indent=1))
    print(len(entries), 'documents,', sum(e['taille'] for e in entries) // 1_000_000, 'Mo')
    for url, why in skipped:
        print('écarté :', why, '|', urllib.parse.unquote(url))


main()
