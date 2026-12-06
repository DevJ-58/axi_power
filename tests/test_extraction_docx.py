import subprocess

import pytest

from extraction import conversion, extraire
from extraction.conversion import ConversionImpossible, convertir_en_pdf
from extraction.docx import extraire_docx
from tests.fabrique_docs import faire_docx, faire_pdf

LONG = ("Les parcelles familiales de la zone d'étude sont arrosées à la main, sans mesure de l'humidité "
        "du sol, ce qui conduit à des apports d'eau mal ajustés aux besoins réels des cultures.")

avec_convertisseur = pytest.mark.skipif(not conversion.convertisseur_disponible(), reason='ni LibreOffice ni Word')


@pytest.fixture(scope='module')
def docx_converti(tmp_path_factory):
    if not conversion.convertisseur_disponible():
        pytest.skip('ni LibreOffice ni Word')
    d = tmp_path_factory.mktemp('docx')
    faire_docx(d / 'm.docx', [
        ('titre', 1, 'Introduction'), ('para', LONG),
        ('titre', 2, 'Contexte du projet'), ('para', 'Le contexte est décrit ici. ' + LONG),
        ('legende', 'Tableau 1 : Coûts'), ('tableau', [['Poste', 'Coût'], ['Pompe', '45 000']]),
        ('image', (6, 4)), ('legende', 'Figure 1 : Parcelle'),
        ('saut',), ('para', 'Après le saut de page, la suite du mémoire. ' + LONG),
    ])
    pdf = convertir_en_pdf(d / 'm.docx', d / 'travail')
    return extraire_docx(d / 'm.docx', d / 'img', pdf), d


def test_docx_titres_tableau_image_legende(docx_converti):
    doc, d = docx_converti
    assert [(b.texte, b.niveau) for b in doc.blocs if b.type == 'titre'] == [('Introduction', 1), ('Contexte du projet', 2)]
    t = next(b for b in doc.blocs if b.type == 'tableau')
    assert t.lignes == [['Poste', 'Coût'], ['Pompe', '45 000']]
    im = next(b for b in doc.blocs if b.type == 'image')
    assert (d / 'img' / im.image).is_file() and im.image == 'd001.png'
    legendes = {b.texte: b.lie_a for b in doc.blocs if b.type == 'legende'}
    assert legendes == {'Tableau 1 : Coûts': t.id, 'Figure 1 : Parcelle': im.id}
    assert doc.source == 'docx' and doc.pages == 2
    assert [b.id for b in doc.blocs] == list(range(1, len(doc.blocs) + 1))


def test_docx_pages_apres_saut(docx_converti):
    doc, _ = docx_converti
    p = [b for b in doc.blocs if b.texte.startswith('Après le saut')]
    assert p[0].page == 2
    assert all(b.page == 1 for b in doc.blocs if b.texte.startswith('Introduction'))


def _pdf_temoin(tmp_path, textes):
    """PDF fabriqué à la main, à la place de la conversion, pour les tests sans convertisseur."""
    return faire_pdf(tmp_path / 'temoin.pdf', [[('para', t) for t in textes]])


def test_docx_titres_en_gras_manuel(tmp_path):
    faire_docx(tmp_path / 'g.docx', [('gras', 'II. Méthodologie'), ('para', LONG), ('gras', '2.1 Terrain'),
                                     ('para', LONG), ('gras', 'Une phrase en gras qui finit par un point.')])
    pdf = _pdf_temoin(tmp_path, ['II. Méthodologie', LONG, '2.1 Terrain', LONG])
    d = extraire_docx(tmp_path / 'g.docx', tmp_path / 'img', pdf)
    assert [(b.texte, b.niveau) for b in d.blocs if b.type == 'titre'] == [('II. Méthodologie', 1), ('2.1 Terrain', 2)]


def test_docx_sommaire_ignore(tmp_path):
    faire_docx(tmp_path / 's.docx', [('titre', 1, 'Sommaire'), ('sommaire', [('Introduction', 2), ('Résultats', 3)]),
                                     ('titre', 1, 'Introduction'), ('para', LONG)])
    pdf = _pdf_temoin(tmp_path, ['Sommaire', 'Introduction', LONG])
    d = extraire_docx(tmp_path / 's.docx', tmp_path / 'img', pdf)
    assert not any('....' in b.texte for b in d.blocs)
    assert [b.texte for b in d.blocs if b.type == 'titre'] == ['Sommaire', 'Introduction']


def test_conversion_trop_longue(monkeypatch, tmp_path):
    faire_docx(tmp_path / 'a.docx', [('para', 'Bonjour')])
    monkeypatch.setattr(conversion, '_soffice', lambda: 'soffice')
    arretes = []

    class Bloque:
        pid = 4242

        def __init__(self, *a, **k):
            self.appels = 0

        def communicate(self, timeout=None):
            self.appels += 1
            if self.appels == 1:
                raise subprocess.TimeoutExpired('soffice', timeout)
            return b'', b''
    monkeypatch.setattr(conversion.subprocess, 'Popen', Bloque)
    monkeypatch.setattr(conversion, '_arreter', lambda p: arretes.append(p.pid))
    with pytest.raises(ConversionImpossible, match='délai'):
        convertir_en_pdf(tmp_path / 'a.docx', tmp_path / 'travail', delai=1)
    assert arretes == [4242]  # le convertisseur et ses enfants sont arrêtés


def test_aucun_convertisseur(monkeypatch, tmp_path):
    faire_docx(tmp_path / 'a.docx', [('para', 'Bonjour')])
    monkeypatch.setattr(conversion.shutil, 'which', lambda nom: None)
    monkeypatch.setattr(conversion, 'SOFFICE_WINDOWS', [])
    monkeypatch.setattr(conversion, '_windows', lambda: False)
    assert not conversion.convertisseur_disponible()
    with pytest.raises(ConversionImpossible, match='aucun convertisseur'):
        convertir_en_pdf(tmp_path / 'a.docx', tmp_path / 'travail')


def test_extraire_choisit_le_bon_lecteur(monkeypatch, tmp_path):
    faire_pdf(tmp_path / 'a.pdf', [[('titre1', 'Introduction'), ('para', LONG)]])

    def interdit(*a, **k):
        raise AssertionError('pas de conversion pour un PDF')
    monkeypatch.setattr(conversion, 'convertir_en_pdf', interdit)
    d = extraire(tmp_path / 'a.pdf', tmp_path / 'img')
    assert d.source == 'pdf' and d.blocs[0].texte == 'Introduction'
