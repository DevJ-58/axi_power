"""Lecture des documents d'étudiants (Word et PDF), sans IA."""
import tempfile
from pathlib import Path


def extraire(chemin: Path, dossier_images: Path, dossier_travail: Path | None = None):
    """Vérifie le fichier puis le lit : un PDF directement, un Word après sa conversion en PDF."""
    from extraction import conversion
    from extraction.docx import extraire_docx
    from extraction.pdf import extraire_pdf
    from extraction.verifier import verifier_fichier

    chemin = Path(chemin)
    if verifier_fichier(chemin) == 'pdf':
        return extraire_pdf(chemin, dossier_images)
    if dossier_travail is not None:
        return extraire_docx(chemin, dossier_images, conversion.convertir_en_pdf(chemin, dossier_travail))
    with tempfile.TemporaryDirectory(prefix='axi_conv_') as travail:
        return extraire_docx(chemin, dossier_images, conversion.convertir_en_pdf(chemin, Path(travail)))
