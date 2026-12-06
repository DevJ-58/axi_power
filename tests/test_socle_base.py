from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from serveur.modeles import Commande, StatutCommande, Tarif
from serveur.reglages import ErreurReglages, charger_reglages


def test_reglages_sans_database_url_nomme_la_variable(monkeypatch, tmp_path):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    monkeypatch.chdir(tmp_path)  # aucun .env ici
    with pytest.raises(ErreurReglages, match='DATABASE_URL'):
        charger_reglages()


def test_adresse_supabase_recoit_le_pilote_psycopg(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv('DATABASE_URL', 'postgresql://u:p@hote:5432/postgres')
    assert charger_reglages().database_url == 'postgresql+psycopg://u:p@hote:5432/postgres'


def test_migration_cree_les_quatre_tarifs(session_test):
    lignes = session_test.scalars(select(Tarif).order_by(Tarif.pages_min)).all()
    assert [(t.pages_min, t.pages_max, t.prix) for t in lignes] == [
        (1, 20, 3000), (21, 50, 5000), (51, 100, 8000), (101, 200, 12000)]


def test_code_commande_unique(session_test):
    for _ in range(2):
        session_test.add(Commande(code='AXI-TEST', whatsapp='+2250700000000',
                                  type_document='memoire', langue='fr',
                                  statut=StatutCommande.creee,
                                  expiration=datetime.now(UTC) + timedelta(days=7)))
    with pytest.raises(IntegrityError):
        session_test.flush()


def test_les_tests_tournent_hors_du_schema_public(session_test):
    from sqlalchemy import text
    assert session_test.execute(text('select current_schema()')).scalar() != 'public'
