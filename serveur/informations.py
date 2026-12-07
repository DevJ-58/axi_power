"""Écran 2 « Toi et ta soutenance » : vérification des champs, puis enregistrement (avec le logo)."""
import io
import re
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from serveur.modeles import Commande, Fichier, StatutCommande

MESSAGES_CHAMPS = {
    'whatsapp': 'Ton numéro doit avoir 10 chiffres et commencer par 01, 05 ou 07.',
    'type_document': 'Choisis le type de ton document.',
    'theme': 'Écris le thème de ta soutenance (3 à 90 caractères).',
    'duree': 'Choisis la durée de ta présentation.',
    'langue': 'Choisis la langue des diapos.',
    'nom_etudiant': 'Écris ton prénom et ton nom.',
    'ecole': "Écris le nom de ton école.",
    'encadreur': '80 caractères au maximum.',
    'logo': 'Envoie le logo en PNG ou JPEG, de 2 Mo au maximum.',
}
TYPES = ('memoire', 'rapport_stage', 'expose', 'projet')
DUREES = (10, 15, 20, 30)
LANGUES = ('fr', 'en')
# (minimum, maximum) de caractères ; minimum 0 = facultatif
TEXTES = {'theme': (3, 90), 'nom_etudiant': (2, 80), 'ecole': (2, 120), 'encadreur': (0, 80)}


def _texte(valeur: str | None) -> str:
    """Retire les caractères de contrôle, réduit les espaces, enlève ceux des bords."""
    return re.sub(r'\s+', ' ', re.sub(r'[\x00-\x1f\x7f]', ' ', valeur or '')).strip()


def _numero(valeur: str | None) -> str | None:
    """Numéro mobile ivoirien : 10 chiffres commençant par 01, 05 ou 07, indicatif 225 facultatif."""
    chiffres = re.sub(r'[\s.\-()]', '', valeur or '')
    chiffres = chiffres.removeprefix('+')
    if len(chiffres) == 13 and chiffres.startswith('225'):
        chiffres = chiffres[3:]
    if re.fullmatch(r'0[157]\d{8}', chiffres):
        return '+225' + chiffres
    return None


def verifier_informations(champs: dict[str, str | None]) -> tuple[dict, dict[str, str]]:
    """Renvoie (valeurs propres, erreurs par champ). Rien n'est enregistré ici."""
    propres, erreurs = {}, {}

    numero = _numero(champs.get('whatsapp'))
    if numero is None:
        erreurs['whatsapp'] = MESSAGES_CHAMPS['whatsapp']
    propres['whatsapp'] = numero

    type_doc = champs.get('type_document')
    if type_doc not in TYPES:
        erreurs['type_document'] = MESSAGES_CHAMPS['type_document']
    propres['type_document'] = type_doc

    for nom, (mini, maxi) in TEXTES.items():
        texte = _texte(champs.get(nom))
        if not (mini <= len(texte) <= maxi):
            erreurs[nom] = MESSAGES_CHAMPS[nom]
        propres[nom] = texte or None

    try:
        duree = int(champs.get('duree') or '')
    except ValueError:
        duree = None
    if duree not in DUREES:
        erreurs['duree'] = MESSAGES_CHAMPS['duree']
    propres['duree'] = duree

    langue = champs.get('langue')
    if langue not in LANGUES:
        erreurs['langue'] = MESSAGES_CHAMPS['langue']
    propres['langue'] = langue

    ordre = ('whatsapp', 'type_document', 'theme', 'duree', 'langue', 'nom_etudiant', 'ecole', 'encadreur')
    return {k: propres[k] for k in ordre}, erreurs


# ── enregistrement et logo ──
LOGO_MAX = 2 * 1024 * 1024
PIXELS_LOGO_MAX = 16_000_000
COTE_LOGO_MAX = 1200  # en pixels : assez pour une couverture, et le PNG reste léger
MESSAGES_FERMEE = {
    'pas_prete': "Ton document n'est pas encore prêt. Reviens à l'étape 1.",
    'analyse': 'Ton analyse a commencé : tes informations ne peuvent plus changer.',
    'expiree': 'Cette commande a expiré. Recommence en envoyant ton document.',
    'limite': "Tu as déjà 2 analyses non payées avec ce numéro. Termine l'une d'elles ou attends "
              "qu'elle expire (7 jours).",
}


