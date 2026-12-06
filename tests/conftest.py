"""Base de test : le schéma SCHEMA_TESTS du projet Supabase, jamais « public »."""
import os

import pytest
from sqlalchemy import text


def _url_et_schema():
    from serveur.reglages import ErreurReglages, charger_reglages
    try:
        r = charger_reglages()
    except ErreurReglages:
        return None, None
    return r.database_url, r.schema_tests


@pytest.fixture(scope='session')
def moteur_test():
    url, schema = _url_et_schema()
    if not url:
        pytest.skip('PostgreSQL de test non configuré (DATABASE_URL dans .env)')
    if schema in ('', 'public'):
        raise RuntimeError('SCHEMA_TESTS ne doit jamais être « public » : les tests vident les tables.')
    from serveur.base import creer_moteur, migrer
    migrer(url, schema)
    moteur = creer_moteur(url, schema)
    yield moteur
    moteur.dispose()


@pytest.fixture
def fabrique_test(moteur_test):
    from serveur.base import fabrique_sessions, requete_vidage
    from serveur.modeles import Base
    _, schema = _url_et_schema()
    tables = [t.name for t in Base.metadata.sorted_tables if t.name != 'tarifs']
    with moteur_test.begin() as c:
        courant = c.execute(text('select current_schema()')).scalar()
        if courant != schema:
            raise RuntimeError(f'Connexion dans le schéma {courant!r} au lieu de {schema!r} : '
                               "utiliser l'adresse « Session pooler » (port 5432) de Supabase.")
        c.execute(text(requete_vidage(schema, tables)))
    return fabrique_sessions(moteur_test)


@pytest.fixture
def session_test(fabrique_test):
    s = fabrique_test()
    yield s
    s.rollback()
    s.close()
