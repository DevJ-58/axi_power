"""Connexion à PostgreSQL et migrations."""
import re
from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

RACINE = Path(__file__).resolve().parent.parent
_NOM_SCHEMA = re.compile(r'^[a-z_][a-z0-9_]*$')


def _verifier_schema(schema: str) -> str:
    if not _NOM_SCHEMA.match(schema):
        raise ValueError(f'Nom de schéma invalide : {schema!r}')
    return schema


def creer_moteur(url: str, schema: str = 'public', delai_connexion: int = 20) -> Engine:
    """Moteur SQLAlchemy ; chaque connexion travaille dans `schema`."""
    schema = _verifier_schema(schema)
    moteur = create_engine(url, pool_pre_ping=True, connect_args={'connect_timeout': delai_connexion})
    if schema != 'public':
        @event.listens_for(moteur, 'connect')
        def _schema(conn, _):
            with conn.cursor() as cur:
                cur.execute(f'SET search_path TO {schema}')
            conn.commit()
    return moteur


def requete_vidage(schema: str, tables: list[str]) -> str:
    """TRUNCATE qualifié par le schéma : ne dépend jamais du search_path. Refuse « public »."""
    schema = _verifier_schema(schema)
    if schema == 'public':
        raise ValueError('Vider les tables de « public » est interdit : ce sont les vraies données.')
    return 'TRUNCATE ' + ', '.join(f'{schema}.{_verifier_schema(t)}' for t in tables) + ' RESTART IDENTITY CASCADE'


def fabrique_sessions(moteur: Engine) -> sessionmaker[Session]:
    return sessionmaker(moteur, expire_on_commit=False)


def migrer(url: str, schema: str = 'public') -> None:
    """Applique toutes les migrations Alembic dans `schema` (créé s'il manque)."""
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(RACINE / 'alembic.ini'))
    cfg.set_main_option('script_location', str(RACINE / 'serveur' / 'migrations'))
    cfg.attributes['url'] = url
    cfg.attributes['schema'] = _verifier_schema(schema)
    command.upgrade(cfg, 'head')
