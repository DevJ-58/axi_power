"""Calcule les images de la vidéo du site : le « a » d'axi_power en 3D, anneaux, sphères, soies.

Tout est calculé ici (aucune image de tiers). Sortie : sortie/video/img (ignoré par git).
Usage : .venv/Scripts/python design/video/rendre.py
"""
import os

import numpy as np
from PIL import Image, ImageFilter

RACINE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
O = os.path.join(RACINE, 'sortie', 'video', 'img')
os.makedirs(O, exist_ok=True)
ROUGE = (.78, .05, .09)      # #C8121F en lumière
CHAUD = (1, .35, .3)


def norm(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def rot(ax, ay, az=0.):
    Rx = np.array([[1, 0, 0], [0, np.cos(ax), -np.sin(ax)], [0, np.sin(ax), np.cos(ax)]])
    Ry = np.array([[np.cos(ay), 0, np.sin(ay)], [0, 1, 0], [-np.sin(ay), 0, np.cos(ay)]])
    Rz = np.array([[np.cos(az), -np.sin(az), 0], [np.sin(az), np.cos(az), 0], [0, 0, 1]])
    return Rx @ Ry @ Rz


def lancer(nom, sdf, N=720, incl=(0, 0, 0), base=ROUGE, chaud=CHAUD, champ=1.25):
    """Raymarching orthographique, rendu brillant (même éclairage que la référence Story)."""
    S = N * 2
    g = np.linspace(-champ, champ, S)
    x, y = np.meshgrid(g, -g)
    R = rot(*incl)
    o = np.stack([x, y, np.full_like(x, 3)], -1).reshape(-1, 3) @ R.T
    d = np.array([0, 0, -1.]) @ R.T
    t = np.zeros(len(o)); hit = np.zeros(len(o), bool); vivant = np.arange(len(o))
    for _ in range(110):
        dist = sdf(o[vivant] + t[vivant, None] * d)
        t[vivant] += dist
        h = dist < 1e-3
        hit[vivant[h]] = True
        vivant = vivant[(~h) & (t[vivant] < 6)]
    p = o[hit] + t[hit, None] * d
    e = 1e-3
    n = norm(np.stack([sdf(p + np.eye(3)[i] * e) - sdf(p - np.eye(3)[i] * e) for i in range(3)], -1)) @ R
    v = np.array([0, 0, 1.])
    col = np.zeros((len(p), 3)) + np.array(base) * .09
    dif = np.clip(n @ norm(np.array([-.6, .7, .55])), 0, 1)
    col += dif[:, None] * np.array(base)
    r = 2 * (n @ v)[:, None] * n - v
    for L, c, k in [((-.5, .7, .5), (1, .93, .9), 60), ((.9, -.1, .35), chaud, 14),
                    ((.1, -.9, .2), tuple(np.array(base) * .9), 6), ((-.2, .35, .9), (1, 1, 1), 300)]:
        col += np.clip(r @ norm(np.array(L, float)), 0, 1)[:, None] ** k * np.array(c) * .9
    col += ((1 - np.clip(n @ v, 0, 1)) ** 3)[:, None] * np.array(chaud) * .8
    img = np.zeros((S * S, 4))
    img[hit, :3] = np.clip(col, 0, 1) ** .9
    img[hit, 3] = 1
    Image.fromarray((img.reshape(S, S, 4) * 255).astype('uint8')).resize((N, N), Image.LANCZOS).save(f'{O}/{nom}.png')
    print('écrit', nom)


# ───── formes ─────
def tore(R, r):
    return lambda p: np.hypot(np.hypot(p[:, 0], p[:, 1]) - R, p[:, 2]) - r


def boule(c, r):
    c = np.array(c, float)
    return lambda p: np.linalg.norm(p - c, axis=1) - r


def capsule_v(x, y0, y1, r):
    def f(p):
        q = p.copy(); q[:, 0] -= x
        q[:, 1] -= np.clip(q[:, 1], y0, y1)
        return np.linalg.norm(q, axis=1) - r
    return f


def lettre_a(p):
    """Le symbole du logo en volume : anneau + jambe + point (proportions du SVG)."""
    q = p + np.array([.08, 0, 0])            # recentre l'ensemble
    anneau = tore(.6, .2)(q)
    jambe = capsule_v(.66, -.6, .6, .18)(q)
    point = boule((0, .03, .05), .16)(q)
    return np.minimum(np.minimum(anneau, jambe), point)


def soie(nom, W=2400, H=900, graine=3, base=ROUGE, chaud=(1, .45, .4), clair=False):
    r = np.random.default_rng(graine)
    x, y = np.meshgrid(np.linspace(0, 8, W // 2), np.linspace(0, 3, H // 2))
    img = np.zeros(x.shape + (3,)) + (np.array([.95, .93, .92]) if clair else np.array(base) * .045 + .008)
    for i in range(7):
        c = .35 + i * .38 + .45 * np.sin(x * r.uniform(.5, 1.1) + r.uniform(0, 6)) + .2 * np.sin(x * r.uniform(1.3, 2.2) + r.uniform(0, 6))
        w = .10 + .12 * (.5 + .5 * np.sin(x * r.uniform(.4, 1) + i))
        q = (y - c) / w
        a = np.exp(-q ** 4)
        ombre = .12 + .6 * np.clip(np.sin(q * 1.7 + x * .9 + i), 0, 1) ** 3
        coul = ombre[..., None] * np.array(base) + (np.exp(-((q - .62) / .07) ** 2) * .5)[..., None] * np.array(chaud)
        img = img * (1 - a[..., None] * .93) + coul * a[..., None] * .93
    vig = np.clip(1.1 - ((y - 1.5) / (30 if clair else 2.3)) ** 2, 0, 1)[..., None]
    im = Image.fromarray((np.clip(img * vig, 0, 1) * 255).astype('uint8')).resize((W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(1))
    if clair:
        im = Image.blend(Image.new('RGB', im.size, (246, 242, 240)), im, .16)
    im.save(f'{O}/{nom}.jpg', quality=90)
    print('écrit', nom)


def lueur(nom, base=ROUGE, force=.7):
    g = np.linspace(-1, 1, 500)
    x, y = np.meshgrid(g, g)
    a = np.clip(1 - np.hypot(x, y), 0, 1) ** 2.2 * force
    Image.fromarray((np.dstack([np.full_like(a, base[0]), np.full_like(a, base[1]), np.full_like(a, base[2]), a]) * 255).astype('uint8')).save(f'{O}/{nom}.png')


if __name__ == '__main__':
    # le « a » sous quatre angles : face, trois-quarts, couché, de profil
    lancer('a_face', lettre_a, incl=(.12, -.18, 0))
    lancer('a_trois_quarts', lettre_a, incl=(.35, .65, -.1))
    lancer('a_couche', lettre_a, incl=(1.0, .25, .3))
    lancer('a_profil', lettre_a, incl=(.2, 1.2, .15))
    lancer('anneau_fin', tore(.88, .07), incl=(1.05, .3, 0))
    lancer('anneau', tore(.85, .17), incl=(.95, .35, 0))
    lancer('sphere', boule((0, 0, 0), 1.1))
    soie('soie_rouge', graine=11)
    soie('soie_claire', graine=5, base=(.86, .07, .11), chaud=(1, .4, .35), clair=True)
    lueur('lueur_rouge')
    lueur('lueur_claire', base=(.86, .07, .11), force=.35)
