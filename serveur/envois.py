"""Envoi du document : réception du fichier (rapide, dans l'API) et état de sa lecture."""
import math
import re
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from extraction.refus import FichierRefuse
from extraction.verifier import TAILLE_MAX, verifier_fichier
from serveur.codes import nouveau_code
from serveur.file_taches import ajouter_tache
from serveur.modeles import Commande, EtatTache, Fichier, StatutCommande, Tache, Tarif

CONSERVATION = timedelta(days=7)
MORCEAU = 1 << 20  # 1 Mio
MIO = 1024 * 1024
MESSAGE_ECHEC = ("On n'a pas réussi à lire ton fichier. Réessaie dans quelques minutes, "
                 "ou écris-nous sur WhatsApp.")


def nom_propre(nom: str | None) -> str:
    """Nom affichable du fichier : sans dossier, sans caractères de contrôle, 255 caractères au plus."""
    base = re.split(r'[\\/]', nom or '')[-1]
    base = ''.join(c for c in base if c.isprintable()).strip()
    return base[:255] or 'document'


def enregistrer_envoi(session: Session, dossier: Path, nom: str | None, flux,
                      taille_annoncee: int | None = None) -> Commande:
    """Copie le fichier par morceaux (25 Mo au plus), vérifie son vrai type, crée commande, fichier et tâche.
    En cas de refus (FichierRefuse), rien ne reste : ni fichier, ni ligne en base."""
    code = nouveau_code()
    repertoire = Path(dossier).resolve() / 'commandes' / code
    repertoire.mkdir(parents=True)
    reception = repertoire / 'reception.tmp'
    try:
        taille = 0
        with open(reception, 'wb') as sortie:
            while bloc := flux.read(MORCEAU):
                taille += len(bloc)
                if taille > TAILLE_MAX:
                    raise FichierRefuse('taille', mo=math.ceil(max(taille, taille_annoncee or 0) / MIO))
                sortie.write(bloc)
        type_fichier = verifier_fichier(reception)
        source = repertoire / f'source.{type_fichier}'
        reception.rename(source)
    except BaseException:
        effacer_envoi(dossier, code)
        raise

    try:  # sans ligne en base, le fichier ne serait jamais effacé par le nettoyage : on l'efface tout de suite
        maintenant = datetime.now(UTC)
        commande = Commande(code=code, statut=StatutCommande.creee, nom_fichier=nom_propre(nom), taille=taille,
                            expiration=maintenant + CONSERVATION)
        session.add(commande)
        session.flush()
        session.add(Fichier(commande_id=commande.id, role='source', chemin=str(source),
                            supprimer_le=maintenant + CONSERVATION))
        ajouter_tache(session, 'lire_document', commande.id, {'source': str(source)})
    except BaseException:
        effacer_envoi(dossier, code)
        raise
    return commande


def effacer_envoi(dossier: Path, code: str) -> None:
    """Efface le dossier d'un envoi qui n'a pas pu être enregistré en base."""
    shutil.rmtree(Path(dossier).resolve() / 'commandes' / code, ignore_errors=True)


def etat_envoi(session: Session, code: str) -> dict | None:
    """Ce que l'écran d'envoi a besoin de savoir. Jamais le contenu ni le chemin du fichier."""
    commande = session.scalar(select(Commande).where(Commande.code == code))
    if commande is None:
        return None
    base = {'nom_fichier': commande.nom_fichier, 'taille': commande.taille}
    if commande.refus:
        message = FichierRefuse(commande.refus, n=commande.pages,
                                mo=math.ceil((commande.taille or 0) / MIO)).message
        return {'etat': 'refuse', **base, 'raison': commande.refus, 'message': message}
    if commande.pages is not None and commande.prix is not None:
        tarifs = [{'pages_min': t.pages_min, 'pages_max': t.pages_max, 'prix': t.prix}
                  for t in session.scalars(select(Tarif).order_by(Tarif.pages_min))]
        return {'etat': 'pret', **base, 'pages': commande.pages, 'prix': commande.prix, 'tarifs': tarifs}
    tache = session.scalar(select(Tache).where(Tache.commande_id == commande.id, Tache.type == 'lire_document')
                           .order_by(Tache.id.desc()).limit(1))
    if tache is not None and tache.etat == EtatTache.echec:
        return {'etat': 'echec', **base, 'message': MESSAGE_ECHEC}
    return {'etat': 'lecture', **base}
