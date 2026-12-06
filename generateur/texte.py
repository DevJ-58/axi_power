"""Mesure du texte pour éviter tout débordement.

On simule les retours à la ligne de PowerPoint avec les vraies polices
(dossier polices/) pour choisir une taille qui tient dans la zone. Un mot
plus large que la zone fait baisser la taille : aucun mot n'est jamais coupé.
"""
import os
from functools import lru_cache

from PIL import ImageFont

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOSSIERS = [os.path.join(RACINE, 'polices'),
            os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Microsoft', 'Windows', 'Fonts'),
            r'C:\Windows\Fonts', '/usr/share/fonts/truetype', '/Library/Fonts']
# Polices de repli si la police du thème n'est pas trouvée, avec une marge de sécurité.
REPLI = {True: ('segoeuib.ttf', 1.18), False: ('segoeui.ttf', 1.06)}
PX_PAR_PT = 96 / 72


class TexteTropLong(ValueError):
    pass


def _trouver(nom, gras):
    """Cherche le fichier de la police (ex. Syne-Bold.ttf)."""
    base = nom.replace(' ', '')
    noms = [f'{base}-Bold.ttf', f'{base}-ExtraBold.ttf', f'{base}[wght].ttf', f'{base}-VariableFont_wght.ttf'] if gras \
        else [f'{base}-Regular.ttf', f'{base}-Medium.ttf', f'{base}[wght].ttf', f'{base}-VariableFont_wght.ttf']
    for d in DOSSIERS:
        for n in noms:
            p = os.path.join(d, n)
            if os.path.isfile(p):
                return p
    return None


@lru_cache(maxsize=None)
def police(nom, gras, taille_px):
    chemin = _trouver(nom, gras)
    facteur = 1.0
    if chemin is None:
        fichier, facteur = REPLI[gras]
        chemin = next((os.path.join(d, fichier) for d in DOSSIERS if os.path.isfile(os.path.join(d, fichier))), None)
    f = ImageFont.truetype(chemin, max(1, int(taille_px))) if chemin else ImageFont.load_default()
    if chemin and chemin.endswith(('[wght].ttf', 'VariableFont_wght.ttf')):
        try:
            f.set_variation_by_axes([700 if gras else 400])
        except Exception:
            pass
    return f, facteur


def polices_trouvees(titres, texte):
    return {titres: _trouver(titres, True) is not None, texte: _trouver(texte, False) is not None}


def largeur(txt, nom, gras, pt):
    f, k = police(nom, gras, pt * PX_PAR_PT)
    return f.getlength(txt) * k


def couper_lignes(txt, nom, gras, pt, l_px):
    """Retours à la ligne façon PowerPoint ; None si un mot dépasse seul."""
    lignes = []
    for para in txt.split('\n'):
        mots, cur = para.split(' '), ''
        for m in mots:
            if largeur(m, nom, gras, pt) > l_px:
                return None
            essai = (cur + ' ' + m).strip()
            if largeur(essai, nom, gras, pt) <= l_px:
                cur = essai
            else:
                lignes.append(cur)
                cur = m
        lignes.append(cur)
    return lignes


def ajuster(txt, l_px, h_px, pt_max, pt_min, nom, gras, interligne):
    """Plus grande taille (pas de 1 pt) où le texte tient dans l x h. Lève TexteTropLong sinon."""
    marge = .94  # PowerPoint et la mesure diffèrent un peu : on garde 6 % de jeu
    pt = pt_max
    while pt >= pt_min:
        lignes = couper_lignes(txt, nom, gras, pt, l_px * marge)
        if lignes is not None and len(lignes) * pt * PX_PAR_PT * interligne <= h_px:
            return pt, lignes
        pt -= 1
    raise TexteTropLong(f'« {txt[:60]}… » ne tient pas dans {int(l_px)}x{int(h_px)} px même à {pt_min} pt')
