"""Résumé d'une partie du document par l'IA : des idées avec leurs pages, des chiffres tels qu'écrits.

Le texte envoyé est déjà anonymisé ; chaque bloc y porte sa page (« [p. 12] »). Le code refuse une
réponse qui cite une page hors de la partie, ou un chiffre absent du texte de sa page.
"""
from collections.abc import Callable

from extraction.modele import Bloc, DocumentExtrait
from extraction.structure import Partie

MOTS_MAX = 6000  # par appel ; une partie plus longue est coupée à la limite d'un bloc

SCHEMA_RESUME = {
    'type': 'object',
    'properties': {
        'idees': {'type': 'array', 'items': {
            'type': 'object',
            'properties': {'texte': {'type': 'string'}, 'pages': {'type': 'array', 'items': {'type': 'integer'}}},
            'required': ['texte', 'pages']}},
        'chiffres': {'type': 'array', 'items': {
            'type': 'object',
            'properties': {'valeur': {'type': 'string'}, 'sens': {'type': 'string'}, 'page': {'type': 'integer'}},
            'required': ['valeur', 'sens', 'page']}},
    },
    'required': ['idees', 'chiffres'],
}

CONSIGNE_RESUME = (
    "Tu aides un étudiant à préparer la soutenance de son document. Voici une partie de ce document ; "
    "chaque passage commence par sa page, par exemple [p. 12]. "
    "Donne les idées principales de cette partie, dans la langue du document, chacune en une ou deux "
    "phrases, avec les pages d'où elle vient (champ pages). "
    "Recopie les chiffres importants exactement comme ils sont écrits (champ valeur), avec ce qu'ils "
    "mesurent (champ sens) et leur page. "
    "N'ajoute rien qui ne soit pas dans le texte : ni idée, ni chiffre, ni exemple. "
    "Les repères entre crochets comme [ÉTUDIANT-1] remplacent des noms : garde-les tels quels.")


def _texte_bloc(b: Bloc) -> str:
    if b.type == 'tableau':
        corps = '\n'.join(' | '.join(c or '' for c in ligne) for ligne in b.lignes or [])
    else:
        corps = b.texte or ''
    if not corps.strip():
        return ''
    return f'[p. {b.page}] {corps}' if b.page else corps


def morceaux(doc: DocumentExtrait, partie: Partie) -> list[str]:
    """Le texte de la partie, en morceaux de MOTS_MAX mots au plus (un bloc n'est jamais coupé)."""
    resultat, courant, mots = [], [], 0
    for b in doc.blocs:
        if not partie.premier_bloc <= b.id <= partie.dernier_bloc:
            continue
        texte = _texte_bloc(b)
        if not texte:
            continue
        n = len(texte.split()) - (2 if b.page else 0)  # « [p. 12] » ne compte pas
        if courant and mots + n > MOTS_MAX:
            resultat.append('\n\n'.join(courant))
            courant, mots = [], 0
        courant.append(texte)
        mots += n
    if courant:
        resultat.append('\n\n'.join(courant))
    return resultat


def _sans_espaces(texte: str) -> str:
    return ''.join((texte or '').split())


def _entier(valeur) -> bool:
    return isinstance(valeur, int) and not isinstance(valeur, bool)


def verifier_resume(doc: DocumentExtrait, partie: Partie) -> Callable[[dict], str | None]:
    premiere, derniere = partie.pages
    # le texte des blocs par page : une cellule de tableau y est entière, alors que le PDF la coupe
    # et la mêle à la colonne voisine
    blocs_par_page: dict[int, str] = {}
    for b in doc.blocs:
        cellules = ' '.join(c for ligne in (b.lignes or []) for c in ligne if c)
        blocs_par_page[b.page] = f"{blocs_par_page.get(b.page, '')} {b.texte or ''} {cellules}"

    def dans_la_partie(page) -> bool:
        return _entier(page) and premiere <= page <= derniere

    def verifier(reponse: dict) -> str | None:
        idees = reponse.get('idees')
        if not idees:
            return 'Donne au moins une idée.'
        for idee in idees:
            if not isinstance(idee, dict) or not str(idee.get('texte') or '').strip():
                return 'Chaque idée doit avoir un texte.'
            pages = idee.get('pages')
            if not isinstance(pages, list) or not pages:
                return 'Chaque idée doit citer au moins une page.'
            if not all(dans_la_partie(p) for p in pages):
                return f'Les pages citées doivent être entre {premiere} et {derniere}.'
        for chiffre in reponse.get('chiffres') or []:
            if not isinstance(chiffre, dict) or not dans_la_partie(chiffre.get('page')):
                return f'Chaque chiffre doit citer une page entre {premiere} et {derniere}.'
            # un paragraphe porte la page où il commence : le chiffre peut être sur la page suivante
            pages = doc.textes_pages[chiffre['page'] - 1:chiffre['page'] + 1]
            valeur = _sans_espaces(str(chiffre.get('valeur') or ''))
            pages.append(blocs_par_page.get(chiffre['page'], ''))
            if not valeur or not any(valeur in _sans_espaces(page) for page in pages):
                return f"Le chiffre « {chiffre.get('valeur')} » n'est pas écrit à la page {chiffre['page']}."
        return None

    return verifier
