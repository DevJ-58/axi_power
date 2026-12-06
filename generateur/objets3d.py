"""Objets 3D originaux, calculés par lancer de rayons aux couleurs de la palette.

Ce sont nos propres images (aucun droit de tiers). Elles sont mises en cache
par palette : un deuxième passage avec les mêmes couleurs est immédiat.
"""
import hashlib
import os

import numpy as np
from PIL import Image

from .texte import RACINE

NOMS = ['anneau', 'sphere', 'capsule', 'cube', 'galets', 'arc']
norm = lambda v: v / np.linalg.norm(v, axis=-1, keepdims=True)


def _rot(ax, ay, az):
    Rx = np.array([[1, 0, 0], [0, np.cos(ax), -np.sin(ax)], [0, np.sin(ax), np.cos(ax)]])
    Ry = np.array([[np.cos(ay), 0, np.sin(ay)], [0, 1, 0], [-np.sin(ay), 0, np.cos(ay)]])
    Rz = np.array([[np.cos(az), -np.sin(az), 0], [np.sin(az), np.cos(az), 0], [0, 0, 1]])
    return Rz @ Rx @ Ry


def _lancer(sdf, tilt, N, base, eclat, pas):
    S = N * 2
    g = np.linspace(-1.25, 1.25, S)
    x, y = np.meshgrid(g, -g)
    R = _rot(*tilt)
    o = np.stack([x, y, np.full_like(x, 3)], -1).reshape(-1, 3) @ R
    d = np.array([0, 0, -1.]) @ R
    t = np.zeros(len(o)); hit = np.zeros(len(o), bool); act = np.arange(len(o))
    for _ in range(int(110 / pas)):
        q = sdf(o[act] + t[act, None] * d)
        t[act] += q * pas
        h = q < 1.5e-3
        hit[act[h]] = True
        act = act[(~h) & (t[act] < 6)]
        if not len(act):
            break
    p = o[hit] + t[hit, None] * d
    e = 1e-3
    n = norm(np.stack([sdf(p + np.eye(3)[i] * e) - sdf(p - np.eye(3)[i] * e) for i in range(3)], -1)) @ R.T
    base, eclat = np.array(base), np.array(eclat)
    col = np.zeros((len(p), 3)) + base * .38
    col += np.clip(n @ norm(np.array([-.55, .75, .5])), 0, 1)[:, None] * base * .85
    r = 2 * n[:, 2:3] * n - np.array([0, 0, 1.])
    for L, c, k in [((-.5, .7, .5), (1, 1, 1), 50), ((.9, -.1, .35), eclat, 8),
                    ((.1, -.9, .25), eclat, 4), ((-.2, .35, .9), (1, 1, 1), 260)]:
        col += np.clip(r @ norm(np.array(L, float)), 0, 1)[:, None] ** k * np.array(c) * .62
    col += ((1 - np.clip(n[:, 2], 0, 1)) ** 2.5)[:, None] * eclat * .45
    img = np.zeros((S * S, 4)); img[hit, :3] = np.clip(col, 0, 1); img[hit, 3] = 1
    return Image.fromarray((img.reshape(S, S, 4) * 255).astype('uint8'), 'RGBA').resize((N, N), Image.LANCZOS)


def _tore(R, r):
    return lambda p: np.hypot(np.hypot(p[:, 0], p[:, 1]) - R, p[:, 2]) - r


def _sphere(p):
    return np.linalg.norm(p, axis=1) - 1.1


def _capsule(p):
    q = p.copy(); q[:, 1] = q[:, 1] - np.clip(q[:, 1], -.6, .6)
    return np.linalg.norm(q, axis=1) - .5


def _cube(p):
    q = np.abs(p) - .62
    return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - .16


def _galets(p):
    d = np.full(len(p), 9.)
    for c, r in [((-.25, -.15, 0), .55), ((.6, .45, .1), .34), ((-.75, .62, -.1), .2),
                 ((.55, -.65, 0), .26), ((.05, .82, -.2), .13)]:
        d = np.minimum(d, np.linalg.norm(p - np.array(c), axis=1) - r)
    return d


def _arc(p):
    """Tore ouvert (trois quarts)."""
    return np.maximum(_tore(.85, .11)(p), np.minimum(p[:, 0], p[:, 1]))


FORMES = {
    'anneau': (_tore(.9, .14), (.95, .35, 0), 'principal'),
    'sphere': (_sphere, (0, 0, 0), 'principal'),
    'capsule': (_capsule, (.3, .2, -.7), 'fonce'),
    'cube': (_cube, (.6, .7, .1), 'principal'),
    'galets': (_galets, (.2, .3, 0), 'fonce'),
    'arc': (_arc, (.5, -.2, .3), 'principal'),
}


def preparer(pal, N=460):
    """Calcule (ou relit en cache) les objets 3D et le halo ; renvoie {nom: chemin png}."""
    cle = hashlib.sha1(f'{pal.fond}{pal.principal}{pal.fonce}{N}v2'.encode()).hexdigest()[:10]
    dossier = os.path.join(RACINE, 'cache', 'objets3d', cle)
    os.makedirs(dossier, exist_ok=True)
    eclat = tuple(.55 + .45 * v for v in pal.rgb01('principal'))
    chemins = {}
    for nom, (sdf, tilt, teinte) in FORMES.items():
        f = os.path.join(dossier, nom + '.png')
        if not os.path.exists(f):
            base = pal.rgb01(teinte)
            if teinte == 'fonce':
                base = tuple(.6 * a + .4 * b for a, b in zip(base, pal.rgb01('principal')))
            _lancer(sdf, tilt, N, base, eclat, .7).save(f)
        chemins[nom] = f
    f = os.path.join(dossier, 'halo.png')
    if not os.path.exists(f):
        g = np.linspace(-1, 1, 400)
        x, y = np.meshgrid(g, g)
        a = np.clip(1 - np.hypot(x, y), 0, 1) ** 2 * .34
        c = pal.rgb01('principal')
        Image.fromarray((np.dstack([np.full_like(a, c[0]), np.full_like(a, c[1]), np.full_like(a, c[2]), a]) * 255)
                        .astype('uint8'), 'RGBA').save(f)
    chemins['halo'] = f
    return chemins
