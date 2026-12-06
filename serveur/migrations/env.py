"""Alembic : applique les migrations dans le schéma demandé (« public » par défaut)."""
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, text

from serveur.base import _verifier_schema
from serveur.modeles import Base
from serveur.reglages import charger_reglages

cfg = context.config
if cfg.config_file_name and not cfg.attributes:
    fileConfig(cfg.config_file_name)

url = cfg.attributes.get('url') or charger_reglages().database_url
schema = _verifier_schema(cfg.attributes.get('schema')
                          or context.get_x_argument(as_dictionary=True).get('schema', 'public'))

moteur = create_engine(url, connect_args={'connect_timeout': 20})
with moteur.connect() as connexion:
    connexion.execute(text(f'CREATE SCHEMA IF NOT EXISTS {schema}'))
    connexion.execute(text(f'SET search_path TO {schema}'))
    connexion.commit()
    context.configure(connection=connexion, target_metadata=Base.metadata,
                      version_table_schema=schema)
    with context.begin_transaction():
        context.run_migrations()
moteur.dispose()
