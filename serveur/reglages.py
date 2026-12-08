"""Réglages du serveur, lus dans .env (jamais commité) ou dans les variables d'environnement."""
import re
from pathlib import Path

from pydantic import ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ErreurReglages(RuntimeError):
    pass


class Reglages(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', extra='ignore')

    database_url: str
    schema_tests: str = 'tests'
    dossier_donnees: Path = Path('donnees')
    # IA : « simule » (réponses écrites d'avance, sans clé), « gemini » ou « groq »
    ia_fournisseur: str = 'simule'
    gemini_api_key: str = ''
    ia_modele: str = 'gemini-3.1-flash-lite'
    groq_api_key: str = ''
    groq_modele: str = 'openai/gpt-oss-120b'

    @field_validator('database_url')
    @classmethod
    def _pilote_psycopg(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError('vide')
        # Supabase donne « postgresql://… » : on précise le pilote psycopg 3.
        return re.sub(r'^postgres(?:ql)?(?:\+\w+)?://', 'postgresql+psycopg://', v)


def charger_reglages() -> Reglages:
    try:
        return Reglages()
    except ValidationError as e:
        noms = sorted({str(err['loc'][0]).upper() for err in e.errors()})
        raise ErreurReglages('Variable manquante dans .env : ' + ', '.join(noms)) from None
