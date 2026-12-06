"""Le travailleur : exécute les tâches longues une par une. Lancer : python -m serveur.travailleur"""
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from serveur.file_taches import ajouter_tache, echouer_tache, prendre_tache, terminer_tache
from serveur.modeles import EtatTache, Fichier, Journal, Tache

CONSERVATION = timedelta(days=7)
INTERVALLE_NETTOYAGE = timedelta(hours=1)


class TypeTacheInconnu(LookupError):
    pass


def _nettoyage_prevu(session: Session) -> bool:
    return session.scalar(select(Tache.id).where(
        Tache.type == 'nettoyer', Tache.etat == EtatTache.attente).limit(1)) is not None


def nettoyer(session: Session, tache: Tache) -> None:
    """Efface les fichiers arrivés au bout des 7 jours, puis se reprogramme dans une heure."""
    maintenant = datetime.now(UTC)
    echus = session.scalars(select(Fichier).where(
        Fichier.supprimer_le <= maintenant, Fichier.supprime_le.is_(None))).all()
    for f in echus:
        try:
            Path(f.chemin).unlink(missing_ok=True)
        except OSError as e:  # fichier ouvert ailleurs, droits… : on réessaiera au prochain passage
            session.add(Journal(niveau='erreur', action='suppression_impossible',
                                detail={'fichier': f.id, 'erreur': f'{type(e).__name__}: {e}'}))
            continue
        f.supprime_le = maintenant
    if not _nettoyage_prevu(session):
        ajouter_tache(session, 'nettoyer', executer_apres=maintenant + INTERVALLE_NETTOYAGE)


TACHES: dict[str, Callable[[Session, Tache], None]] = {'nettoyer': nettoyer}


def executer_une(session: Session) -> bool:
    """Prend une tâche et l'exécute. Renvoie False si la file est vide."""
    tache = prendre_tache(session)
    if tache is None:
        session.commit()
        return False
    session.commit()  # la tâche est « en cours » pour tous : pas de verrou gardé pendant le travail
    tache_id = tache.id
    try:
        fonction = TACHES.get(tache.type)
        if fonction is None:
            raise TypeTacheInconnu(f'Type de tâche inconnu : {tache.type}')
        fonction(session, tache)
        terminer_tache(session, tache)
        session.commit()
    except Exception as e:
        session.rollback()
        tache = session.get(Tache, tache_id)
        if tache is None:  # supprimée entre-temps (commande effacée)
            return True
        message = str(e) if isinstance(e, TypeTacheInconnu) else f'{type(e).__name__}: {e}'
        echouer_tache(session, tache, message)
        session.add(Journal(niveau='erreur', action='tache_echouee',
                            detail={'tache': tache_id, 'type': tache.type,
                                    'essai': tache.essais, 'erreur': message}))
        session.commit()
    return True


BLOCAGE_MAX = timedelta(minutes=15)


def reprendre_taches_bloquees(session: Session, delai: timedelta = BLOCAGE_MAX) -> int:
    """Remet en attente les tâches « en_cours » abandonnées (travailleur arrêté ou planté)."""
    resultat = session.execute(
        update(Tache)
        .where(Tache.etat == EtatTache.en_cours, Tache.prise_le < datetime.now(UTC) - delai)
        .values(etat=EtatTache.attente, executer_apres=func.now()))
    return resultat.rowcount


def tour(fabrique) -> bool:
    """Un passage de la boucle. Ne laisse jamais sortir d'erreur : le travailleur continue."""
    try:
        with fabrique() as session:
            if executer_une(session):
                return True
            if not _nettoyage_prevu(session):
                ajouter_tache(session, 'nettoyer', executer_apres=datetime.now(UTC) + INTERVALLE_NETTOYAGE)
            reprendre_taches_bloquees(session)
            session.commit()
            return False
    except Exception as e:
        print(f'Erreur du travailleur, nouvel essai bientôt : {type(e).__name__}', file=sys.stderr, flush=True)
        return False


def boucle(intervalle_vide: float = 2.0) -> None:
    from serveur.base import creer_moteur, fabrique_sessions
    from serveur.reglages import charger_reglages

    fabrique = fabrique_sessions(creer_moteur(charger_reglages().database_url))
    with fabrique() as session:
        reprendre_taches_bloquees(session, delai=timedelta(0))  # un seul travailleur au démarrage
        if not _nettoyage_prevu(session):
            ajouter_tache(session, 'nettoyer')
        session.commit()
    print('Travailleur prêt (Ctrl+C pour arrêter)', flush=True)
    try:
        while True:
            if not tour(fabrique):
                time.sleep(intervalle_vide)
    except KeyboardInterrupt:
        print('Travailleur arrêté.')


if __name__ == '__main__':
    boucle()
