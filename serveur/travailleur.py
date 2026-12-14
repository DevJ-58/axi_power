"""Le travailleur : exécute les tâches longues une par une. Lancer : python -m serveur.travailleur"""
import json
import shutil
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from moteur.ia import QuotaAtteint, ReponseInvalide
from serveur.file_taches import ESSAIS_MAX, ajouter_tache, echouer_tache, prendre_tache, terminer_tache
from serveur.modeles import Commande, EtatTache, Fichier, Journal, StatutCommande, Tache
from serveur.tarifs import PagesHorsLimite, prix_pour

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


def lire_document(session: Session, tache: Tache) -> None:
    """Lit le document envoyé, range ce qui en est extrait, puis pose le nombre de pages et le prix.
    Un fichier refusé n'est pas une panne : la tâche se termine et l'étudiant voit le message.
    Une autre erreur (conversion impossible…) remonte, et la file retente la tâche."""
    import extraction
    from extraction.refus import FichierRefuse

    commande = session.get(Commande, tache.commande_id)
    source = Path(tache.donnees['source'])
    dossier_images = source.parent / 'images'
    extrait = source.parent / 'extrait.json'

    def effacer_sorties():  # images et extrait sans ligne en base ne seraient jamais effacés
        shutil.rmtree(dossier_images, ignore_errors=True)
        extrait.unlink(missing_ok=True)

    effacer_sorties()  # restes d'un essai précédent
    try:
        doc = extraction.extraire(source, dossier_images)
    except FichierRefuse as e:
        effacer_sorties()
        commande.refus, commande.statut = e.raison, StatutCommande.echec
        return
    except BaseException:
        effacer_sorties()
        raise
    try:
        commande.pages = doc.pages
        try:
            commande.prix = prix_pour(session, doc.pages)
        except PagesHorsLimite:
            effacer_sorties()
            commande.refus, commande.statut = 'pages', StatutCommande.echec
            return
        extrait.write_text(json.dumps(doc.vers_dict(), ensure_ascii=False), encoding='utf-8')
        supprimer_le = datetime.now(UTC) + CONSERVATION
        session.add(Fichier(commande_id=commande.id, role='extrait', chemin=str(extrait), supprimer_le=supprimer_le))
        for image in sorted(dossier_images.glob('*')) if dossier_images.is_dir() else []:
            session.add(Fichier(commande_id=commande.id, role='images', chemin=str(image), supprimer_le=supprimer_le))
        session.flush()
    except BaseException:
        effacer_sorties()
        raise

def analyser(session: Session, tache: Tache) -> None:
    """Une étape de l'analyse (un appel à l'IA) ; s'il en reste, une nouvelle tâche reprend la suite."""
    from moteur.analyse import etape

    # une seule chaîne par commande : si une autre tient déjà la commande (appel IA long, tâche crue
    # bloquée puis reprise), celle-ci s'arrête sans rien faire
    commande = session.scalar(select(Commande).where(Commande.id == tache.commande_id)
                              .with_for_update(skip_locked=True))
    if commande is None or etape(session, commande) != 'suite':
        return
    autre = session.scalar(select(Tache.id).where(
        Tache.commande_id == commande.id, Tache.type == 'analyser', Tache.id != tache.id,
        Tache.etat.in_((EtatTache.attente, EtatTache.en_cours))).limit(1))
    if autre is None:
        ajouter_tache(session, 'analyser', commande_id=commande.id)


def _analyse_ratee(session: Session, tache: Tache) -> None:
    """Une analyse abandonnée met la commande en échec : l'étudiant le verra, il n'a rien payé."""
    if tache.type == 'analyser' and tache.etat == EtatTache.echec and tache.commande_id is not None:
        commande = session.get(Commande, tache.commande_id)
        if commande is not None:
            commande.statut, commande.refus = StatutCommande.echec, 'analyse'


def generer(session: Session, tache: Tache) -> None:
    """Fabrique le .pptx et les images d'aperçu d'un plan validé (serveur/apercu.py)."""
    from serveur.apercu import generer as fabriquer
    fabriquer(session, tache)


