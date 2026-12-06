"""Une diapo et ses outils de dessin, plus le metteur en scène des objets 3D.

Toutes les coordonnées sont en pixels sur un canevas de 1280 x 720 (16:9).
Chaque texte, image, tableau ou graphique est enregistré comme « obstacle » :
les objets 3D sont ensuite placés automatiquement là où ils ne touchent aucun
obstacle, sur une grille 3 x 3 (zones A à I), sans répéter la zone précédente.
"""
import math
import random

from PIL import Image
from pptx.enum.shapes import MSO_SHAPE as S
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN as AL
from pptx.util import Emu, Pt

from . import palette as PA
from .texte import ajuster, largeur

W, H, MARGE = 1280, 720, 70
u = lambda v: Emu(int(round(v * 9525)))
ZONES = 'ABCDEFGHI'
VOISINS = {'fade': ['rise', 'up', 'left'], 'rise': ['fade', 'up', 'down'], 'wipe': ['up', 'left', 'right'],
           'left': ['right', 'rise', 'fade'], 'right': ['left', 'rise', 'fade'], 'up': ['wipe', 'rise', 'down'],
           'down': ['up', 'rise', 'fade'], 'zoom': ['fade', 'rise', 'up']}
ECHELLES = {'graine': (36, 90), 'petit': (120, 190), 'moyen': (210, 400), 'geant': (620, 920)}