class LogoRefuse(ValueError):
    def __init__(self):
        super().__init__(MESSAGES_CHAMPS['logo'])


class CommandeFermee(Exception):
    def __init__(self, raison: str):
        self.message = MESSAGES_FERMEE[raison]
        super().__init__(self.message)


def preparer_logo(octets: bytes) -> bytes:
    """Un PNG ou un JPEG, réenregistré en PNG (sans ses métadonnées). Sinon LogoRefuse."""
    from PIL import Image

    if len(octets) > LOGO_MAX:
        raise LogoRefuse()
    try:
        with Image.open(io.BytesIO(octets), formats=('PNG', 'JPEG')) as image:  # lit l'en-tête seulement : pas encore de pixels
            if image.format not in ('PNG', 'JPEG') or image.width * image.height > PIXELS_LOGO_MAX:
                raise LogoRefuse()
            image.load()
            propre = image if image.mode in ('RGB', 'RGBA', 'L', 'LA') else image.convert('RGBA')
            propre.thumbnail((COTE_LOGO_MAX, COTE_LOGO_MAX))  # réduit sans déformer, n'agrandit jamais
            sortie = io.BytesIO()
            propre.save(sortie, 'PNG')
            return sortie.getvalue()
    except LogoRefuse:
        raise
    except Exception:  # fichier abîmé ou déguisé : Pillow ne sait pas le lire
        raise LogoRefuse() from None


def verifier_ouverte(commande: Commande) -> None:
    """Les informations ne changent que tant que l'analyse n'a pas commencé."""
    if commande.expiration <= datetime.now(UTC):
        raise CommandeFermee('expiree')
    if commande.refus or commande.pages is None or commande.prix is None:
        raise CommandeFermee('pas_prete')
    if commande.statut != StatutCommande.creee:
        raise CommandeFermee('analyse')


@dataclass
class Finition:
    """Ce qu'il reste à faire sur le disque : après le commit (valider) ou s'il échoue (annuler).
    Ainsi, une panne de la base ne laisse ni logo sans ligne, ni ligne sans logo."""
    nouveau: Path | None = None    # logo écrit à côté sous un nom unique, en attente
    final: Path | None = None      # logo.png
    effacer: bool = False          # retrait du logo

    def valider(self) -> None:
        if self.nouveau is not None:
            self.nouveau.replace(self.final)
        elif self.effacer:
            self.final.unlink(missing_ok=True)

    def annuler(self) -> None:
        if self.nouveau is not None:
            self.nouveau.unlink(missing_ok=True)


def enregistrer_informations(session: Session, dossier: Path, commande: Commande, propres: dict,
                             logo: bytes | None, retirer_logo: bool) -> Finition:
    """Pose les informations (et prépare le logo) ; le commit et la Finition restent à l'appelant."""
    verifier_ouverte(commande)
    for nom, valeur in propres.items():
        setattr(commande, nom, valeur)
    repertoire = Path(dossier).resolve() / 'commandes' / commande.code
    final = repertoire / 'logo.png'
    ligne = session.scalar(select(Fichier).where(
        Fichier.commande_id == commande.id, Fichier.role == 'logo', Fichier.supprime_le.is_(None)))
    if logo is not None:
        repertoire.mkdir(parents=True, exist_ok=True)
        nouveau = repertoire / f'logo.{secrets.token_hex(6)}.nouveau'  # deux envois ne se mélangent pas
        nouveau.write_bytes(logo)
        if ligne is None:
            session.add(Fichier(commande_id=commande.id, role='logo', chemin=str(final),
                                supprimer_le=commande.expiration))
        else:
            ligne.supprimer_le = commande.expiration
        return Finition(nouveau=nouveau, final=final)
    if retirer_logo and ligne is not None:
        ligne.supprimer_le = datetime.now(UTC)  # ligne échue : si l'effacement rate, le nettoyage le refera
        return Finition(final=final, effacer=True)
    return Finition()


def a_un_logo(session: Session, commande: Commande) -> bool:
    return session.scalar(select(Fichier.id).where(
        Fichier.commande_id == commande.id, Fichier.role == 'logo', Fichier.supprime_le.is_(None),
        Fichier.supprimer_le > datetime.now(UTC))) is not None
