"""Repérer les nombres d'un texte et vérifier qu'ils viennent du document.

« 1 250 », « 1250 » et « 1 250 » (espace insécable) sont le même nombre ; « 12,5 » et « 12.5 »
aussi ; « 40 % » et « 40% » aussi. Les entiers de 1 à 10 sans % (« 3 étapes ») et les nombres
écrits dans un repère ([ÉTUDIANT-12]) ne sont pas contrôlés.
"""
import re

_NOMBRE = re.compile(r'\d(?:[   .,]?\d)*')
_REPERE = re.compile(r'\[[^\]]*\]')
_POURCENT = re.compile(r'[   ]?%')


def _normaliser(ecrit: str) -> str:
    n = re.sub(r'[   ]', '', ecrit).replace(',', '.')
    if n.count('.') > 1:  # « 1.250.000 » : points des milliers
        n = n.replace('.', '')
    return n


def _trouves(texte: str):
    sans_reperes = _REPERE.sub(lambda m: ' ' * len(m.group(0)), texte or '')
    for m in _NOMBRE.finditer(sans_reperes):
        pourcent = bool(_POURCENT.match(sans_reperes, m.end()))
        yield m.group(0), _normaliser(m.group(0)), pourcent


def nombres(texte: str) -> list[str]:
    return [n for _, n, _ in _trouves(texte)]


def _controle(normal: str, pourcent: bool) -> bool:
    return pourcent or not (normal.isdigit() and 1 <= int(normal) <= 10)


def controles(texte: str) -> list[str]:
    return [n for _, n, p in _trouves(texte) if _controle(n, p)]


def absents(texte: str, source: str) -> list[str]:
    """Les nombres contrôlés de texte qui ne sont pas dans source, tels qu'ils sont écrits."""
    connus = set(nombres(source))
    return [ecrit.strip() for ecrit, n, p in _trouves(texte) if _controle(n, p) and n not in connus]
