"""Range catalogue-v2.json : chapitre, partie de matière et niveau exact, sans ajouter ni retirer de document.
À lancer après importer.py ou ajouter_libres.py (`python3 scripts/ranger.py`) ; le relancer ne change plus rien.
Écrit le journal avant/après dans scripts/reclassements.json."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOGUE = ROOT / 'catalogue-v2.json'
JOURNAL = ROOT / 'scripts' / 'reclassements.json'
CHAPITRE = re.compile(r'^(.+?)(?: · (?:activités|exercices))? · Maths \de \(')


def ranger(d):
    """Champs corrigés d'un document : seulement ce que son titre ou sa source établit."""
    if 'Lecture Pour Tous' in d.get('source', ''):
        return {'rubrique': 'langues-nationales'}
    if not d['id'].startswith('sesamath-'):
        return {}
    neuf = {}
    m = CHAPITRE.match(d['titre'])
    if m:
        neuf['chapitre'] = m.group(1)
    # Un manuel de 3e ou de CM2 n'est pas un sujet du BFEM ni du CFEE.
    if d['niveau'] == 'bfem':
        neuf['niveau'] = 'college'
    if d['niveau'] == 'cfee':
        neuf['niveau'] = 'elementaire'
    if d.get('classe') == 'cm1' and d.get('pages') == 1:
        neuf['titre'] = 'Une page du cahier de mathématiques CM1 (Sésamath, 2014)'
    return neuf


def main():
    data = json.loads(CATALOGUE.read_text('utf-8'))
    journal = json.loads(JOURNAL.read_text('utf-8')) if JOURNAL.exists() else []
    for d in data['documents']:
        neuf = {k: v for k, v in ranger(d).items() if d.get(k) != v}
        if neuf:
            journal.append({'id': d['id'], 'avant': {k: d.get(k) for k in neuf}, 'apres': neuf})
            d.update(neuf)
    # Une ligne par document, comme importer.py : chaque changement se relit dans git.
    corps = ',\n'.join(json.dumps(d, ensure_ascii=False, separators=(',', ':')) for d in data['documents'])
    CATALOGUE.write_text('{"majLe":%s,\n"matieres":%s,\n"documents":[\n%s\n]}\n' % (
        json.dumps(data['majLe']), json.dumps(data['matieres'], ensure_ascii=False), corps), 'utf-8')
    JOURNAL.write_text(json.dumps(journal, ensure_ascii=False, indent=1) + '\n', 'utf-8')
    print(len(data['documents']), 'documents,', len(journal), 'reclassements au journal')


if __name__ == '__main__':
    main()
