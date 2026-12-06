"""Vérifie un fichier envoyé avant de l'ouvrir : vrai type, taille, macros, chiffrement, archive piégée."""
import math
import zipfile
from pathlib import Path
from typing import Literal

from extraction.refus import FichierRefuse

TAILLE_MAX = 25 * 1024 * 1024
PAGES_MAX = 200
DECOMPRESSE_MAX = 300 * 1024 * 1024


def _verifier_docx(chemin: Path) -> None:
    try:
        with zipfile.ZipFile(chemin) as z:
            noms = set(z.namelist())
            if 'word/document.xml' not in noms:
                raise FichierRefuse('type')
            if sum(i.file_size for i in z.infolist()) > DECOMPRESSE_MAX:
                raise FichierRefuse('illisible')
            types = z.read('[Content_Types].xml') if '[Content_Types].xml' in noms else b''
            if 'word/vbaProject.bin' in noms or b'macroEnabled' in types:
                raise FichierRefuse('macros')
    except zipfile.BadZipFile:
        raise FichierRefuse('illisible') from None


def _verifier_pdf(chemin: Path) -> None:
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError
    try:
        lecteur = PdfReader(chemin)
        if lecteur.is_encrypted:
            raise FichierRefuse('protege')
        len(lecteur.pages)
    except FichierRefuse:
        raise
    except (PdfReadError, ValueError, KeyError, OSError, IndexError, TypeError):
        raise FichierRefuse('illisible') from None


def verifier_fichier(chemin: Path) -> Literal['docx', 'pdf']:
    chemin = Path(chemin)
    taille = chemin.stat().st_size
    if taille > TAILLE_MAX:
        raise FichierRefuse('taille', mo=math.ceil(taille / 1024 / 1024))
    with open(chemin, 'rb') as f:
        tete = f.read(8)
    if tete.startswith(b'%PDF-'):
        _verifier_pdf(chemin)
        return 'pdf'
    if tete.startswith(b'PK\x03\x04'):
        _verifier_docx(chemin)
        return 'docx'
    if tete.startswith(b'\xd0\xcf\x11\xe0'):
        raise FichierRefuse('ancien_word')
    raise FichierRefuse('type')
