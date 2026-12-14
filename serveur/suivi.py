"""Écran Suivi : l'étudiant retrouve sa commande avec son code de suivi et son numéro WhatsApp.

Il faut les deux : voir un code par-dessus l'épaule ne suffit pas. Quel que soit le refus (mauvais
code, mauvais numéro, commande expirée), le message est le même, pour ne rien laisser deviner.
"""
import hmac
import json
import re
from pathlib import Path

from sqlalchemy.orm import Session

from serveur.informations import _numero
from serveur.modeles import StatutCommande
from serveur.suivi_analyse import commande_active

MESSAGE_INTROUVABLE = 'Code ou numéro incorrect, ou commande de plus de 7 jours.'
ECRANS = {
    StatutCommande.creee: 'style',  # le numéro existe, donc l'écran 2 est fait
    StatutCommande.en_analyse: 'analyse',
    StatutCommande.echec: 'analyse',
    StatutCommande.plan_pret: 'plan',
}


def code_propre(valeur: object) -> str | None:
    """« axi 2345 6789 abcd » ou « AXI-2345-6789-ABCD » donnent AXI-2345-6789-ABCD."""
    lettres = re.sub(r'[^0-9A-Za-z]', '', valeur if isinstance(valeur, str) else '').upper()
    if not re.fullmatch(r'AXI[0-9A-Z]{12}', lettres):
        return None
    return '-'.join(('AXI', lettres[3:7], lettres[7:11], lettres[11:15]))


def retrouver(session: Session, corps: object) -> dict | None:
    """{'code', 'ecran'} où reprendre, ou None (même réponse pour tous les refus)."""
    if not isinstance(corps, dict):
        return None
    code = code_propre(corps.get('code'))
    numero = _numero(corps.get('whatsapp')) if isinstance(corps.get('whatsapp'), str) else None
    if code is None or numero is None:
        return None
    c = commande_active(session, code)
    if c is None or c.whatsapp is None or not hmac.compare_digest(c.whatsapp, numero):
        return None
    ecran = ECRANS.get(c.statut, 'apercu')
    if c.statut == StatutCommande.plan_pret and _plan_valide(session, c):
        ecran = 'apercu'  # plan validé : l'aperçu est en fabrication (ou à réessayer)
    return {'code': c.code, 'ecran': ecran}


def _plan_valide(session: Session, commande) -> bool:
    from moteur.analyse import _fichier
    f = _fichier(session, commande, 'plan')
    try:
        return bool(f and json.loads(Path(f.chemin).read_text(encoding='utf-8')).get('valide'))
    except (OSError, ValueError):
        return False
