"""Construit le logo axi_power (piste B, l'anneau) : symbole, mot dessiné, assemblages.

Tout est géométrique (anneaux, barres, arcs) : aucune police n'est utilisée,
donc aucune licence de police à respecter.
Usage : python construire_logo.py  (écrit les SVG dans ce dossier)
"""
import math
import os

ICI = os.path.dirname(os.path.abspath(__file__))
ROUGE, NOIR, BLANC = '#C8121F', '#141010', '#FFFFFF'


def anneau(cx, cy, R, r):
    """Anneau plein (deux cercles, le trou en evenodd)."""
    return (f'M{cx - R:.2f},{cy:.2f} A{R},{R} 0 1 0 {cx + R:.2f},{cy:.2f} A{R},{R} 0 1 0 {cx - R:.2f},{cy:.2f} Z '
            f'M{cx - r:.2f},{cy:.2f} A{r},{r} 0 1 1 {cx + r:.2f},{cy:.2f} A{r},{r} 0 1 1 {cx - r:.2f},{cy:.2f} Z')


def barre(x, y, w, h, rx=None):
    """Rectangle arrondi en chemin."""
    rx = min(w, h) / 2 if rx is None else rx
    return (f'M{x + rx:.2f},{y:.2f} H{x + w - rx:.2f} A{rx},{rx} 0 0 1 {x + w:.2f},{y + rx:.2f} V{y + h - rx:.2f} '
            f'A{rx},{rx} 0 0 1 {x + w - rx:.2f},{y + h:.2f} H{x + rx:.2f} A{rx},{rx} 0 0 1 {x:.2f},{y + h - rx:.2f} '
            f'V{y + rx:.2f} A{rx},{rx} 0 0 1 {x + rx:.2f},{y:.2f} Z')


def disque(cx, cy, r):
    return f'M{cx - r:.2f},{cy:.2f} A{r},{r} 0 1 0 {cx + r:.2f},{cy:.2f} A{r},{r} 0 1 0 {cx - r:.2f},{cy:.2f} Z'


def poly(*pts):
    return 'M' + ' L'.join(f'{x:.2f},{y:.2f}' for x, y in pts) + ' Z'


def arc_bande(cx, cy, R, r, a0, a1):
    """Portion d'anneau de l'angle a0 à a1 (degrés, sens horaire à l'écran)."""
    p = lambda rad, a: (cx + rad * math.cos(math.radians(a)), cy + rad * math.sin(math.radians(a)))
    grand = 1 if (a1 - a0) % 360 > 180 else 0
    (x0, y0), (x1, y1) = p(R, a0), p(R, a1)
    (x2, y2), (x3, y3) = p(r, a1), p(r, a0)
    return (f'M{x0:.2f},{y0:.2f} A{R},{R} 0 {grand} 1 {x1:.2f},{y1:.2f} L{x2:.2f},{y2:.2f} '
            f'A{r},{r} 0 {grand} 0 {x3:.2f},{y3:.2f} Z')


# ───── symbole ─────
def symbole(petit=False):
    """Le « a » : anneau + jambe + point. Version petite : contre-forme plus ouverte, traits plus épais."""
    if petit:
        R, r, jambe, point = 82, 42, 40, 19
    else:
        R, r, jambe, point = 75, 38, 34, 14  # R : 74 + 1 de dépassement optique (forme ronde)
    cy = 150 if not petit else 146
    cx = 120 if not petit else 116
    top, bas = cy - R + 1, cy + R - 1
    jx = cx + R - jambe + 2  # la jambe mord l'anneau
    return [(anneau(cx, cy, R, r), 'a'), (barre(jx, top, jambe, bas - top), 'a'),
            (disque(cx, cy - 3, point), 'point')]  # point un peu au-dessus du centre (centre optique)


# ───── mot « axi_power » ─────
T, R5, r5 = 24, 50, 26  # épaisseur, rayon extérieur, rayon intérieur (hauteur d'x = 100)


