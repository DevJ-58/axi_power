"""Combien de mots pour les notes de l'orateur de chaque diapo, selon la durée choisie.

La durée est partagée entre les diapos parlées, avec un poids par diapo, à 130 mots par minute.
"""
from moteur.repartition import Repartition

MOTS_MINUTE = 130
POIDS = {'contenu': 1, 'conclusion': 1, 'couverture': 0.5, 'sommaire': 0.5, 'intercalaire': 0.25}


def poids_total(rep: Repartition) -> float:
    complete = rep.trame == 'complete'
    conclusion = (2 if complete else 1) if rep.conclusion else 0
    return (sum(p.diapos for p in rep.parties) * POIDS['contenu'] + conclusion * POIDS['conclusion']
            + POIDS['couverture'] + POIDS['sommaire'] + (len(rep.parties) * POIDS['intercalaire'] if complete else 0))


def budget(duree_min: int, rep: Repartition) -> int:
    """Mots pour une diapo de poids 1 (une diapo de contenu)."""
    return round(duree_min * MOTS_MINUTE / poids_total(rep))


def mots_pour(role: str, budget_contenu: int) -> int:
    return round(POIDS[role] * budget_contenu)


def dans_le_budget(texte: str, attendu: int) -> bool:
    return 0.5 * attendu <= len((texte or '').split()) <= 1.5 * attendu
