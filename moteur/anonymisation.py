"""Retrait des données personnelles avant l'envoi à l'IA, puis remise des vraies valeurs au retour.

On connaît, grâce à l'écran 2, le nom de l'étudiant, son école, son encadreur et son numéro : chaque
forme trouvée est remplacée par un repère numéroté ([ÉTUDIANT-1], [ÉTUDIANT-2]…) et la table garde le
texte exact, pour le remettre tel quel au retour (« Koné (2018) » reste « Koné (2018) »).
Tous les e-mails et numéros de téléphone du texte sont retirés aussi, et ne reviennent jamais (ils
n'ont rien à faire sur une diapo). Les autres noms (personnes interrogées, entreprise) ne sont pas
repérés : limite assumée et annoncée à l'étudiant.
"""
import copy
import re
import unicodedata

REPERES = {'etudiant': 'ÉTUDIANT', 'ecole': 'ÉCOLE', 'encadreur': 'ENCADREUR'}
EMAIL, TELEPHONE = '[E-MAIL]', '[TÉLÉPHONE]'
LETTRES_MIN = 3  # un prénom ou un nom seul n'est cherché qu'à partir de 3 lettres
# jamais cherchés seuls : titres et particules (« Pr. », « de », « la »…), comparés sans accent ni point
TITRES = frozenset(
    'pr dr prof professeur docteur monsieur madame mademoiselle mme mlle m mr ms mrs me maitre '
    'ingenieur ing des les de du la le del della van von der den dos da di ben ibn bin'.split())

_SEPARE = re.compile(r"[\s'\-]+")  # entre les parties d'un nom : espace, apostrophe, tiret
_EMAIL = re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+')
_INDICATIF = r'(?:(?:\+|00)\s?225[\s.-]?)?'
_TELEPHONES = (
    # Côte d'Ivoire, 10 chiffres commençant par 0 (mobiles), séparés ou non
    re.compile(r'(?<![\w+])' + _INDICATIF + r'0\d(?:[\s.-]?\d{2}){4}(?!\d)'),
    # fixes 21, 25, 27 : même séparateur partout, pour ne pas prendre une suite de mesures
    re.compile(r'(?<![\w+])' + _INDICATIF + r'2[157]([\s.-]?)\d{2}(?:\1\d{2}){3}(?!\d)'),
    # autre numéro international : + suivi de 8 à 15 chiffres, séparés ou non
    re.compile(r'(?<![\w+])\+\d(?:[\s.-]?\d){7,14}(?!\d)'),
)
_APOSTROPHES = dict.fromkeys('’‘ʼ`´', "'")
_TIRETS = dict.fromkeys('‐‑‒–—', '-')


def _plier(caractere: str) -> str:
    """Un caractère sans accent, en minuscule, apostrophes et tirets ramenés à ' et - (un pour un)."""
    caractere = _APOSTROPHES.get(caractere) or _TIRETS.get(caractere) or caractere
    sans = ''.join(c for c in unicodedata.normalize('NFD', caractere) if not unicodedata.combining(c))
    sans = sans.lower()
    return sans if len(sans) == 1 else caractere.lower()[:1] or caractere


def _plie(texte: str) -> str:
    return ''.join(_plier(c) for c in texte)


def _parties(valeur: str) -> list[str]:
    return [p for p in _SEPARE.split(_plie(valeur)) if p]


def _titre(partie: str) -> bool:
    return partie.strip('.') in TITRES


def _motif(parties: list[str]) -> re.Pattern:
    """Les parties pliées, séparées ou non par espace, apostrophe ou tiret, en mot entier."""
    corps = r"[\s'\-]*".join(re.escape(p) for p in parties)
    return re.compile(r'(?<!\w)' + corps + r'(?!\w)')


def _cherches(connus: dict) -> list[tuple[re.Pattern, str]]:
    """Les motifs à remplacer, les plus longs d'abord (le nom complet avant le prénom seul)."""
    vus, motifs = set(), []

    def ajouter(parties, cle):
        if parties and tuple(parties) not in vus:
            vus.add(tuple(parties))
            motifs.append((sum(len(p) for p in parties) + len(parties), parties, cle))

    for cle in REPERES:
        valeur = (connus.get(cle) or '').strip()
        if not valeur:
            continue
        parties = _parties(valeur)
        ajouter(parties, cle)
        if cle in ('etudiant', 'encadreur'):
            utiles = [p for p in parties if not _titre(p)]
            if sum(c.isalpha() for p in utiles for c in p) >= LETTRES_MIN:
                ajouter(utiles, cle)  # « Pr. Kouamé » se cherche aussi sans « Pr. »
            for mot in unicodedata.normalize('NFC', valeur).split():  # « N'Guessan », « Kouassi-Yao »
                composes = [p for p in _parties(mot) if not _titre(p)]
                if len(composes) > 1:
                    ajouter(composes, cle)
            for partie in utiles:
                if sum(c.isalpha() for c in partie) >= LETTRES_MIN:
                    ajouter([partie], cle)
    motifs.sort(key=lambda m: -m[0])
    return [(_motif(parties), cle) for _, parties, cle in motifs]