def zone_de(x, y):
    c = min(2, max(0, int(x // (W / 3))))
    r = min(2, max(0, int(y // (H / 3))))
    return ZONES[r * 3 + c]


def centre_zone(z):
    i = ZONES.index(z)
    return (W / 6) * (2 * (i % 3) + 1), (H / 6) * (2 * (i // 3) + 1)


def sq(x, y, d):
    return (x - d / 2, y - d / 2, d, d)


def _inter(a, b, m=0):
    return not (a[0] + a[2] + m <= b[0] or b[0] + b[2] + m <= a[0] or a[1] + a[3] + m <= b[1] or b[1] + b[3] + m <= a[1])


def _cercle_rect(cx, cy, r, b, m):
    nx = min(max(cx, b[0] - m), b[0] + b[2] + m)
    ny = min(max(cy, b[1] - m), b[1] + b[3] + m)
    return (cx - nx) ** 2 + (cy - ny) ** 2 < r * r


def _visible(b):
    x0, y0 = max(0, b[0]), max(0, b[1])
    x1, y1 = min(W, b[0] + b[2]), min(H, b[1] + b[3])
    return max(0, x1 - x0) * max(0, y1 - y0) / (b[2] * b[3])


class Diapo:
    def __init__(self, deck, role, typ, partie=None):
        self.deck, self.role, self.typ, self.partie = deck, role, typ, partie
        self.s = deck.prs.slides.add_slide(deck.prs.slide_layouts[6])
        self.n = len(deck.prs.slides)
        self.an = []           # (groupe, id, nature, effet, délai)
        self.obstacles = []    # rectangles à ne jamais recouvrir d'un objet 3D
        self.fonds = []        # formes de fond (sous les objets 3D)
        self.textes = []       # (rect, taille, lignes) pour le contrôle
        self.acteurs = {}      # nom : (x, y, d) des objets 3D visibles
        self.spin = self.flotte = self.video = None
        self.notes = []
        bg = self.s.background.fill
        bg.solid(); bg.fore_color.theme_color = PA.FOND

    # ── outils de dessin ──
    def _a(self, q, an, nature):
        """Enregistre l'animation ; au-delà de 3 fois le même effet, prend un effet voisin.
        Un effet suivi de « ! » (ex. « zoom! » pour un chiffre clé) n'est jamais remplacé."""
        if an:
            g, e, dl = an
            if e.endswith('!'):
                e = e[:-1]
            else:
                compte = {}
                for *_, x, _ in self.an:
                    compte[x] = compte.get(x, 0) + 1
                if compte.get(e, 0) >= 3:
                    e = next((a for a in VOISINS[e] if compte.get(a, 0) < 3), e)
            self.an.append((g, q.shape_id, nature, e, dl))
        return q

    def forme(self, b, couleur, kind=S.ROUNDED_RECTANGLE, nom=None, an=None, rot=0, adj=(), ligne=None,
              fond=False, obstacle=False):
        x, y, w, h = b
        q = self.s.shapes.add_shape(kind, u(x), u(y), u(w), u(h))
        q.shadow.inherit = False
        q.rotation = rot
        if nom:
            q.name = '!!' + nom
        if couleur is None:
            q.fill.background()
        else:
            q.fill.solid(); q.fill.fore_color.theme_color = couleur
        if ligne:
            q.line.color.theme_color = ligne[0]; q.line.width = Pt(ligne[1])
        else:
            q.line.fill.background()
        if kind == S.ROUNDED_RECTANGLE:
            q.adjustments[0] = min(.5, 9 / max(1, min(w, h)))
        for i, v in enumerate(adj):
            q.adjustments[i] = v
        if q.has_text_frame:
            q.text_frame.text = ''
        if fond:
            self.fonds.append(q._element)
        if obstacle:
            self.obstacles.append(b)
        return self._a(q, an, 'shape')

    def texte(self, t, b, pt, couleur=PA.FONCE, titre=False, al=AL.LEFT, nom=None, an=None,
              ancre=MSO_ANCHOR.TOP, pt_min=None, obstacle=True, interligne=None):
        """Texte ajusté : la taille descend de pt jusqu'à pt_min pour tenir dans la zone."""
        x, y, w, h = b
        esp = interligne or (.95 if titre else 1.15)
        police = self.deck.polices[0 if titre else 1]
        taille, lignes = ajuster(t, w, h, pt, pt_min or pt, police, titre, esp * 1.22)
        q = self.s.shapes.add_textbox(u(x), u(y), u(w), u(h))
        if nom:
            q.name = '!!' + nom
        f = q.text_frame
        f.word_wrap = True; f.vertical_anchor = ancre
        f.margin_left = f.margin_right = f.margin_top = f.margin_bottom = 0
        for i, l in enumerate(t.split('\n')):
            p = f.paragraphs[0] if i == 0 else f.add_paragraph()
            p.alignment = al; p.line_spacing = esp
            r = p.add_run(); r.text = l
            r.font.size = Pt(taille); r.font.color.theme_color = couleur
            r.font.name = '+mj-lt' if titre else '+mn-lt'; r.font.bold = titre
        if obstacle:  # zone réellement occupée par le texte (largeur des lignes, pas de la boîte)
            used = len(lignes) * taille * 96 / 72 * esp * 1.22
            oy = y if ancre == MSO_ANCHOR.TOP else (y + (h - used) / 2 if ancre == MSO_ANCHOR.MIDDLE else y + h - used)
            lw = min(w, max(largeur(l, police, titre, taille) for l in lignes) / .94 + 4)
            ox = x if al == AL.LEFT else (x + (w - lw) / 2 if al == AL.CENTER else x + w - lw)
            self.obstacles.append((ox, oy, lw, used))
        self.textes.append((b, taille, lignes, t))
        return self._a(q, an, 'text')

    def image(self, chemin, b, nom=None, an=None, rot=0, ovale=False, obstacle=True):
        """Image recadrée pour remplir la zone sans déformation."""
        x, y, w, h = b
        q = self.s.shapes.add_picture(chemin, u(x), u(y), u(w), u(h))
        iw, ih = Image.open(chemin).size
        cible, src = w / h, iw / ih
        if src > cible:
            c = (1 - cible / src) / 2; q.crop_left = q.crop_right = c
        elif src < cible:
            c = (1 - src / cible) / 2; q.crop_top = q.crop_bottom = c
        q.rotation = rot % 360
        if nom:
            q.name = '!!' + nom
        if ovale:
            q.auto_shape_type = S.OVAL
        if obstacle:
            self.obstacles.append(b)
        return self._a(q, an, 'pic')

    def obstacle(self, b):
        self.obstacles.append(b)


class Metteur:
    """Place les objets 3D d'une diapo à l'autre en respectant les règles de mise en scène."""

    def __init__(self, chemins, graine=7):
        self.chemins = chemins
        self.rng = random.Random(graine)
        self.etat = {}       # nom : dict(x, y, d, rot, visible, zone)
        self.mouvements = {'h': 0, 'dv': 0}
        self.rayon = {n: self._rayon(p) for n, p in chemins.items()}

    @staticmethod
    def _rayon(chemin):
        """Distance max des pixels opaques au centre (fraction du demi-côté) : sert aux collisions."""
        im = Image.open(chemin).split()[-1].resize((100, 100))
        px = im.load(); r = 0
        for j in range(100):
            for i in range(100):
                if px[i, j] > 60:
                    r = max(r, math.hypot(i - 49.5, j - 49.5))
        return min(1, r / 50 + .04)

    def _ordre_zones(self, nom, zones):
        st = self.etat.get(nom)
        pz = st['zone'] if st and st['visible'] else None
        cand = [z for z in zones if z != pz]
        vus = st.get('vues', set()) if st else set()
        tot = self.mouvements['h'] + self.mouvements['dv']
        veut_dv = tot == 0 or self.mouvements['dv'] / tot < .45

        def score(z):
            s = self.rng.random()
            if z not in vus:
                s += 1.2
            if pz:
                a, b = ZONES.index(pz), ZONES.index(z)
                if (a // 3 != b // 3) and veut_dv:
                    s += 1.5
            return -s
        return sorted(cand, key=score)

    def placer(self, d, nom, echelle, zones=ZONES, pos=None, halo=False, vivant=False):
        """Place l'objet `nom` sur la diapo d. pos=(x, y, taille) force la position."""
        r = self.rayon[nom]
        if pos:  # position imposée : on rétrécit l'objet jusqu'à ne plus toucher aucun contenu
            x, y, dd = pos
            while dd > 30 and any(_cercle_rect(x, y, dd / 2 * r, o, 16) for o in d.obstacles):
                dd *= .9
        else:
            x = None
            for z in self._ordre_zones(nom, [z for z in zones if not (echelle == 'geant' and z == 'E')]):
                x, y, dd = self._chercher(d, z, echelle, r)
                if x is not None:
                    break
            if x is None:
                return False
        self._poser(d, nom, x, y, dd)
        if halo:
            self._poser(d, 'halo', x, y, min(1000, dd * 1.9), rot=False)
        if vivant:
            d.flotte = d.acteurs[nom][3]
        return True

    def _chercher(self, d, z, echelle, r):
        lo, hi = ECHELLES[echelle]
        cx, cy = centre_zone(z)
        col, row = ZONES.index(z) % 3, ZONES.index(z) // 3
        tailles = range(hi, lo - 1, -20)
        for dd in tailles:
            if echelle == 'geant':
                ex = {0: 0, 1: cx, 2: W}[col]; ey = {0: 0, 1: cy, 2: H}[row]
                pts = [(ex, ey), (ex + (dd * .15 if col == 0 else -dd * .15 if col == 2 else 0),
                                  ey + (dd * .15 if row == 0 else -dd * .15 if row == 2 else 0))]
            else:
                pts = [(cx, cy)] + [(cx + ox, cy + oy) for ox in (-120, 0, 120) for oy in (-70, 0, 70) if ox or oy]
            for x, y in pts:
                b = sq(x, y, dd)
                vis = _visible(b)
                if echelle == 'geant' and not (.2 <= vis <= .75):
                    continue
                if echelle != 'geant' and vis < .9:
                    continue
                if zone_de(min(max(x, 1), W - 1), min(max(y, 1), H - 1)) != z:
                    continue
                if any(_cercle_rect(x, y, dd / 2 * r, o, 16) for o in d.obstacles):
                    continue
                if any(math.hypot(x - ax, y - ay) < (dd * r + ad * self.rayon[n]) / 2 + 10
                       for n, (ax, ay, ad, _) in d.acteurs.items() if n != 'halo'):
                    continue
                return x, y, dd
        return None, None, None

    def _poser(self, d, nom, x, y, dd, rot=True):
        st = self.etat.setdefault(nom, {'rot': self.rng.randint(0, 359), 'vues': set(), 'visible': False, 'zone': None})
        if rot:
            sens = self.rng.choice((-1, 1))
            st['rot'] = (st['rot'] + sens * self.rng.randint(25, 120)) % 360
        z = zone_de(min(max(x, 1), W - 1), min(max(y, 1), H - 1))
        if nom != 'halo' and st['visible'] and st['zone']:
            a, b = ZONES.index(st['zone']), ZONES.index(z)
            self.mouvements['dv' if a // 3 != b // 3 else 'h'] += 1
        q = d.image(self.chemins[nom], sq(x, y, dd), nom=nom, rot=st['rot'] if nom != 'halo' else 0, obstacle=False)
        d.acteurs[nom] = (x, y, dd, q.shape_id)
        st.update(x=x, y=y, d=dd, zone=z, visible=True)
        if nom != 'halo':
            st['vues'].add(z)

    def finir(self, d):
        """Range hors cadre les objets non utilisés (Morph les fait sortir), puis les met sous le texte."""
        for nom in self.chemins:
            if nom in d.acteurs:
                continue
            st = self.etat.get(nom)
            if st is None:
                i = list(self.chemins).index(nom)
                x, y, dd = [(-200, -200), (W + 200, -200), (-200, H + 200), (W + 200, H + 200),
                            (W / 2, -260), (W / 2, H + 260), (-260, H / 2)][i % 7] + (180,)
                rot = 0
            else:
                dd = st['d']; dx, dy = st['x'] - W / 2, st['y'] - H / 2
                if abs(dx) / (W / 2) >= abs(dy) / (H / 2):
                    x, y = (-dd / 2 - 40 if dx < 0 else W + dd / 2 + 40), st['y']
                else:
                    x, y = st['x'], (-dd / 2 - 40 if dy < 0 else H + dd / 2 + 40)
                rot = st['rot']
                st.update(x=x, y=y, visible=False)
            d.image(self.chemins[nom], sq(x, y, dd), nom=nom, rot=rot, obstacle=False)
        # ordre de profondeur : fonds, halo, objets 3D, puis tout le reste
        arbre = d.s.shapes._spTree
        noms = ['halo'] + [n for n in self.chemins if n != 'halo']
        elems = {sh.name[2:]: sh._element for sh in d.s.shapes if sh.name.startswith('!!') and sh.name[2:] in self.chemins}
        pos = 2 + len(d.fonds)
        for el in d.fonds:
            arbre.remove(el)
        for i, el in enumerate(d.fonds):
            arbre.insert(2 + i, el)
        for n in noms:
            if n in elems:
                arbre.remove(elems[n]); arbre.insert(pos, elems[n]); pos += 1
