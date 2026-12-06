import io
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select

from serveur.envois import enregistrer_envoi, etat_envoi
from serveur.modeles import Commande, EtatTache, Fichier, StatutCommande, Tache
from serveur.travailleur import executer_une
from tests.fabrique_docs import faire_pdf, faire_pdf_image


def envoyer(fabrique, dossier, chemin) -> str:
    with fabrique() as s:
        code = enregistrer_envoi(s, dossier, Path(chemin).name, io.BytesIO(Path(chemin).read_bytes())).code
        s.commit()
    return code


def test_lecture_pdf_donne_pages_et_prix(fabrique_test, tmp_path):
    pages = [[('titre1', f'Partie {n}'), ('para', f'Texte suivi de la page {n}, assez long pour être lu. ' * 8)]
             for n in (1, 2, 3)]
    code = envoyer(fabrique_test, tmp_path / 'd', faire_pdf(tmp_path / 'memoire.pdf', pages))
    with fabrique_test() as s:
        assert executer_une(s)
    with fabrique_test() as s:
        c = s.scalar(select(Commande).where(Commande.code == code))
        assert (c.pages, c.prix, c.refus) == (3, 3000, None)
        t = s.scalar(select(Tache).where(Tache.commande_id == c.id))
        assert t.etat == EtatTache.faite
        extrait = s.scalar(select(Fichier).where(Fichier.commande_id == c.id, Fichier.role == 'extrait'))
        assert json.loads(Path(extrait.chemin).read_text(encoding='utf-8'))['pages'] == 3
        assert abs(extrait.supprimer_le - (datetime.now(UTC) + timedelta(days=7))) < timedelta(minutes=5)
        assert etat_envoi(s, code)['etat'] == 'pret'


def test_lecture_pdf_scanne_refuse(fabrique_test, tmp_path):
    code = envoyer(fabrique_test, tmp_path / 'd', faire_pdf_image(tmp_path / 'scan.pdf', 4))
    with fabrique_test() as s:
        assert executer_une(s)
    with fabrique_test() as s:
        c = s.scalar(select(Commande).where(Commande.code == code))
        assert c.refus == 'scanne' and c.statut == StatutCommande.echec
        assert s.scalar(select(Tache).where(Tache.commande_id == c.id)).etat == EtatTache.faite
        j = etat_envoi(s, code)
        assert j['etat'] == 'refuse' and 'photos de pages' in j['message']


def test_lecture_conversion_impossible_retentee(fabrique_test, tmp_path, monkeypatch):
    from extraction.conversion import ConversionImpossible

    def panne(*a, **k):
        raise ConversionImpossible('LibreOffice absent')
    monkeypatch.setattr('extraction.extraire', panne)
    pages = [[('titre1', 'Introduction'), ('para', 'Texte.')]]
    code = envoyer(fabrique_test, tmp_path / 'd', faire_pdf(tmp_path / 'memoire.pdf', pages))
    for essai in (1, 2, 3):
        with fabrique_test() as s:
            assert executer_une(s)
        with fabrique_test() as s:
            c = s.scalar(select(Commande).where(Commande.code == code))
            t = s.scalar(select(Tache).where(Tache.commande_id == c.id))
            assert t.essais == essai and 'ConversionImpossible' in t.erreur
            if essai < 3:
                assert t.etat == EtatTache.attente and etat_envoi(s, code)['etat'] == 'lecture'
                t.executer_apres = datetime.now(UTC) - timedelta(seconds=1)  # sans attendre la pause
                s.commit()
            else:
                assert t.etat == EtatTache.echec and etat_envoi(s, code)['etat'] == 'echec'


def test_lecture_trop_de_pages_refusee(fabrique_test, tmp_path, monkeypatch):
    from extraction.modele import DocumentExtrait
    monkeypatch.setattr('extraction.extraire', lambda *a, **k: DocumentExtrait('pdf', 250, [], ['x'] * 250))
    pages = [[('titre1', 'Introduction'), ('para', 'Texte.')]]
    code = envoyer(fabrique_test, tmp_path / 'd', faire_pdf(tmp_path / 'memoire.pdf', pages))
    with fabrique_test() as s:
        assert executer_une(s)
    with fabrique_test() as s:
        c = s.scalar(select(Commande).where(Commande.code == code))
        assert c.refus == 'pages' and c.statut == StatutCommande.echec and c.pages == 250 and c.prix is None
        assert etat_envoi(s, code)['etat'] == 'refuse'


def test_refus_pages_ou_panne_apres_extraction_ne_laisse_aucune_image(fabrique_test, tmp_path, monkeypatch):
    from extraction.modele import DocumentExtrait

    def extraire_avec_image(source, dossier_images, *a, **k):
        Path(dossier_images).mkdir(parents=True, exist_ok=True)
        (Path(dossier_images) / 'p1.png').write_bytes(b'x')
        return DocumentExtrait('pdf', 250, [], ['x'] * 250)
    monkeypatch.setattr('extraction.extraire', extraire_avec_image)
    pages = [[('titre1', 'Introduction'), ('para', 'Texte.')]]
    envoyer(fabrique_test, tmp_path / 'd', faire_pdf(tmp_path / 'memoire.pdf', pages))
    with fabrique_test() as s:
        assert executer_une(s)
    assert not list((tmp_path / 'd').rglob('images/*')) and not list((tmp_path / 'd').rglob('extrait.json'))

    def panne(*a, **k):
        raise OSError('base injoignable')
    monkeypatch.setattr('serveur.travailleur.prix_pour', panne)
    envoyer(fabrique_test, tmp_path / 'e', faire_pdf(tmp_path / 'memoire2.pdf', pages))
    monkeypatch.setattr('extraction.extraire', lambda src, di, *a, **k: (extraire_avec_image(src, di), DocumentExtrait('pdf', 3, [], ['x'] * 3))[1])
    with fabrique_test() as s:
        assert executer_une(s)
    assert not list((tmp_path / 'e').rglob('images/*')) and not list((tmp_path / 'e').rglob('extrait.json'))
