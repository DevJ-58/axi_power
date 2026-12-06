from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from moteur.ia import IAIndisponible, QuotaAtteint
from serveur.file_taches import ajouter_tache
from serveur.modeles import Commande, EtatTache, Journal, StatutCommande, Tache
from serveur.travailleur import TACHES, executer_une


def commande(session):
    c = Commande(code='AXI-TEST-FILE-0001', statut=StatutCommande.creee,
                 expiration=datetime.now(UTC) + timedelta(days=7))
    session.add(c)
    session.flush()
    return c


def relancer_maintenant(session, tache):
    tache.executer_apres = datetime.now(UTC) - timedelta(seconds=1)
    session.commit()


def test_quota_reporte_sans_echouer(session_test, monkeypatch):
    monkeypatch.setitem(TACHES, 'ia', lambda s, t: (_ for _ in ()).throw(QuotaAtteint('quota')))
    c = commande(session_test)
    tache = ajouter_tache(session_test, 'ia', commande_id=c.id)
    session_test.commit()
    delais = []
    for _ in range(5):
        avant = datetime.now(UTC)
        executer_une(session_test)
        session_test.refresh(tache)
        assert tache.etat == EtatTache.attente and tache.essais == 0
        delais.append(round((tache.executer_apres - avant).total_seconds() / 60))
        relancer_maintenant(session_test, tache)
    assert delais == [15, 30, 60, 60, 60]
    session_test.refresh(c)
    assert c.en_file_depuis is not None
    notes = session_test.scalars(select(Journal).where(Journal.action == 'ia_quota')).all()
    assert len(notes) == 5 and notes[0].detail == {'tache': tache.id, 'report': 1}


def test_file_effacee_quand_la_tache_reprend(session_test, monkeypatch):
    etat = {'quota': True}

    def ia(session, tache):
        if etat['quota']:
            raise QuotaAtteint('quota')
    monkeypatch.setitem(TACHES, 'ia', ia)
    c = commande(session_test)
    tache = ajouter_tache(session_test, 'ia', commande_id=c.id)
    session_test.commit()
    executer_une(session_test)
    session_test.refresh(c)
    assert c.en_file_depuis is not None
    etat['quota'] = False
    relancer_maintenant(session_test, tache)
    executer_une(session_test)
    session_test.refresh(c), session_test.refresh(tache)
    assert tache.etat == EtatTache.faite and c.en_file_depuis is None


def test_file_effacee_quand_la_tache_echoue(session_test, monkeypatch):
    erreurs = [QuotaAtteint('q'), IAIndisponible('panne'), IAIndisponible('panne'), IAIndisponible('panne')]
    monkeypatch.setitem(TACHES, 'ia', lambda s, t: (_ for _ in ()).throw(erreurs.pop(0)))
    c = commande(session_test)
    tache = ajouter_tache(session_test, 'ia', commande_id=c.id)
    session_test.commit()
    for _ in range(4):
        executer_une(session_test)
        session_test.refresh(tache)
        relancer_maintenant(session_test, tache)
    session_test.refresh(c)
    assert tache.etat == EtatTache.echec and tache.essais == 3  # le quota n'a pas compté d'essai
    assert c.en_file_depuis is None


def test_ia_indisponible_suit_la_regle_normale(session_test, monkeypatch):
    monkeypatch.setitem(TACHES, 'ia', lambda s, t: (_ for _ in ()).throw(IAIndisponible('panne')))
    tache = ajouter_tache(session_test, 'ia')
    session_test.commit()
    for _ in range(3):
        executer_une(session_test)
        session_test.refresh(tache)
        relancer_maintenant(session_test, tache)
    assert tache.etat == EtatTache.echec


def test_colonnes_en_base(session_test):
    c = commande(session_test)
    maintenant = datetime.now(UTC)
    c.consentement_ia_le, c.en_file_depuis = maintenant, maintenant
    session_test.flush()
    session_test.expire_all()
    relue = session_test.get(Commande, c.id)
    assert relue.consentement_ia_le is not None and relue.en_file_depuis is not None


def test_reglages_ia_par_defaut(monkeypatch):
    from serveur.reglages import Reglages
    for nom in ('IA_FOURNISSEUR', 'GEMINI_API_KEY', 'IA_MODELE'):
        monkeypatch.delenv(nom, raising=False)
    r = Reglages(_env_file=None, database_url='postgresql://x/y')
    assert (r.ia_fournisseur, r.gemini_api_key, r.ia_modele) == ('simule', '', 'gemini-3.1-flash-lite')


@pytest.mark.parametrize('valeur', ['simule', 'gemini'])
def test_reglages_ia_lus(monkeypatch, valeur):
    from serveur.reglages import Reglages
    monkeypatch.setenv('IA_FOURNISSEUR', valeur)
    assert Reglages(_env_file=None, database_url='postgresql://x/y').ia_fournisseur == valeur
