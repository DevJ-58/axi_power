"""Où en est l'analyse d'une commande, pour l'écran d'analyse (interrogé toutes les 3 secondes).

Lit seulement la commande, sa tâche et l'avancement écrit par le moteur : jamais le document, jamais
un chemin de fichier dans la réponse.
"""
import json
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from serveur.modeles import Commande, EtatTache, Fichier, StatutCommande, Tache

APRES_ANALYSE = (StatutCommande.plan_pret, StatutCommande.apercu_pret, StatutCommande.paiement_attente,
                 StatutCommande.payee, StatutCommande.livree)
NOMS = ('Lecture du document', 'Repérage des parties', 'Résumé partie par partie', 'Construction du plan des diapos',
        'Rédaction des diapos : chaque chiffre doit venir de ton document')


def commande_active(session: Session, code: str) -> Commande | None:
    c = session.scalar(select(Commande).where(Commande.code == code))
    if c is None or c.statut == StatutCommande.expiree or c.expiration <= datetime.now(UTC):
        return None
    return c


def _lire(session: Session, commande: Commande, role: str) -> dict | None:
    f = session.scalar(select(Fichier).where(Fichier.commande_id == commande.id, Fichier.role == role,
                                             Fichier.supprime_le.is_(None)))
    if f is None:
        return None
    try:
        valeur = json.loads(Path(f.chemin).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None  # en cours d'écriture ou abîmé : on montrera l'étape d'avant
    return valeur if isinstance(valeur, dict) else None


def _ligne(k: int, statut: str, detail: str = '', fait: int | None = None, total: int | None = None) -> dict:
    ligne = {'nom': NOMS[k], 'statut': statut, 'detail': detail}
    if fait is not None:
        ligne.update(fait=fait, total=total)
    return ligne


def etapes(pages: int | None, avancement: dict | None) -> list[dict]:
    a = avancement if isinstance(avancement, dict) else None
    lignes = [_ligne(0, 'fait', f'{pages} pages' if pages else '')]
    if a is None:
        return lignes + [_ligne(1, 'cours'), _ligne(2, 'attente'), _ligne(3, 'attente'), _ligne(4, 'attente')]
    n = a.get('parties') or 0
    lignes.append(_ligne(1, 'fait', f"{n} partie{'s' if n > 1 else ''} trouvée{'s' if n > 1 else ''}"))
    etape, fait, total = a.get('etape'), a.get('fait') or 0, a.get('total') or 0
    if etape == 'resume':
        fini = fait >= total
        lignes.append(_ligne(2, 'fait' if fini else 'cours', f'{fait} sur {total}', fait, total))
        lignes += [_ligne(3, 'cours' if fini else 'attente'), _ligne(4, 'attente')]
    else:
        lignes += [_ligne(2, 'fait'), _ligne(3, 'fait'), _ligne(4, 'cours', f'{fait} sur {total}', fait, total)]
    return lignes


def etat_analyse(session: Session, code: str) -> dict | None:
    c = commande_active(session, code)
    if c is None:
        return None
    base = {'code': c.code, 'pages': c.pages, 'nb_diapos': c.nb_diapos}
    if c.statut in APRES_ANALYSE:
        return {'etat': 'pret', **base}
    if c.refus in ('trop_pauvre', 'sans_titres'):
        return {'etat': c.refus, **base}
    if c.refus == 'analyse' or c.statut == StatutCommande.echec:
        return {'etat': 'echec', **base}
    if c.statut != StatutCommande.en_analyse:
        return {'etat': 'non_lancee', **base}
    analyse = _lire(session, c, 'analyse') or {}
    if analyse.get('trop_pauvre'):
        return {'etat': 'trop_pauvre', **base}
    if analyse.get('sans_titres'):
        return {'etat': 'sans_titres', **base}
    if analyse.get('en_attente') == 'ecart' and isinstance(analyse.get('ecart'), dict):
        return {'etat': 'ecart', **base, 'ecart': {'demande': analyse['ecart'].get('demande'),
                                                   'possible': analyse['ecart'].get('possible')}}
    if c.en_file_depuis is not None:
        position = session.scalar(select(func.count(Commande.id)).where(
            Commande.en_file_depuis.is_not(None), Commande.en_file_depuis <= c.en_file_depuis))
        tache = session.scalar(select(Tache).where(
            Tache.commande_id == c.id, Tache.type == 'analyser', Tache.etat == EtatTache.attente)
            .order_by(Tache.executer_apres).limit(1))
        prochain = tache.executer_apres.isoformat() if tache is not None else None
        return {'etat': 'file', **base, 'position': position, 'prochain_essai': prochain}
    partiel = _lire(session, c, 'analyse_partiel') or {}
    return {'etat': 'en_cours', **base, 'etapes': etapes(c.pages, partiel.get('avancement'))}
