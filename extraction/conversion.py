"""Conversion d'un Word en PDF (LibreOffice, sinon Word sous Windows) pour savoir sur quelle page tombe chaque bloc."""
import os
import shutil
import subprocess
from pathlib import Path

SOFFICE_WINDOWS = [Path(r'C:\Program Files\LibreOffice\program\soffice.exe'),
                   Path(r'C:\Program Files (x86)\LibreOffice\program\soffice.exe')]

# Les chemins passent par des variables d'environnement : aucun nom de fichier n'est collé dans le script.
SCRIPT_WORD = r"""
$ErrorActionPreference = 'Stop'
$w = New-Object -ComObject Word.Application
try {
  $w.Visible = $false
  $w.DisplayAlerts = 0
  $d = $w.Documents.Open($env:AXI_SOURCE, $false, $true, $false)
  try { $d.ExportAsFixedFormat($env:AXI_SORTIE, 17) } finally { $d.Close(0) }
} finally {
  $w.Quit()
  [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($w)
}
"""


class ConversionImpossible(RuntimeError):
    pass


def _windows() -> bool:
    return os.name == 'nt'


def _soffice() -> str | None:
    trouve = shutil.which('soffice') or shutil.which('libreoffice')
    if trouve:
        return trouve
    return next((str(p) for p in SOFFICE_WINDOWS if p.exists()), None)


def convertisseur_disponible() -> bool:
    return bool(_soffice()) or _windows()


def convertir_en_pdf(docx: Path, dossier: Path, delai: float = 120) -> Path:
    docx, dossier = Path(docx).resolve(), Path(dossier).resolve()
    dossier.mkdir(parents=True, exist_ok=True)
    sortie = dossier / (docx.stem + '.pdf')
    env = None
    soffice = _soffice()
    if soffice:
        # un profil LibreOffice propre à la conversion : deux conversions en même temps ne se bloquent pas
        profil = (dossier / 'profil_lo').as_uri()
        commande = [soffice, f'-env:UserInstallation={profil}', '--headless', '--convert-to', 'pdf',
                    '--outdir', str(dossier), str(docx)]
    elif _windows():
        commande = ['powershell', '-NoProfile', '-NonInteractive', '-Command', SCRIPT_WORD]
        env = {**os.environ, 'AXI_SOURCE': str(docx), 'AXI_SORTIE': str(sortie)}
    else:
        raise ConversionImpossible('aucun convertisseur')
    try:
        resultat = subprocess.run(commande, capture_output=True, timeout=delai, env=env)
    except subprocess.TimeoutExpired:
        raise ConversionImpossible('délai dépassé') from None
    except FileNotFoundError:
        raise ConversionImpossible('aucun convertisseur') from None
    if not sortie.is_file():
        erreur = (resultat.stderr or b'').decode('utf-8', 'replace').strip()[:300]
        raise ConversionImpossible(f'échec de la conversion : {erreur}')
    return sortie


def compter_pages(chemin: Path, dossier_travail: Path) -> int:
    from pypdf import PdfReader

    chemin = Path(chemin)
    if chemin.read_bytes()[:4] == b'%PDF':
        return len(PdfReader(chemin).pages)
    return len(PdfReader(convertir_en_pdf(chemin, dossier_travail)).pages)
