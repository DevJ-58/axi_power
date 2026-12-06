"""Le plan de la soutenance : l'IA donne les titres, le code impose le nombre de diapos et les pages.

L'IA reçoit les idées déjà résumées de chaque partie (texte anonymisé) et le nombre de diapos voulu
pour chacune. Le code refuse un plan qui n'a pas exactement ce nombre, ou qui cite une page hors de
la partie.
"""
import json
from collections.abc import Callable

from moteur.repartition import Repartition

LANGUES = {'fr': 'en français', 'en': 'en anglais'}

_DIAPO = {'type': 'object', 'properties': {'titre': {'type': 'string'},
                                          'pages': {'type': 'array', 'items': {'type': 'integer'}}},
          'required': ['titre', 'pages']}
SCHEMA_PLAN = {
    'type': 'object',
    'properties': {
        'parties': {'type': 'array', 'items': {
            'type': 'object',
            'properties': {'titre': {'type': 'string'}, 'accroche': {'type': 'string'},
                           'diapos': {'type': 'array', 'items': _DIAPO}},
            'required': ['titre', 'accroche', 'diapos']}},
        'conclusion': {'type': 'object', 'properties': {
            'phrase': {'type': 'string'},
            'bilan': {'type': 'array', 'items': {'type': 'string'}},
            'perspectives': {'type': 'array', 'items': {'type': 'string'}}},
            'required': ['phrase', 'bilan', 'perspectives']},
    },
    'required': ['parties', 'conclusion'],
}


def consigne_plan(langue: str) -> str:
    return (
        "Tu prépares le plan de la soutenance d'un étudiant à partir des idées de son document, déjà "
        "rangées par partie. Pour chaque partie, dans l'ordre reçu, donne un titre de partie, une accroche "
        "d'une phrase, et exactement le nombre de diapos demandé (champ diapos). "
        "Chaque diapo porte une seule idée ; son titre affirme ou raconte quelque chose (pas une simple "
        "étiquette comme « Méthodologie ») ; ses pages sont celles des idées qu'elle reprend. "
        "Pour la conclusion, une phrase finale, un bilan et des perspectives, tirés seulement des idées "
        "de la conclusion reçues ; s'il n'y en a pas, laisse les champs vides. "
        "N'invente rien : aucune idée, aucun chiffre, aucun nom qui ne soit dans les idées reçues. "
        "Les repères entre crochets comme [ÉTUDIANT-1] remplacent des noms : garde-les tels quels. "
        f"Écris tous les textes {LANGUES.get(langue, LANGUES['fr'])}.")


def _idees(resumes: dict, indices: list[int]) -> list[dict]:
    return [idee for i in indices for idee in (resumes.get(i) or {}).get('idees', [])]


def entree_plan(rep: Repartition, resumes: dict, langue: str, type_document: str) -> str:
    """Ce qui est envoyé à l'IA comme document (des idées déjà anonymisées)."""
    donnees = {
        'type_document': type_document,
        'langue': langue,
        'parties': [{'numero': k + 1, 'titres_dans_le_document': p.titres, 'pages': list(p.pages),
                     'diapos': p.diapos, 'idees': _idees(resumes, p.indices)} for k, p in enumerate(rep.parties)],
        'conclusion': {'idees': _idees(resumes, rep.conclusion)} if rep.conclusion else None,
    }
    return json.dumps(donnees, ensure_ascii=False, indent=1)


def _texte(valeur) -> bool:
    return isinstance(valeur, str) and bool(valeur.strip())


def verifier_plan(rep: Repartition) -> Callable[[dict], str | None]:
    def verifier(plan: dict) -> str | None:
        parties = plan.get('parties')
        if not isinstance(parties, list) or len(parties) != len(rep.parties):
            return f'Il faut exactement {len(rep.parties)} parties, dans l\'ordre reçu.'
        for k, (partie, attendue) in enumerate(zip(parties, rep.parties), start=1):
            if not isinstance(partie, dict) or not _texte(partie.get('titre')):
                return f'La partie {k} doit avoir un titre.'
            diapos = partie.get('diapos')
            if not isinstance(diapos, list) or len(diapos) != attendue.diapos:
                return f'La partie {k} doit avoir exactement {attendue.diapos} diapos.'
            premiere, derniere = attendue.pages
            for diapo in diapos:
                if not isinstance(diapo, dict) or not _texte(diapo.get('titre')):
                    return f'Chaque diapo de la partie {k} doit avoir un titre.'
                pages = diapo.get('pages')
                if not isinstance(pages, list) or not pages or not all(
                        isinstance(p, int) and not isinstance(p, bool) and premiere <= p <= derniere for p in pages):
                    return f'Les diapos de la partie {k} doivent citer des pages entre {premiere} et {derniere}.'
        conclusion = plan.get('conclusion') or {}
        if rep.conclusion and not _texte(conclusion.get('phrase')):
            return 'La conclusion doit avoir une phrase finale.'
        if rep.conclusion and rep.trame == 'complete' and not any(
                _texte(t) for t in (conclusion.get('bilan') or []) + (conclusion.get('perspectives') or [])):
            return 'La conclusion doit avoir un bilan ou des perspectives.'
        return None

    return verifier


def assembler(rep: Repartition, plan_ia: dict) -> dict:
    """Le plan final : ce que l'IA a écrit, avec les titres et pages du document pour chaque partie."""
    parties = [{'titre': p['titre'], 'accroche': p.get('accroche', ''), 'titres_document': attendue.titres,
                'pages': list(attendue.pages),
                'diapos': [{'titre': d['titre'], 'pages': d['pages']} for d in p['diapos']]}
               for p, attendue in zip(plan_ia['parties'], rep.parties)]
    return {'parties': parties, 'conclusion': plan_ia.get('conclusion') or {} if rep.conclusion else {}}
