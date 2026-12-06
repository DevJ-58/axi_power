from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from serveur.file_taches import ajouter_tache
from serveur.modeles import EtatTache, Fichier, Journal, Tache
from serveur.travailleur import CONSERVATION, TACHES, executer_une


def test_nettoyer_efface_seulement_les_fichiers_echus(session_test, tmp_path):
    vieux = tmp_path / 'vieux.docx'; vieux.write_bytes(b'x')
    recent = tmp_path / 'recent.docx'; recent.write_bytes(b'x')
    maintenant = datetime.now(UTC)
    session_test.add_all([
        Fichier(role='source', chemin=str(vieux), supprimer_le=maintenant - timedelta(minutes=1)),
        Fichier(role='source', chemin=str(recent), supprimer_le=maintenant + CONSERVATION)])
    ajouter_tache(session_test, 'nettoyer')
    session_test.commit()
    assert executer_une(session_test) is True
    assert not vieux.exists() and recent.exists()


def test_nettoyer_supporte_un_fichier_deja_absent(session_test, tmp_path):
    f = Fichier(role='source', chemin=str(tmp_path / 'parti.pdf'),
                supprimer_le=datetime.now(UTC) - timedelta(days=1))
    session_test.add(f)
    ajouter_tache(session_test, 'nettoyer')
    session_test.commit()
    executer_une(session_test)
    session_test.refresh(f)
    assert f.supprime_le is not None


def test_nettoyer_se_reprogramme_une_seule_fois(session_test):
    ajouter_tache(session_test, 'nettoyer')
    session_test.commit()
    executer_une(session_test)
    en_attente = session_test.scalars(select(Tache).where(
        Tache.type == 'nettoyer', Tache.etat == EtatTache.attente)).all()
    assert len(en_attente) == 1


def test_tache_qui_plante_est_journalisee_et_la_suivante_passe(session_test, monkeypatch):
    monkeypatch.setitem(TACHES, 'boum', lambda s, t: 1 / 0)
    monkeypatch.setitem(TACHES, 'ok', lambda s, t: None)
    ajouter_tache(session_test, 'boum')
    ajouter_tache(session_test, 'ok')
    session_test.commit()
    executer_une(session_test)
    executer_une(session_test)
    etats = {t.type: t.etat for t in session_test.scalars(select(Tache))}
    assert etats['boum'] == EtatTache.attente and etats['ok'] == EtatTache.faite
    assert session_test.scalar(select(Journal).where(Journal.niveau == 'erreur')) is not None


def test_type_inconnu(session_test):
    t = ajouter_tache(session_test, 'mystere')
    session_test.commit()
    executer_une(session_test)
    session_test.refresh(t)
    assert t.erreur == 'Type de tâche inconnu : mystere'


def test_file_vide(session_test):
    assert executer_une(session_test) is False
