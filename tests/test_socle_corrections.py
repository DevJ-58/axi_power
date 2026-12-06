"""Corrections après la relecture finale du socle."""
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import select

from serveur.base import creer_moteur, fabrique_sessions, requete_vidage
from serveur.file_taches import ajouter_tache, prendre_tache
from serveur.modeles import EtatTache, Fichier, Journal, Tache
from serveur.travailleur import executer_une, reprendre_taches_bloquees, tour


def test_vidage_qualifie_par_le_schema():
    assert requete_vidage('tests', ['commandes', 'taches']) == \
        'TRUNCATE tests.commandes, tests.taches RESTART IDENTITY CASCADE'


def test_vidage_refuse_public():
    with pytest.raises(ValueError):
        requete_vidage('public', ['commandes'])


def test_tour_survit_a_une_base_injoignable():
    morte = fabrique_sessions(creer_moteur('postgresql+psycopg://axi:x@localhost:1/rien', delai_connexion=2))
    assert tour(morte) is False  # aucune exception : le travailleur continue


def test_tour_replanifie_le_nettoyage_s_il_a_disparu(fabrique_test):
    assert tour(fabrique_test) is False  # file vide
    with fabrique_test() as s:
        assert s.scalar(select(Tache).where(Tache.type == 'nettoyer',
                                            Tache.etat == EtatTache.attente)) is not None


def test_reprendre_les_taches_bloquees(session_test):
    ajouter_tache(session_test, 'vieille'); ajouter_tache(session_test, 'recente')
    session_test.commit()
    vieille = prendre_tache(session_test); recente = prendre_tache(session_test)
    vieille.prise_le = datetime.now(UTC) - timedelta(hours=1)
    session_test.commit()
    assert reprendre_taches_bloquees(session_test) == 1
    session_test.commit()
    session_test.refresh(vieille); session_test.refresh(recente)
    assert vieille.etat == EtatTache.attente and recente.etat == EtatTache.en_cours


def test_un_fichier_bloque_n_empeche_pas_les_autres(session_test, tmp_path, monkeypatch):
    bloque = tmp_path / 'ouvert.docx'; bloque.write_bytes(b'x')
    libre = tmp_path / 'libre.docx'; libre.write_bytes(b'x')
    vraie_unlink = Path.unlink

    def unlink(self, missing_ok=False):
        if self.name == 'ouvert.docx':
            raise PermissionError('fichier ouvert')
        return vraie_unlink(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, 'unlink', unlink)
    passe = datetime.now(UTC) - timedelta(minutes=1)
    session_test.add_all([Fichier(role='source', chemin=str(bloque), supprimer_le=passe),
                          Fichier(role='source', chemin=str(libre), supprimer_le=passe)])
    t = ajouter_tache(session_test, 'nettoyer'); session_test.commit()
    executer_une(session_test)
    session_test.refresh(t)
    assert t.etat == EtatTache.faite and not libre.exists() and bloque.exists()
    assert session_test.scalar(select(Journal).where(Journal.action == 'suppression_impossible')) is not None
