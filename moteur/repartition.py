"""Combien de diapos pour chaque partie : décidé par le code, jamais par l'IA.

Trame complète (25 diapos ou plus) : 2 d'ouverture, couverture, sommaire, un intercalaire par partie,
conclusion en 2 diapos, remerciement. Trame courte : couverture, sommaire, conclusion en 1 diapo,
remerciement. Sans partie « conclusion » dans le document, pas de diapo de conclusion.
Le reste va aux diapos de contenu, au prorata des mots, au moins 1 par partie, et jamais plus que
1 pour 120 mots : on ne délaye pas un texte court.
"""
from dataclasses import dataclass

from extraction.structure import DEBUT, Structure

TRAME_COMPLETE_MIN = 25
MOTS_PAR_DIAPO = 120
MOTS_MIN = 30  # en dessous, une partie n'est qu'un titre (« PARTIE I ») : elle rejoint la suivante
PARTIES_MAX = 7  # le générateur accepte de 1 à 7 parties


@dataclass
class PartiePlan:
    titres: list[str]
    indices: list[int]  # indices dans Structure.parties
    pages: tuple[int, int]
    mots: int
    diapos: int = 0


@dataclass
class Repartition:
    trame: str  # 'complete' ou 'courte'
    parties: list[PartiePlan]
    conclusion: list[int]  # indices des parties de rôle conclusion
    fixes: int
    ecart: dict | None


def retenues(structure: Structure) -> tuple[list[int], list[int]]:
    """(parties du plan, parties de conclusion) ; écartées : début sans titre, hors présentation, vides."""
    plan, conclusion = [], []
    for i, p in enumerate(structure.parties):
        if p.titre == DEBUT or p.hors_presentation or p.mots <= 0:
            continue
        (conclusion if p.role == 'conclusion' else plan).append(i)
    return plan, conclusion


def sans_titres(structure: Structure) -> bool:
    """Du texte, mais aucun titre reconnu : tout est resté dans le début du document."""
    return all(p.titre == DEBUT for p in structure.parties) and sum(p.mots for p in structure.parties) >= MOTS_MIN


def _fixes(trame: str, nb_parties: int, avec_conclusion: bool) -> int:
    if trame == 'complete':
        return 2 + 1 + 1 + nb_parties + (2 if avec_conclusion else 0) + 1
    return 1 + 1 + (1 if avec_conclusion else 0) + 1


def _unir(parties: list[PartiePlan], a: int, b: int) -> list[PartiePlan]:
    p, q = parties[a], parties[b]
    union = PartiePlan(p.titres + q.titres, p.indices + q.indices,
                       (min(p.pages[0], q.pages[0]), max(p.pages[1], q.pages[1])), p.mots + q.mots)
    return parties[:a] + [union] + parties[b + 1:]


def _fusionner(parties: list[PartiePlan]) -> list[PartiePlan]:
    """La partie la plus courte rejoint sa voisine précédente (la première rejoint la suivante)."""
    k = min(range(len(parties)), key=lambda i: (parties[i].mots, i))
    return _unir(parties, *((k - 1, k) if k > 0 else (0, 1)))


def _titres_seuls(parties: list[PartiePlan]) -> list[PartiePlan]:
    """Une partie de moins de MOTS_MIN mots rejoint la suivante (la dernière rejoint la précédente)."""
    k = 0
    while k < len(parties) and len(parties) > 1:
        if parties[k].mots < MOTS_MIN:
            parties = _unir(parties, *((k, k + 1) if k + 1 < len(parties) else (k - 1, k)))
            k = max(k - 1, 0)
        else:
            k += 1
    return parties


def _partager(parties: list[PartiePlan], contenu: int) -> None:
    """Au prorata des mots (plus fort reste), au moins 1, au plus le plafond de chaque partie."""
    total = sum(p.mots for p in parties)
    plafonds = [max(1, p.mots // MOTS_PAR_DIAPO) for p in parties]
    quotas = [contenu * p.mots / total for p in parties]
    parts = [min(plafond, max(1, int(q))) for q, plafond in zip(quotas, plafonds)]
    while sum(parts) > contenu:  # le minimum de 1 a pu dépasser : on reprend au plus servi
        i = max((i for i in range(len(parts)) if parts[i] > 1), key=lambda i: parts[i] - quotas[i])
        parts[i] -= 1
    while sum(parts) < contenu:
        possibles = [i for i in range(len(parts)) if parts[i] < plafonds[i]]
        if not possibles:
            break
        i = max(possibles, key=lambda i: (quotas[i] - parts[i], -i))
        parts[i] += 1
    for p, n in zip(parties, parts):
        p.diapos = n


def repartir(structure: Structure, nb_diapos: int) -> Repartition | None:
    """None : aucune partie exploitable (document trop pauvre)."""
    plan, conclusion = retenues(structure)
    if not plan:
        return None
    trame = 'complete' if nb_diapos >= TRAME_COMPLETE_MIN else 'courte'
    parties = [PartiePlan([structure.parties[i].titre], [i], structure.parties[i].pages, structure.parties[i].mots)
               for i in plan]
    parties = _titres_seuls(parties)
    if sum(p.mots for p in parties) < MOTS_MIN:
        return None
    while len(parties) > PARTIES_MAX or (
            len(parties) > 1 and nb_diapos - _fixes(trame, len(parties), bool(conclusion)) < len(parties)):
        parties = _fusionner(parties)
    fixes = _fixes(trame, len(parties), bool(conclusion))
    contenu = nb_diapos - fixes
    _partager(parties, contenu)
    places = sum(p.diapos for p in parties)
    ecart = None if places >= contenu else {'demande': nb_diapos, 'possible': fixes + places}
    return Repartition(trame, parties, conclusion, fixes, ecart)
