"""Fichiers abîmés ou piégés : jamais d'erreur brute, toujours un refus propre."""
import random
import time
import zipfile

import pytest
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

import io

from extraction import conversion, extraire
from extraction.refus import FichierRefuse
from extraction.texte import situer
from tests.fabrique_docs import faire_docx, faire_pdf, image_png

LONG = ("Les parcelles familiales de la zone d'étude sont arrosées à la main, sans mesure de l'humidité "
        "du sol, ce qui conduit à des apports d'eau mal ajustés aux besoins réels des cultures.")


@pytest.fixture(scope='module')
def pdf_sain(tmp_path_factory):
    d = tmp_path_factory.mktemp('sain')
    return faire_pdf(d / 'a.pdf', [[('titre1', 'Introduction'), ('para', LONG), ('tableau', [['a', 'b'], ['c', 'd']])],
                                   [('para', LONG), ('image', (200, 120))]]).read_bytes()


@pytest.mark.parametrize('graine', range(40))
def test_pdf_abime_jamais_d_erreur_brute(tmp_path, pdf_sain, graine):
    alea = random.Random(graine)
    octets = bytearray(pdf_sain)
    if graine % 4 == 0:
        octets = octets[:alea.randrange(20, len(octets))]
    else:
        for _ in range(alea.randrange(1, 30)):
            octets[alea.randrange(10, len(octets))] = alea.randrange(256)
    (tmp_path / 'x.pdf').write_bytes(bytes(octets))
    try:
        extraire(tmp_path / 'x.pdf', tmp_path / 'img')
    except FichierRefuse as e:
        assert e.raison in ('illisible', 'scanne', 'type')


def test_page_geante_sans_explosion_memoire(tmp_path):
    c = canvas.Canvas(str(tmp_path / 'g.pdf'), pagesize=(14400, 14400))
    c.setFont('Helvetica', 11)
    for i in range(20):
        c.drawString(100, 14000 - i * 16, LONG[:80])
    c.drawImage(ImageReader(io.BytesIO(image_png())), 100, 100, 11000, 11000)
    c.save()
    d = extraire(tmp_path / 'g.pdf', tmp_path / 'img')
    for b in d.blocs:
        if b.type == 'image':
            from PIL import Image
            with Image.open(tmp_path / 'img' / b.image) as im:
                assert im.width * im.height <= 4_200_000


def test_docx_abime_refuse_avant_conversion(monkeypatch, tmp_path):
    faire_docx(tmp_path / 'a.docx', [('para', LONG)])
    with zipfile.ZipFile(tmp_path / 'a.docx') as z:
        contenu = {n: z.read(n) for n in z.namelist()}
    contenu['word/document.xml'] = contenu['word/document.xml'][: len(contenu['word/document.xml']) // 2]
    with zipfile.ZipFile(tmp_path / 'b.docx', 'w') as z:
        for n, v in contenu.items():
            z.writestr(n, v)

    def interdit(*a, **k):
        raise AssertionError('pas de conversion pour un fichier abîmé')
    monkeypatch.setattr(conversion, 'convertir_en_pdf', interdit)
    with pytest.raises(FichierRefuse) as e:
        extraire(tmp_path / 'b.docx', tmp_path / 'img')
    assert e.value.raison == 'illisible'


def test_situer_rapide_sur_200_pages():
    pages = [f'Page {n}. ' + LONG * 12 for n in range(200)]
    debut = time.perf_counter()
    for n in range(300):
        situer(pages, LONG[:60], depuis=1 + n % 150)
    assert time.perf_counter() - debut < 3


def test_titre_situe_apres_le_sommaire():
    pages = ['Page de garde', 'Sommaire\nIntroduction ........ 3\nConclusion ........ 4',
             'Introduction\n' + LONG, 'Conclusion\n' + LONG]
    assert situer(pages, 'Introduction', depuis=1) == 3
    assert situer(pages, 'Conclusion', depuis=3) == 4


def test_texte_de_page_sans_caracteres_de_controle():
    """PDF de LibreOffice : « é » sort en « e » + caractère de contrôle ; la page doit rester trouvable."""
    from extraction.texte import nettoyer_page, situer
    brut = "Apre\x15s le saut de page, la suite du me\x12moire.\nLigne\tsuivante"
    assert nettoyer_page(brut) == "Apres le saut de page, la suite du memoire.\nLigne\tsuivante"
    pages = ['Introduction', nettoyer_page(brut)]
    assert situer(pages, 'Après le saut de page, la suite du mémoire.') == 2
    assert nettoyer_page('apre(cid:21)s le me(cid:18)moire') == 'apres le memoire'  # même glyphe, lu par pdfplumber


def test_mots_de_pdf_sans_caracteres_de_controle():
    from extraction.pdf import lignes_de_page
    aigu, grave = chr(0x12), chr(0x15)  # ce que LibreOffice laisse à la place des accents

    class Page:
        width, height = 600, 800

        def extract_words(self, **_):
            mot = {'x0': 10, 'x1': 60, 'top': 10, 'bottom': 20, 'size': 12, 'fontname': 'A'}
            return [{**mot, 'text': f'me{aigu}moire'}, {**mot, 'x0': 70, 'x1': 80, 'text': grave}]
    texte = ' '.join(l.texte for l in lignes_de_page(Page(), 1))
    assert aigu not in texte and grave not in texte and 'memoire' in texte


@pytest.mark.parametrize('erreur', [ImportError("cannot import name 'x'"), NameError('x')])
def test_panne_du_code_n_est_pas_un_fichier_abime(monkeypatch, tmp_path, erreur):
    """Une erreur de notre code remonte : la tâche est retentée puis l'étudiant lit « écris-nous »,
    au lieu de « ton fichier est peut-être abîmé »."""
    import extraction
    from extraction import verifier

    def planter(_):
        raise erreur
    monkeypatch.setattr(verifier, 'verifier_fichier', planter)
    (tmp_path / 'm.pdf').write_bytes(b'%PDF-1.4')
    with pytest.raises(type(erreur)):
        extraction.extraire(tmp_path / 'm.pdf', tmp_path / 'images')