def lettres():
    """Chaque lettre : (largeur, [(chemin, rôle)]) avec la ligne de base à y=100."""
    L = {}
    L['a'] = (100, [(anneau(50, 50, R5, r5), 't'), (barre(76, 0, T, 100), 't')])
    L['x'] = (92, [(poly((0, 0), (27, 0), (92, 100), (65, 100)), 't'), (poly((92, 0), (65, 0), (0, 100), (27, 100)), 't')])
    L['i'] = (24, [(barre(0, 0, T, 100), 't'), (disque(12, -32, 13), 'point')])
    L['_'] = (72, [(barre(0, 88, 72, 22, 4), 'souligne')])
    L['p'] = (112, [(barre(0, 0, T, 150), 't'), (anneau(62, 50, R5, r5), 't')])
    L['o'] = (100, [(anneau(50, 50, R5, r5), 't')])
    L['w'] = (152, [(poly((0, 0), (24, 0), (47, 100), (23, 100)), 't'), (poly((23, 100), (47, 100), (82, 0), (58, 0)), 't'),
                    (poly((58, 0), (82, 0), (117, 100), (93, 100)), 't'), (poly((93, 100), (117, 100), (152, 0), (128, 0)), 't')])
    L['e'] = (100, [(arc_bande(50, 50, R5, r5, 42, 370), 't'), (barre(2, 39, 96, 18, 3), 't')])
    L['r'] = (82, [(barre(0, 0, T, 100), 't'), (arc_bande(62, 50, R5, r5, 180, 292), 't')])
    return L


ESPACE = {('a', 'x'): 12, ('x', 'i'): 14, ('i', '_'): 10, ('_', 'p'): 10, ('p', 'o'): 14, ('o', 'w'): 10, ('w', 'e'): 10, ('e', 'r'): 14}


def mot(x0=0, y0=0, echelle=1.0):
    L = lettres(); x = 0; morceaux = []; prec = None
    for c in 'axi_power':
        if prec:
            x += ESPACE[(prec, c)]
        w, parts = L[c]
        for d, role in parts:
            morceaux.append((d, role, x))
        x += w; prec = c
    return morceaux, x


def svg(vb, corps):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}">{corps}</svg>\n'


def couleur(role, theme):
    """theme : couleurs (lettres, souligné/accents, symbole)."""
    lettres_, accent, symb = theme
    return {'t': lettres_, 'souligne': accent, 'point': accent, 'a': symb}[role]


def rendu_mot(theme, ox, oy, k):
    m, w = mot()
    out = []
    for d, role, x in m:
        out.append(f'<path fill="{couleur(role, theme)}" fill-rule="evenodd" transform="translate({ox + x * k:.2f},{oy:.2f}) scale({k})" d="{d}"/>')
    return ''.join(out), w * k


def rendu_symbole(theme, ox=0, oy=0, k=1.0, petit=False):
    lettres_, accent, symb = theme
    out = []
    for d, role in symbole(petit):
        c = symb if role == 'a' else accent
        out.append(f'<path fill="{c}" fill-rule="evenodd" transform="translate({ox:.2f},{oy:.2f}) scale({k})" d="{d}"/>')
    return ''.join(out)


THEMES = {
    'couleur': (NOIR, ROUGE, ROUGE),      # mot noir, souligné et symbole rouges
    'inverse': (BLANC, ROUGE, ROUGE),     # sur fond noir
    'noir': (NOIR, NOIR, NOIR),
    'blanc': (BLANC, BLANC, BLANC),       # sur fond rouge ou photo
}


def ecrire():
    for nom, th in THEMES.items():
        open(os.path.join(ICI, f'symbole-{nom}.svg'), 'w').write(svg('0 0 256 256', rendu_symbole(th)))
        # horizontal : symbole 256 de haut, mot à hauteur d'x 0,62 du symbole
        k = .74
        corps_m, wm = rendu_mot(th, 268, 150 - 50 * k, k)  # hauteur d'x centrée sur l'anneau
        open(os.path.join(ICI, f'horizontal-{nom}.svg'), 'w').write(
            svg(f'0 0 {int(268 + wm + 30)} 256', rendu_symbole(th) + corps_m))
        # empilé
        k2 = .62
        _, wm2 = mot()
        larg = max(256, wm2 * k2 + 40)
        corps2, _ = rendu_mot(th, (larg - wm2 * k2) / 2, 300, k2)
        open(os.path.join(ICI, f'empile-{nom}.svg'), 'w').write(
            svg(f'0 0 {int(larg)} 420', rendu_symbole(th, (larg - 256) / 2, 0) + corps2))
        # mot seul
        corps3, wm3 = rendu_mot(th, 10, 50, 1)
        open(os.path.join(ICI, f'mot-{nom}.svg'), 'w').write(svg(f'0 0 {int(wm3 + 20)} 220', corps3))
    open(os.path.join(ICI, 'symbole-petit.svg'), 'w').write(svg('0 0 256 256', rendu_symbole(THEMES['couleur'], petit=True)))
    print('SVG écrits dans', ICI)


if __name__ == '__main__':
    ecrire()
