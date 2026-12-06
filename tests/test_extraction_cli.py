import json
import subprocess
import sys

from extraction.modele import DocumentExtrait
from tests.fabrique_docs import faire_pdf, faire_pdf_image

LONG = ("Les parcelles familiales de la zone d'étude sont arrosées à la main, sans mesure de l'humidité "
        "du sol, ce qui conduit à des apports d'eau mal ajustés aux besoins réels des cultures.")


def lancer(*args):
    return subprocess.run([sys.executable, '-m', 'extraction', *map(str, args)], capture_output=True,
                          text=True, encoding='utf-8')


def test_commande_sur_un_pdf(tmp_path):
    faire_pdf(tmp_path / 'm.pdf', [[('titre1', 'Introduction'), ('para', LONG)],
                                   [('titre1', 'Conclusion'), ('para', LONG)]])
    r = lancer(tmp_path / 'm.pdf', '--type', 'expose', '--json', tmp_path / 'sortie.json', '--images', tmp_path / 'img')
    assert r.returncode == 0, r.stderr
    assert 'Introduction' in r.stdout and 'Développement' in r.stdout  # partie manquante affichée
    d = DocumentExtrait.depuis_dict(json.loads((tmp_path / 'sortie.json').read_text(encoding='utf-8')))
    assert d.pages == 2 and d.blocs[0].texte == 'Introduction'


def test_commande_pdf_scanne(tmp_path):
    faire_pdf_image(tmp_path / 's.pdf', 2)
    r = lancer(tmp_path / 's.pdf', '--images', tmp_path / 'img')
    assert r.returncode == 2
    assert 'photos de pages' in r.stdout and 'Traceback' not in r.stdout + r.stderr
