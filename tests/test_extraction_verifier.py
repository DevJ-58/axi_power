import json
import zipfile

import pytest
from pypdf import PdfReader, PdfWriter

from extraction.modele import Bloc, DocumentExtrait
from extraction.refus import FichierRefuse
from extraction.verifier import TAILLE_MAX, verifier_fichier
from tests.fabrique_docs import faire_docx, faire_pdf


def test_pdf_et_docx_reconnus(tmp_path):
    faire_pdf(tmp_path / 'a.pdf', [[('para', 'Bonjour')]])
    faire_docx(tmp_path / 'b.docx', [('para', 'Bonjour')])
    assert verifier_fichier(tmp_path / 'a.pdf') == 'pdf'
    assert verifier_fichier(tmp_path / 'b.docx') == 'docx'


@pytest.mark.parametrize('contenu, raison', [
    (b'Bonjour', 'type'),
    (b'\xd0\xcf\x11\xe0' + b'\0' * 600, 'ancien_word'),
    (b'%PDF-1.4 abime', 'illisible'),
    (b'PK\x03\x04 pas vraiment un zip', 'illisible'),
])
def test_refus_par_contenu(tmp_path, contenu, raison):
    f = tmp_path / 'faux.pdf'
    f.write_bytes(contenu)
    with pytest.raises(FichierRefuse) as e:
        verifier_fichier(f)
    assert e.value.raison == raison and e.value.message


def test_trop_lourd(tmp_path):
    f = tmp_path / 'gros.pdf'
    with open(f, 'wb') as h:
        h.write(b'%PDF-1.4\n')
        h.truncate(TAILLE_MAX + 1)
    with pytest.raises(FichierRefuse) as e:
        verifier_fichier(f)
    assert e.value.raison == 'taille' and '25 Mo' in e.value.message


def test_pdf_protege(tmp_path):
    faire_pdf(tmp_path / 'a.pdf', [[('para', 'Secret')]])
    w = PdfWriter(clone_from=PdfReader(tmp_path / 'a.pdf'))
    w.encrypt('x')
    w.write(tmp_path / 'p.pdf')
    with pytest.raises(FichierRefuse) as e:
        verifier_fichier(tmp_path / 'p.pdf')
    assert e.value.raison == 'protege'


def test_docx_a_macros(tmp_path):
    faire_docx(tmp_path / 'm.docx', [('para', 'Bonjour')])
    with zipfile.ZipFile(tmp_path / 'm.docx', 'a') as z:
        z.writestr('word/vbaProject.bin', b'\0' * 10)
    with pytest.raises(FichierRefuse) as e:
        verifier_fichier(tmp_path / 'm.docx')
    assert e.value.raison == 'macros'


def test_zip_sans_word(tmp_path):
    with zipfile.ZipFile(tmp_path / 'z.docx', 'w') as z:
        z.writestr('a.txt', 'bonjour')
    with pytest.raises(FichierRefuse) as e:
        verifier_fichier(tmp_path / 'z.docx')
    assert e.value.raison == 'type'


def test_json_aller_retour():
    d = DocumentExtrait('pdf', 2, [Bloc(1, 'titre', 1, 'Introduction', niveau=1),
                                   Bloc(2, 'tableau', 2, lignes=[['a', 'b']])], ['Introduction', 'a b'], [])
    assert DocumentExtrait.depuis_dict(json.loads(json.dumps(d.vers_dict()))) == d