def _numero_connu(numero: str | None) -> re.Pattern | None:
    """Le numéro WhatsApp donné à l'écran 2, quel que soit son découpage dans le texte."""
    chiffres = re.sub(r'\D', '', numero or '')
    if chiffres.startswith('00'):
        chiffres = chiffres[2:]
    if len(chiffres) == 13 and chiffres.startswith('225'):
        chiffres = chiffres[3:]
    if len(chiffres) < 8:
        return None
    corps = r'[\s.-]?'.join(chiffres)
    return re.compile(r'(?<![\w+])' + _INDICATIF + corps + r'(?!\d)')


def anonymiser(texte: str, connus: dict[str, str | None]) -> tuple[str, dict[str, str]]:
    """Renvoie (texte anonyme, table repère → texte exact) ; la table sert à reinjecter."""
    texte = unicodedata.normalize('NFC', texte)
    texte = _EMAIL.sub(EMAIL, texte)
    connu = _numero_connu(connus.get('telephone'))
    for motif in ((connu,) if connu else ()) + _TELEPHONES:
        texte = motif.sub(TELEPHONE, texte)
    table, numeros = {}, {}
    for cle in REPERES:
        valeur = (connus.get(cle) or '').strip()
        if valeur:
            table[f'[{REPERES[cle]}]'] = valeur  # repère sans numéro écrit par l'IA : valeur complète
    for motif, cle in _cherches(connus):
        plie = _plie(texte)  # même longueur que texte : les positions se correspondent
        morceaux, debut = [], 0
        for m in motif.finditer(plie):
            exact = texte[m.start():m.end()]
            if (cle, exact) not in numeros:
                numeros[(cle, exact)] = f'[{REPERES[cle]}-{sum(k == cle for k, _ in numeros) + 1}]'
                table[numeros[(cle, exact)]] = exact
            morceaux += [texte[debut:m.start()], numeros[(cle, exact)]]
            debut = m.end()
        morceaux.append(texte[debut:])
        texte = ''.join(morceaux)
    return _renumeroter(texte, table)


_REPERE = re.compile(r'\[(' + '|'.join(REPERES.values()) + r')-(\d+)\]')


def _renumeroter(texte: str, table: dict[str, str]) -> tuple[str, dict[str, str]]:
    """Numéros dans l'ordre d'apparition dans le texte : [ÉTUDIANT-1] est le premier rencontré."""
    nouveaux, compte = {}, {}
    for m in _REPERE.finditer(texte):
        if m.group(0) not in nouveaux:
            compte[m.group(1)] = compte.get(m.group(1), 0) + 1
            nouveaux[m.group(0)] = f'[{m.group(1)}-{compte[m.group(1)]}]'
    texte = _REPERE.sub(lambda m: nouveaux[m.group(0)], texte)
    return texte, {nouveaux.get(k, k): v for k, v in table.items()}


def reinjecter(valeur: object, table: dict[str, str]) -> object:
    """Remet le texte exact à la place des repères, dans du texte, des listes et des objets."""
    if isinstance(valeur, str):
        for repere, exact in table.items():
            valeur = valeur.replace(repere, exact)
        return valeur
    if isinstance(valeur, list):
        return [reinjecter(v, table) for v in valeur]
    if isinstance(valeur, dict):
        return {k: reinjecter(v, table) for k, v in valeur.items()}
    return valeur


_SEPARATEUR = '\n¤¤¤\n'  # ni espace, ni apostrophe, ni tiret, ni lettre, ni chiffre : aucun repère ne le traverse


def connus_de(commande) -> dict[str, str | None]:
    """Les valeurs données à l'écran 2."""
    return {'etudiant': commande.nom_etudiant, 'ecole': commande.ecole, 'encadreur': commande.encadreur,
            'telephone': commande.whatsapp}


def anonymiser_document(doc, connus: dict[str, str | None]):
    """Tout le document anonymisé en une fois : un même nom a le même repère partout (une seule table).
    Renvoie (copie anonymisée du document, table) ; l'original n'est pas modifié."""
    copie = copy.deepcopy(doc)
    places = []  # (objet, clé) où remettre chaque texte
    for b in copie.blocs:
        places.append((b, 'texte'))
        for ligne in b.lignes or []:
            places += [(ligne, i) for i in range(len(ligne))]
    places += [(copie.textes_pages, i) for i in range(len(copie.textes_pages))]

    def lire(objet, cle):
        return getattr(objet, cle) if isinstance(cle, str) else objet[cle]

    textes = [lire(o, c) or '' for o, c in places]
    if any(_SEPARATEUR.strip() in t for t in textes):
        raise ValueError('Séparateur présent dans le document.')
    anonyme, table = anonymiser(_SEPARATEUR.join(textes), connus)
    morceaux = anonyme.split(_SEPARATEUR)
    if len(morceaux) != len(places):
        raise ValueError('Découpage du document anonymisé impossible.')
    for (objet, cle), texte in zip(places, morceaux):
        if isinstance(cle, str):
            setattr(objet, cle, texte)
        else:
            objet[cle] = texte
    return copie, table
