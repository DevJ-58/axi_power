"""File de tâches enregistrée en base : survit aux redémarrages, aucune tâche prise deux fois."""
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from serveur.modeles import EtatTache, Tache

ESSAIS_MAX = 3
PAUSE_APRES_ECHEC = timedelta(seconds=30)


def ajouter_tache(session: Session, type: str, commande_id: int | None = None,
                  donnees: dict | None = None, executer_apres: datetime | None = None) -> Tache:
    tache = Tache(type=type, commande_id=commande_id, donnees=donnees or {},
                  etat=EtatTache.attente, essais=0)
    if executer_apres is not None:
        tache.executer_apres = executer_apres
    session.add(tache)
    session.flush()
    return tache


def prendre_tache(session: Session) -> Tache | None:
    """Verrouille la plus ancienne tâche prête ; les autres travailleurs la sautent (SKIP LOCKED)."""
    tache = session.scalar(
        select(Tache)
        .where(Tache.etat == EtatTache.attente, Tache.executer_apres <= func.now())
        .order_by(Tache.executer_apres, Tache.id)
        .limit(1)
        .with_for_update(skip_locked=True))
    if tache is None:
        return None
    tache.etat = EtatTache.en_cours
    tache.essais += 1
    tache.prise_le = datetime.now(UTC)
    session.flush()
    return tache


def terminer_tache(session: Session, tache: Tache) -> None:
    tache.etat = EtatTache.faite
    session.flush()


def echouer_tache(session: Session, tache: Tache, erreur: str) -> None:
    tache.erreur = erreur
    if tache.essais < ESSAIS_MAX:
        tache.etat = EtatTache.attente
        tache.executer_apres = datetime.now(UTC) + PAUSE_APRES_ECHEC * tache.essais
    else:
        tache.etat = EtatTache.echec
    session.flush()
