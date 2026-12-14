"""Lecture des documents d'étudiants (Word et PDF), sans IA."""
import logging
import tempfile
from pathlib import Path

journal = logging.getLogger('axi.extraction')


def extraire(chemin: Path, dossier_images: Path, dossier_travail: Path | None = None):
    """Vérifie le fichier puis le lit : un PDF directement, un Word après sa conversion en PDF.
    Seules sortent FichierRefuse (message pour l'étudiant) et ConversionImpossible (souci du serveur)."""
    from extraction.conversion import ConversionImpossible
    from extraction.refus import FichierRefuse

    try:
        return _extraire(Path(chemin), Path(dossier_images), dossier_travail)
    except (FichierRefuse, ConversionImpossible):
        raise
    except (ImportError, NameError):  # panne de notre code, pas un fichier abîmé : la tâche réessaie
        # (pas SyntaxError : un Word abîmé lève XMLSyntaxError, qui en hérite)
        raise
    except Exception as e:  # fichier abîmé que les bibliothèques n'ont pas su lire, ou trop gros pour la mémoire
        journal.warning('lecture impossible de %s : %r', Path(chemin).name, e)
        raise FichierRefuse('illisible') from None


def _extraire(chemin: Path, dossier_images: Path, dossier_travail: Path | None):
    from extraction import conversion
    from extraction.docx import extraire_docx
    from extraction.pdf import extraire_pdf
    from extraction.verifier import verifier_fichier

    if verifier_fichier(chemin) == 'pdf':
        return extraire_pdf(chemin, dossier_images)

    from docx import Document
    Document(str(chemin))  # un Word abîmé est refusé ici, avant une conversion qui peut durer deux minutes
    if dossier_travail is not None:
        return extraire_docx(chemin, dossier_images, conversion.convertir_en_pdf(chemin, Path(dossier_travail)))
    with tempfile.TemporaryDirectory(prefix='axi_conv_') as travail:
        return extraire_docx(chemin, dossier_images, conversion.convertir_en_pdf(chemin, Path(travail)))
