"""L'API d'axi_power. Lancer : python -m uvicorn serveur.api:creer_app --factory --reload"""
from collections.abc import Iterator

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from serveur.modeles import Tarif


class TarifSortie(BaseModel):
    pages_min: int
    pages_max: int
    prix: int


def _session(request: Request) -> Iterator[Session]:
    with request.app.state.fabrique() as session:
        yield session


def creer_app(fabrique: sessionmaker | None = None) -> FastAPI:
    if fabrique is None:
        from serveur.base import creer_moteur, fabrique_sessions
        from serveur.reglages import charger_reglages
        fabrique = fabrique_sessions(creer_moteur(charger_reglages().database_url))

    app = FastAPI(title='axi_power', version='0.1.0')
    app.state.fabrique = fabrique

    @app.get('/api/sante')
    def sante(session: Session = Depends(_session)):
        try:
            session.execute(text('SELECT 1'))
        except SQLAlchemyError:
            return JSONResponse({'etat': 'degrade', 'base': 'injoignable'}, status_code=503)
        return {'etat': 'ok', 'base': 'ok'}

    @app.get('/api/tarifs', response_model=list[TarifSortie])
    def tarifs(session: Session = Depends(_session)):
        return session.scalars(select(Tarif).order_by(Tarif.pages_min)).all()

    return app
