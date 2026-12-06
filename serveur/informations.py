"""Écran 2 « Toi et ta soutenance » : vérification des champs, puis enregistrement (avec le logo)."""
import re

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
