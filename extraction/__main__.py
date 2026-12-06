"""Démonstration : python -m extraction FICHIER [--type memoire|stage|expose|projet] [--json SORTIE] [--images DOSSIER]"""
import argparse
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

from extraction import extraire
from extraction.conversion import ConversionImpossible
from extraction.refus import FichierRefuse
from extraction.structure import PLANS_MODELES, structurer


def principal(argv=None) -> int:
    for flux in (sys.stdout, sys.stderr):
        flux.reconfigure(encoding='utf-8', errors='replace')
    a = argparse.ArgumentParser(prog='python -m extraction', description="Lit un Word ou un PDF d'étudiant.")
    a.add_argument('fichier', type=Path)
    a.add_argument('--type', default='memoire', choices=sorted(PLANS_MODELES))
    a.add_argument('--json', type=Path, help='écrit le document extrait dans ce fichier JSON')
    a.add_argument('--images', type=Path, help='dossier des images extraites (sinon un dossier temporaire)')
    args = a.parse_args(argv)

    with tempfile.TemporaryDirectory(prefix='axi_img_') as temporaire:
        try:
            doc = extraire(args.fichier, args.images or Path(temporaire))
        except FichierRefuse as e:
            print(e.message)
            return 2
        except ConversionImpossible as e:
            print(f'Conversion impossible : {e}')
            return 3

    types = Counter(b.type for b in doc.blocs)
    print(f'{doc.pages} pages ({doc.source}) · ' + ', '.join(f'{n} {t}' for t, n in sorted(types.items())))
    if doc.pages_sans_texte:
        print('Pages sans texte : ' + ', '.join(map(str, doc.pages_sans_texte)))
    print('\nTitres')
    for b in doc.blocs:
        if b.type == 'titre':
            print(f"{'  ' * ((b.niveau or 1) - 1)}- {b.texte}  (p. {b.page})")
    s = structurer(doc, args.type)
    print(f'\nParties (plan « {args.type} »)')
    for p in s.parties:
        role = 'hors présentation' if p.hors_presentation else (p.role or 'non reconnue')
        print(f'- {p.titre} : {role}, {p.mots} mots, p. {p.pages[0]}-{p.pages[1]}')
    print('\nParties manquantes : ' + (', '.join(s.manquantes) if s.manquantes else 'aucune'))
    if args.json:
        args.json.write_text(json.dumps(doc.vers_dict(), ensure_ascii=False, indent=2), encoding='utf-8')
        print(f'\nJSON écrit : {args.json}')
    return 0


if __name__ == '__main__':
    sys.exit(principal())