TACHES: dict[str, Callable[[Session, Tache], None]] = {'nettoyer': nettoyer, 'lire_document': lire_document,
                                                       'analyser': analyser, 'generer': generer}


REPORTS_QUOTA = (15, 30, 60)  # minutes : 15, puis 30, puis 60 au plus
MARGE_QUOTA_S = 2  # secondes en plus du délai demandé par le fournisseur
REPORTS_ALERTE = 6  # à partir du 6e report (environ 4 heures d'attente), le journal le note en erreur


def _quitter_la_file(session: Session, tache: Tache) -> None:
    if tache.commande_id is not None:
        commande = session.get(Commande, tache.commande_id)
        if commande is not None and commande.en_file_depuis is not None:  # n'écrit que si besoin :
            commande.en_file_depuis = None  # la ligne peut être tenue par une analyse en cours


def _mettre_en_file(session: Session, tache: Tache) -> None:
    if tache.commande_id is not None:
        commande = session.get(Commande, tache.commande_id)
        if commande is not None and commande.en_file_depuis is None:
            commande.en_file_depuis = datetime.now(UTC)


def reporter_pour_quota(session: Session, tache: Tache, attente_s: float | None = None) -> None:
    """Le quota de l'IA est atteint : la tâche attendra, sans compter d'essai ni échouer.
    Limite par minute (attente_s donnée) : on attend ce délai. Sinon 15, 30, puis 60 minutes."""
    tache.etat = EtatTache.attente
    tache.essais = max(tache.essais - 1, 0)
    if attente_s is not None:
        tache.executer_apres = datetime.now(UTC) + timedelta(seconds=max(attente_s, 1) + MARGE_QUOTA_S)
        _mettre_en_file(session, tache)
        session.add(Journal(niveau='info', action='ia_quota', detail={'tache': tache.id, 'attente_s': attente_s}))
        session.flush()
        return
    reports = int(tache.donnees.get('reports', 0)) + 1
    tache.donnees = {**tache.donnees, 'reports': reports}  # nouvel objet : SQLAlchemy voit le changement
    minutes = REPORTS_QUOTA[min(reports, len(REPORTS_QUOTA)) - 1]
    tache.executer_apres = datetime.now(UTC) + timedelta(minutes=minutes)
    _mettre_en_file(session, tache)
    long = reports >= REPORTS_ALERTE
    session.add(Journal(niveau='erreur' if long else 'info', action='ia_quota_long' if long else 'ia_quota',
                        detail={'tache': tache.id, 'report': reports}))
    session.flush()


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
        _quitter_la_file(session, tache)
        session.commit()
    except QuotaAtteint as e:
        session.rollback()
        tache = session.get(Tache, tache_id)
        if tache is None:
            return True
        reporter_pour_quota(session, tache, e.attente_s)
        session.commit()
    except Exception as e:
        session.rollback()
        tache = session.get(Tache, tache_id)
        if tache is None:  # supprimée entre-temps (commande effacée)
            return True
        message = str(e) if isinstance(e, TypeTacheInconnu) else f'{type(e).__name__}: {e}'
        if isinstance(e, ReponseInvalide):  # l'IA a déjà eu ses 3 essais : la refaire ne servirait à rien
            tache.essais = max(tache.essais, ESSAIS_MAX)
        echouer_tache(session, tache, message)
        _quitter_la_file(session, tache)
        _analyse_ratee(session, tache)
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


def verifier_ia(reglages):
    """Au démarrage : une clé manquante arrête tout de suite, avec un message clair."""
    from moteur.ia import creer_fournisseur
    try:
        return creer_fournisseur(reglages)
    except ValueError as e:
        raise SystemExit(f'Travailleur non démarré : {e}') from None


def boucle(intervalle_vide: float = 2.0) -> None:
    from serveur.base import creer_moteur, fabrique_sessions
    from serveur.reglages import charger_reglages

    reglages = charger_reglages()
    verifier_ia(reglages)
    fabrique = fabrique_sessions(creer_moteur(reglages.database_url))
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
