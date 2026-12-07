"""Écran 3 « Choisis ton style » : template, palette, nombre de diapos et accord pour l'IA."""
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from serveur.file_taches import ajouter_tache
from serveur.informations import CommandeFermee, verifier_ouverte
from serveur.modeles import Commande, EtatTache, StatutCommande, Tache

# Couleurs de la maquette (parcours, écran style). Le navigateur n'envoie que le nom ;
# le générateur lira ces couleurs (fond, principal, fonce) dans la base.
PALETTES = {
    'rouge': {'fond': '#FFFFFF', 'principal': '#C8121F', 'fonce': '#141010'},
    'vert': {'fond': '#FFFFFF', 'principal': '#0A9D52', 'fonce': '#06331D'},
    'bleu': {'fond': '#FFFFFF', 'principal': '#2F4BD8', 'fonce': '#0E1630'},
}
TEMPLATES = ('seve', 'monolithe', 'orbite')
TEMPLATES_PRETS = ('seve',)  # Monolithe et Orbite ne sont pas encore construits
DIAPOS_MIN, DIAPOS_MAX = 8, 30
MESSAGES_STYLE = {
    'template': 'Choisis un template.',
    'template_bientot': 'Ce template arrive bientôt.',
    'palette': 'Choisis une palette.',
    'nb_diapos': f'Choisis entre {DIAPOS_MIN} et {DIAPOS_MAX} diapos.',
    'corps': 'Choisis ton template, ta palette et ton nombre de diapos.',
    'consentement_ia': "Coche la case pour lancer l'analyse.",
}
MESSAGE_SANS_INFOS = "Remplis d'abord tes informations. Reviens à l'étape 2."


class InfosManquantes(Exception):
    message = MESSAGE_SANS_INFOS


def _entier(valeur) -> int | None:
    """Un entier, ou un texte qui n'est fait que de chiffres. Jamais un booléen ni un décimal."""
    if isinstance(valeur, bool):
        return None
    if isinstance(valeur, int):
        return valeur
    texte = valeur.strip() if isinstance(valeur, str) else ''
    if 0 < len(texte) <= 3 and texte.isascii() and texte.isdigit():  # court : int() ne peine jamais
        return int(texte)
    return None


def verifier_style(corps: object) -> tuple[dict, dict[str, str]]:
    """Renvoie (valeurs propres, erreurs par champ). Rien n'est enregistré ici."""
    if not isinstance(corps, dict):
        return {}, {'corps': MESSAGES_STYLE['corps']}
    erreurs = {}
    template = corps.get('template')
    if not isinstance(template, str) or template not in TEMPLATES:  # une liste ou un objet : refusé, pas 500
        erreurs['template'] = MESSAGES_STYLE['template']
    elif template not in TEMPLATES_PRETS:
        erreurs['template'] = MESSAGES_STYLE['template_bientot']
    palette = corps.get('palette')
    if not isinstance(palette, str) or palette not in PALETTES:
        erreurs['palette'] = MESSAGES_STYLE['palette']
    nb = _entier(corps.get('nb_diapos'))
    if nb is None or not DIAPOS_MIN <= nb <= DIAPOS_MAX:
        erreurs['nb_diapos'] = MESSAGES_STYLE['nb_diapos']
    if corps.get('consentement_ia') is not True:  # la case cochée, et rien d'autre (ni « true » ni 1)
        erreurs['consentement_ia'] = MESSAGES_STYLE['consentement_ia']
    return {'template': template, 'palette': palette, 'nb_diapos': nb}, erreurs


def verifier_prete_pour_style(commande: Commande) -> None:
    """Commande ouverte (mêmes règles que l'écran 2), et informations déjà enregistrées."""
    verifier_ouverte(commande)
    if commande.whatsapp is None:
        raise InfosManquantes()


ANALYSES_NON_PAYEES_MAX = 2  # anti-abus : par numéro WhatsApp (la limite par adresse IP viendra en ligne)
NON_PAYEES = (StatutCommande.en_analyse, StatutCommande.plan_pret, StatutCommande.apercu_pret,
              StatutCommande.paiement_attente)


def enregistrer_style(session: Session, commande: Commande, propres: dict) -> None:
    verifier_prete_pour_style(commande)
    autres = session.scalar(select(func.count(Commande.id)).where(
        Commande.whatsapp == commande.whatsapp, Commande.id != commande.id, Commande.statut.in_(NON_PAYEES),
        Commande.expiration > datetime.now(UTC)))
    if autres >= ANALYSES_NON_PAYEES_MAX:
        raise CommandeFermee('limite')
    for nom, valeur in propres.items():
        setattr(commande, nom, valeur)
    commande.consentement_ia_le = datetime.now(UTC)  # l'étudiant a accepté l'envoi à l'IA
    commande.statut = StatutCommande.en_analyse  # écrans 2 et 3 fermés : l'analyse démarre
    deja = session.scalar(select(Tache.id).where(
        Tache.commande_id == commande.id, Tache.type == 'analyser',
        Tache.etat.in_((EtatTache.attente, EtatTache.en_cours))).limit(1))
    if deja is None:
        ajouter_tache(session, 'analyser', commande_id=commande.id)
