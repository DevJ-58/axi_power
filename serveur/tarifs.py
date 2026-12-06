"""Prix d'une commande, calculé par le serveur à partir des tranches enregistrées en base."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from serveur.modeles import Tarif


class PagesHorsLimite(ValueError):
    def __init__(self, pages: int, mini: int, maxi: int):
        self.pages = pages
        super().__init__(f'Le document fait {pages} pages : axi_power accepte de {mini} à {maxi} pages.')


def prix_pour(session: Session, pages: int) -> int:
    prix = session.scalar(select(Tarif.prix).where(Tarif.pages_min <= pages, Tarif.pages_max >= pages)
                          .order_by(Tarif.pages_min).limit(1))
    if prix is None:
        mini, maxi = session.execute(select(func.min(Tarif.pages_min), func.max(Tarif.pages_max))).one()
        raise PagesHorsLimite(pages, mini, maxi)
    return prix
