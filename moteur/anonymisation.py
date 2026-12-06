"""Retrait des données personnelles avant l'envoi à l'IA, puis remise des vraies valeurs au retour.

On connaît, grâce à l'écran 2, le nom de l'étudiant, son école, son encadreur et son numéro : ils sont
remplacés par des repères. Tous les e-mails et numéros de téléphone du texte sont retirés aussi, et ne
reviennent jamais (ils n'ont rien à faire sur une diapo). Les autres noms (personnes interrogées,
entreprise) ne sont pas repérés : limite assumée et annoncée à l'étudiant.
"""
import re
import unicodedata

REPERES = {'etudiant': '[ÉTUDIANT]', 'ecole': '[ÉCOLE]', 'encadreur': '[ENCADREUR]'}
EMAIL, TELEPHONE = '[E-MAIL]', '[TÉLÉPHONE]'
MOT_MIN = 3  # un prénom ou un nom seul n'est cherché qu'à partir de 3 lettres

_EMAIL = re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+')
_TELEPHONES = (
    # Côte d'Ivoire : 10 chiffres commençant par 0, indicatif +225 / 00225 facultatif, séparés ou non
    re.compile(r'(?<![\w+])(?:(?:\+|00)\s?225[\s.-]?)?0\d(?:[\s.-]?\d{2}){4}(?!\d)'),
    # autre numéro international : + suivi de 8 à 15 chiffres, séparés ou non
    re.compile(r'(?<![\w+])\+\d(?:[\s.-]?\d){7,14}(?!\d)'),
)


def _plier(caractere: str) -> str:
    """Un caractère sans accent et en minuscule (garde la longueur : un caractère pour un)."""
    sans = ''.join(c for c in unicodedata.normalize('NFD', caractere) if not unicodedata.combining(c))
    sans = sans.lower()
    return sans if len(sans) == 1 else caractere.lower()[:1] or caractere


def _plie(texte: str) -> str:
    return ''.join(_plier(c) for c in texte)


def _motif(valeur: str) -> re.Pattern:
    """La valeur pliée, espaces souples, en mot entier (ni lettre ni chiffre collés de part et d'autre)."""
    morceaux = [re.escape(m) for m in _plie(valeur).split()]
    return re.compile(r'(?<!\w)' + r'\s+'.join(morceaux) + r'(?!\w)')


def _cherches(connus: dict) -> list[tuple[re.Pattern, str]]:
    """Les motifs à remplacer, les plus longs d'abord (le nom complet avant le prénom seul)."""
    motifs = []
    for cle, repere in REPERES.items():
        valeur = (connus.get(cle) or '').strip()
        if not valeur:
            continue
        motifs.append((len(valeur), valeur, repere))
        if cle in ('etudiant', 'encadreur'):
            for mot in valeur.split():
                if len(mot) >= MOT_MIN and mot != valeur:
                    motifs.append((len(mot), mot, repere))
    motifs.sort(key=lambda m: -m[0])
    return [(_motif(valeur), repere) for _, valeur, repere in motifs]


def anonymiser(texte: str, connus: dict[str, str | None]) -> str:
    texte = _EMAIL.sub(EMAIL, texte)
    for motif in _TELEPHONES:
        texte = motif.sub(TELEPHONE, texte)
    for motif, repere in _cherches(connus):
        plie = _plie(texte)  # même longueur que texte : les positions se correspondent
        morceaux, debut = [], 0
        for m in motif.finditer(plie):
            morceaux.append(texte[debut:m.start()])
            morceaux.append(repere)
            debut = m.end()
        morceaux.append(texte[debut:])
        texte = ''.join(morceaux)
    return texte


def reinjecter(valeur: object, connus: dict[str, str | None]) -> object:
    """Remet les vraies valeurs à la place des repères, dans du texte, des listes et des objets."""
    if isinstance(valeur, str):
        for cle, repere in REPERES.items():
            vraie = (connus.get(cle) or '').strip()
            if vraie:
                valeur = valeur.replace(repere, vraie)
        return valeur
    if isinstance(valeur, list):
        return [reinjecter(v, connus) for v in valeur]
    if isinstance(valeur, dict):
        return {k: reinjecter(v, connus) for k, v in valeur.items()}
    return valeur
