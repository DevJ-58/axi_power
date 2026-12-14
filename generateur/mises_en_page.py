"""Les mises en page. Chacune dessine le contenu d'une diapo puis dit au
metteur en scène quel objet 3D placer et à quelle échelle.

Animations : (groupe, effet, délai). Groupe 0 = automatique à l'arrivée,
groupes 1, 2... = un clic chacun, dans l'ordre de la parole.
"""
import math

from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE as CT, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE as S
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN as AL
from pptx.oxml.ns import qn
from pptx.util import Pt
from lxml import etree

from .palette import FOND, PRINCIPAL, FONCE, VOILE, GRIS
from .scene import sq, u, W, H
from .texte import TexteTropLong

MOTS = {
    'fr': dict(plan='Plan', merci='Merci.', questions='Vos questions ?', conclusion='Conclusion', bilan='Bilan',
               perspectives='Perspectives', encadreur='Encadreur', partie='Partie', source='Source'),
    'en': dict(plan='Outline', merci='Thank you.', questions='Your questions?', conclusion='Conclusion',
               bilan='Summary', perspectives='Next steps', encadreur='Supervisor', partie='Part', source='Source'),
}
BAS = 646  # le contenu s'arrête ici ; dessous : chapitre, folio, barre de progression


def puces(lst):
    return [(p.get('titre'), p.get('texte', '')) if isinstance(p, dict) else (None, p) for p in lst]


def titre(d, t, w=900, x=70, y=56, an=(0, 'wipe', 150)):
    d.forme((x, 38, 56, 5), PRINCIPAL, S.RECTANGLE, 'accent', (0, 'left', 0))
    return d.texte(t, (x, y, w, 96), 28, FONCE, True, nom='titre', an=an, pt_min=20)


# ───────────── ouverture, couverture, plan ─────────────
def graine(d, ctx, m):
    m.placer(d, 'sphere', None, pos=(640, 360, 18), halo=True)


def deploiement(d, ctx, m):
    marque = ctx['meta'].get('ecole') or ctx['meta'].get('titre_court') or ''
    if marque:
        d.texte(marque, (240, 596, 800, 60), 24, FONCE, True, AL.CENTER, 'marque', (0, 'zoom', 700), pt_min=16)
    m.placer(d, 'sphere', None, pos=(640, 200, 170), halo=True)
    for n, p in [('anneau', (640, 330, 520)), ('arc', (170, 150, 380)), ('cube', (1110, 520, 260)),
                 ('capsule', (1120, 130, 200)), ('galets', (190, 520, 220))]:
        m.placer(d, n, None, pos=p)


def couverture(d, ctx, m):
    me, mo = ctx['meta'], ctx['mots']
    sur = ' · '.join(x for x in (me.get('type'), me.get('filiere')) if x)
    y = 250
    if sur:
        d.texte(sur.upper(), (70, y, 640, 24), 13, PRINCIPAL, True, nom='sur', an=(0, 'fade', 200), pt_min=11)
    try:
        d.texte(me['titre'], (70, y + 40, 700, 200), 44, FONCE, True, nom='titre', an=(0, 'wipe', 350), pt_min=28)
    except TexteTropLong:  # thème long : un second essai plus petit avant de renoncer
        d.texte(me['titre'], (70, y + 40, 700, 200), 35, FONCE, True, nom='titre', an=(0, 'wipe', 350), pt_min=22)
    lig = []
    if me.get('auteur'):
        lig.append(me['auteur'])
    if me.get('encadreur'):
        lig.append(f"{mo['encadreur']} : {me['encadreur']}")
    if me.get('ecole'):
        lig.append(me['ecole'])
    if lig:
        d.texte('  ·  '.join(lig), (70, 500, 760, 56), 16, GRIS, nom='auteur', an=(0, 'rise', 1100), pt_min=13)
    if me.get('mention'):
        d.forme((70, 580, 300, 40), PRINCIPAL, nom='pastille', an=(0, 'left', 1300), obstacle=True)
        d.texte(me['mention'], (82, 580, 276, 40), 14, FOND, True, AL.CENTER, ancre=MSO_ANCHOR.MIDDLE, an=(0, 'fade', 1500), pt_min=10)
    if me.get('logo'):
        d.image(me['logo'], (70, 60, 140, 140), an=(0, 'zoom', 900))
    m.placer(d, 'anneau', 'geant', zones='CFI', halo=True)
    m.placer(d, 'sphere', 'petit', zones='BCF')


def sommaire(d, ctx, m):
    parts = ctx['parties']; n = len(parts)
    titre(d, ctx['mots']['plan'], w=600)
    cx, cy, rx, ry = 640, 405, 270, 200
    for i, p in enumerate(parts):
        a = -math.pi / 2 + 2 * math.pi * i / n + (math.pi / n if n % 2 == 0 else 0)
        x, y = cx + rx * math.cos(a), cy + ry * math.sin(a)
        dl = 400 + i * 260
        d.forme(sq(x, y, 64), FOND, S.OVAL, f'noeud{i}', (0, 'zoom', dl), ligne=(PRINCIPAL, 2.5), obstacle=True)
        d.texte(f'{i + 1}', sq(x, y, 64), 20, PRINCIPAL, True, AL.CENTER, an=(0, 'zoom', dl), ancre=MSO_ANCHOR.MIDDLE)
        gauche = x < cx - 5
        lx = x - 44 - 250 if gauche else x + 44
        d.texte(p['titre'], (lx, y - 28, 250, 56), 17, FONCE, True, AL.RIGHT if gauche else AL.LEFT,
                an=(0, 'fade', dl + 200), ancre=MSO_ANCHOR.MIDDLE, pt_min=13)
    d.forme(sq(cx, cy, 2 * ry - 40), None, S.OVAL, 'cercle', (0, 'zoom', 200), ligne=(VOILE, 1.5))
    m.placer(d, 'anneau', None, pos=(cx, cy, 250), halo=True, vivant=True)


# ───────────── intercalaires : six compositions ─────────────
def intercalaire(d, ctx, m, k, v):
    p = ctx['parties'][k]
    v %= 6
    if v == 0:
        d.forme((-420, -380, 1480, 1480), PRINCIPAL, S.OVAL, 'maree', fond=True)
        x, y, w, al, cn, ct = 80, 220, 700, AL.LEFT, FONCE, FOND
        zones = 'CFI'
    elif v == 1:
        d.forme((560, -60, 900, 840), FONCE, S.RECTANGLE, 'maree', fond=True)
        x, y, w, al, cn, ct = 620, 220, 590, AL.LEFT, PRINCIPAL, FOND
        zones = 'ADG'
    elif v == 2:
        d.forme((-20, 330, 1320, 420), PRINCIPAL, S.RECTANGLE, 'maree', fond=True)
        x, y, w, al, cn, ct = 80, 360, 1000, AL.LEFT, FONCE, FOND
        zones = 'ABC'
    elif v == 3:
        d.forme((290, -30, 700, 780), FONCE, S.RECTANGLE, 'maree', fond=True)
        x, y, w, al, cn, ct = 330, 220, 620, AL.CENTER, PRINCIPAL, FOND
        zones = 'ACGI'
    elif v == 4:
        d.forme((-300, -780, 1880, 1180), PRINCIPAL, S.OVAL, 'maree', fond=True)
        x, y, w, al, cn, ct = 240, 20, 800, AL.CENTER, FONCE, FOND
        zones = 'GHI'
    else:
        d.forme((-60, 120, 1400, 480), FONCE, S.PARALLELOGRAM, 'maree', adj=(.3,), fond=True)
        x, y, w, al, cn, ct = 200, 200, 880, AL.CENTER, PRINCIPAL, FOND
        zones = 'ACGI'
    d.texte(f'{k + 1:02d}', (x, y - 10, w, 112), 70, cn, True, al, 'num', (0, 'down', 200))
    d.texte(p['titre'], (x, y + 104, w, 110), 40, ct, True, al, 'titre', (0, 'wipe', 450), pt_min=26)
    if p.get('accroche'):
        d.texte(p['accroche'], (x, y + 220, w, 60), 18, ct, False, al, 'ligne', (0, 'rise', 900), pt_min=16)
    m.placer(d, ctx['acteur'], 'geant', zones=zones, halo=False)
    m.placer(d, ctx['second'], 'petit', zones=zones)


# ───────────── contenus ─────────────
def liste(d, ctx, m, x):
    titre(d, x['titre'])
    d.obstacle((70, 170, 740, BAS - 170))
    it = puces(x['puces']); n = len(it)
    pas = (BAS - 170) / n
    for i, (t, txt) in enumerate(it):
        y = 170 + i * pas
        d.texte(f'{i + 1:02d}', (70, y, 76, 48), 26, PRINCIPAL, True, an=(i + 1, 'left', 0))
        corps = f'{t} — {txt}' if t else txt
        d.texte(corps, (160, y + 4, 640, pas - 26), 18, FONCE, an=(i + 1, 'fade', 250), pt_min=16)
        d.forme((70, y + pas - 14, 730, 1.5), VOILE, S.RECTANGLE, an=(i + 1, 'wipe', 150))
    m.placer(d, ctx['acteur'], 'moyen', zones='CFI', halo=True, vivant=True)


def mots(d, ctx, m, x):
    titre(d, x['titre'])
    d.obstacle((70, 170, 850, BAS - 170))
    it = puces(x['puces']); n = len(it)
    pas = (BAS - 170) / n
    for i, (t, txt) in enumerate(it):
        y = 170 + i * pas
        d.texte(t, (70, y, 400, pas - 20), 34, PRINCIPAL if i % 2 == 0 else FONCE, True, an=(i + 1, 'left', 0), pt_min=22)
        d.texte(txt, (490, y + 6, 420, pas - 24), 17, GRIS, an=(i + 1, 'fade', 300), pt_min=16)
        d.forme((70, y + pas - 12, 840, 1.5), PRINCIPAL, S.RECTANGLE, an=(i + 1, 'wipe', 200))
    m.placer(d, ctx['acteur'], 'moyen', zones='CFI', halo=True, vivant=True)


def tuiles(d, ctx, m, x):
    titre(d, x['titre'])
    it = puces(x['puces']); n = len(it)
    cw = (1140 - (n - 1) * 30) / n
    for i, (t, txt) in enumerate(it):
        cx = 70 + i * (cw + 30); y = [240, 200, 240, 200][i % 4]
        d.forme((cx, y, cw, 330), FOND, nom=f'tuile{i}', an=(i + 1, 'up', 0), ligne=(PRINCIPAL, 1.5), obstacle=True)
        d.forme(sq(cx + cw / 2, y, 84), [PRINCIPAL, FONCE][i % 2], S.OVAL, f'noeud{i}', (i + 1, 'zoom', 200))
        d.texte(f'{i + 1}', sq(cx + cw / 2, y, 84), 26, FOND, True, AL.CENTER, an=(i + 1, 'zoom', 300), ancre=MSO_ANCHOR.MIDDLE)
        yy = y + 64
        if t:
            d.texte(t, (cx + 20, yy, cw - 40, 64), 20, FONCE, True, AL.CENTER, an=(i + 1, 'fade', 300), pt_min=16)
            yy += 76
        d.texte(txt, (cx + 20, yy, cw - 40, y + 330 - yy - 16), 18, GRIS, al=AL.CENTER, an=(i + 1, 'rise', 500), pt_min=16)
    m.placer(d, ctx['acteur'], 'petit', zones='GHIC')


def escalier(d, ctx, m, x):
    titre(d, x['titre'])
    d.obstacle((70, 170, 840, BAS - 170))
    it = puces(x['puces']); n = len(it)
    pas = (BAS - 170) / n
    for i, (t, txt) in enumerate(it):
        y = 170 + i * pas; xx = 70 + i * 46
        d.forme((xx, y + 6, 8, pas - 26), PRINCIPAL, nom=f'marche{i}', an=(i + 1, 'up', 0), obstacle=True)
        if t:
            d.texte(t, (xx + 30, y, 300, pas - 20), 22, PRINCIPAL, True, an=(i + 1, 'left', 100), pt_min=17)
            d.texte(txt, (xx + 350, y + 4, 470, pas - 22), 17, FONCE, an=(i + 1, 'fade', 300), pt_min=16)
        else:
            d.texte(txt, (xx + 30, y + 2, 760, pas - 22), 18, FONCE, an=(i + 1, 'right', 100), pt_min=16)
    m.placer(d, ctx['acteur'], 'moyen', zones='CFIB', halo=True, vivant=True)


def coins(d, ctx, m, x):
    titre(d, x['titre'])
    for i, (t, txt) in enumerate(puces(x['puces'])):
        cx, cy = [(70, 200), (900, 200), (70, 450), (900, 450)][i]
        d.forme((cx, cy, 260, 5), PRINCIPAL, S.RECTANGLE, an=(i + 1, 'wipe', 0))
        yy = cy + 22
        if t:
            d.texte(t, (cx, yy, 300, 40), 24, FONCE, True, an=(i + 1, 'rise', 150), pt_min=17)
            yy += 50
        d.texte(txt, (cx, yy, 300, cy + 190 - yy), 17, GRIS, an=(i + 1, 'fade', 350), pt_min=16)
    m.placer(d, ctx['acteur'], None, pos=(640, 420, 330), halo=True, vivant=True)


def chiffres(d, ctx, m, x):
    titre(d, x['titre'])
    vals = x['valeurs']; n = len(vals)
    if ctx['variante'] % 2 == 0:  # mosaïque
        cells = {2: [(70, 170, 560, 460), (650, 170, 560, 460)],
                 3: [(70, 170, 540, 460), (630, 170, 580, 220), (630, 410, 580, 220)],
                 4: [(70, 170, 540, 460), (630, 170, 580, 220), (630, 410, 280, 220), (930, 410, 280, 220)]}[n]
        for i, (v, b) in enumerate(zip(vals, cells)):
            c, tc = [(PRINCIPAL, FOND), (FONCE, FOND), (VOILE, FONCE), (VOILE, FONCE)][i]
            d.forme(b, c, nom=f'tuile{i}', an=(i + 1, ['rise', 'right', 'up', 'left'][i], 0), obstacle=True)
            grand = b[3] > 300
            d.texte(v['valeur'], (b[0] + 28, b[1] + 24, b[2] - 56, 110 if grand else 76), 64 if grand else 40, tc, True,
                    an=(i + 1, 'zoom!', 150), pt_min=28)
            ly = b[1] + (160 if grand else 104)
            d.texte(v['libelle'], (b[0] + 28, ly, b[2] - 56, b[1] + b[3] - ly - 18), 17, tc,
                    an=(i + 1, 'fade', 400), pt_min=16)
        m.placer(d, ctx['acteur'], 'petit', zones='ABC')
    else:  # cercles de résultats
        dia = min(300, (1140 - (n - 1) * 30) / n)
        x0 = 640 - (n * dia + (n - 1) * 30) / 2
        for i, v in enumerate(vals):
            cx = x0 + i * (dia + 30) + dia / 2
            d.forme(sq(cx, 400, dia), [FONCE, PRINCIPAL][i % 2], S.OVAL, f'noeud{i}', (i + 1, 'zoom', 0), obstacle=True)
            d.texte(v['valeur'], (cx - dia * .38, 400 - dia * .30, dia * .76, dia * .26), 40, FOND, True, AL.CENTER,
                    an=(i + 1, 'zoom!', 200), ancre=MSO_ANCHOR.BOTTOM, pt_min=22)
            d.texte(v['libelle'], (cx - dia * .36, 400 + 2, dia * .72, dia * .30), 16, FOND, al=AL.CENTER,
                    an=(i + 1, 'fade', 450), pt_min=12)
        m.placer(d, ctx['acteur'], 'petit', zones='ABC')


def texte_image(d, ctx, m, x):
    v = ctx['variante'] % 2
    img = x.get('image')
    if not img:  # sans image : composition à formes, jamais d'image inventée
        titre(d, x['titre'])
        d.forme((70, 180, 760, 440), FONCE, nom='bloc', an=(1, 'rise', 0), obstacle=True)
        d.forme((70, 180, 12, 440), PRINCIPAL, S.RECTANGLE, an=(1, 'up', 200))
        d.texte(x['texte'], (120, 220, 660, 360), 22, FOND, ancre=MSO_ANCHOR.MIDDLE, an=(1, 'fade', 400), pt_min=16)
        m.placer(d, ctx['acteur'], 'moyen', zones='CFI', halo=True, vivant=True)
        return
    if v == 0:
        titre(d, x['titre'], x=660, w=550)
        d.image(img, (70, 60, 540, BAS - 60), 'photo', (0, 'zoom', 200))
        d.texte(x['texte'], (660, 200, 550, 300), 18, FONCE, an=(1, 'fade', 0), pt_min=16)
        ly = 520
    else:
        titre(d, x['titre'], w=600)
        d.image(img, (700, 0, 580, 470), 'photo', (0, 'left', 200))
        d.texte(x['texte'], (70, 190, 580, 300), 18, FONCE, an=(1, 'right', 0), pt_min=16)
        ly = 520
    if x.get('legende'):
        d.forme((660 if v == 0 else 70, ly, 60, 3), PRINCIPAL, S.RECTANGLE, an=(1, 'wipe', 300))
        d.texte(x['legende'], (660 if v == 0 else 70, ly + 14, 520, 60), 16, GRIS, an=(1, 'rise', 400), pt_min=16)
    m.placer(d, ctx['acteur'], 'petit', zones='BCFI' if v == 0 else 'GHI')


def galerie(d, ctx, m, x):
    titre(d, x['titre'])
    ims = x['images']; n = len(ims)
    cw = (1140 - (n - 1) * 24) / n
    for i, im in enumerate(ims):
        y = 180 if i % 2 == 0 else 220; h = BAS - 20 - y
        b = (70 + i * (cw + 24), y, cw, h)
        d.image(im['image'], b, f'tuile{i}', (i + 1, ['left', 'up', 'down', 'right'][i % 4], 0))
        if im.get('legende'):
            d.forme((b[0], b[1] + h - 60, cw, 60), FOND, S.RECTANGLE, an=(i + 1, 'wipe', 300))
            d.texte(im['legende'], (b[0] + 16, b[1] + h - 52, cw - 32, 46), 15, FONCE, True, an=(i + 1, 'fade', 500),
                    ancre=MSO_ANCHOR.MIDDLE, pt_min=11)
    m.placer(d, ctx['acteur'], 'petit', zones='BC')


def tableau(d, ctx, m, x):
    from .texte import ajuster, TexteTropLong
    titre(d, x['titre'])
    rows = x['lignes']; nr, nc = len(rows), len(rows[0])
    tw = 1140; cw = tw / nc
    for pt in (18, 17, 16):
        try:
            hauts = []
            for i, r in enumerate(rows):
                hl = max(len(ajuster(str(v), cw - 48, 999, pt, pt, d.deck.polices[0 if i == 0 or j == 0 else 1],
                                     i == 0 or j == 0, 1.2)[1]) for j, v in enumerate(r))
                hauts.append(hl * pt * 96 / 72 * 1.2 + 26)
            if sum(hauts) <= BAS - 175:
                break
        except TexteTropLong:
            pass
    else:
        raise TexteTropLong('Tableau trop grand pour une diapo : le couper en deux')
    t = d.s.shapes.add_table(nr, nc, u(70), u(175), u(tw), u(sum(hauts)))
    d.obstacle((70, 175, tw, sum(hauts)))
    d.an.append((1, t.shape_id, 'table', 'up', 0))
    tb = t.table; tb.first_row = False; tb.horz_banding = False
    for i, r in enumerate(rows):
        tb.rows[i].height = u(hauts[i])
        for j, v in enumerate(r):
            c = tb.cell(i, j); c.text = str(v) or ' '; c.vertical_anchor = MSO_ANCHOR.MIDDLE
            c.margin_left = c.margin_right = u(24)
            c.fill.solid(); c.fill.fore_color.theme_color = PRINCIPAL if i == 0 else (VOILE if i % 2 else FOND)
            f = c.text_frame.paragraphs[0].runs[0].font
            f.size = Pt(pt); f.color.theme_color = FOND if i == 0 else FONCE
            f.name = '+mj-lt' if i == 0 or j == 0 else '+mn-lt'; f.bold = i == 0 or j == 0
    m.placer(d, ctx['acteur'], 'petit', zones='BC' if 175 + sum(hauts) > 560 else 'BCGHI')


def graphique(d, ctx, m, x):
    titre(d, x['titre'])
    forme = x.get('forme', 'barres')
    kind = {'barres': CT.BAR_CLUSTERED, 'colonnes': CT.COLUMN_CLUSTERED, 'ligne': CT.LINE_MARKERS, 'anneau': CT.DOUGHNUT}[forme]
    droite = ctx['variante'] % 2 == 0
    pos = (60, 175, 760, 460) if droite else (460, 175, 760, 460)
    if forme == 'anneau':
        pos = (70, 165, 600, 480) if droite else (610, 165, 600, 480)
    cd = CategoryChartData(); cd.categories = x['categories']; cd.add_series(x.get('serie', 'Valeur'), x['valeurs'])
    gf = d.s.shapes.add_chart(kind, *[u(v) for v in pos], cd)
    d.obstacle(pos)
    d.an.append((1, gf.shape_id, 'chart', 'zoom' if forme == 'anneau' else 'up', 0))
    g = gf.chart; g.has_title = False; g.font.size = Pt(15); g.font.name = '+mn-lt'; g.font.color.theme_color = FONCE
    pl = g.plots[0]; se = pl.series[0]
    if forme == 'anneau':
        g.has_legend = True; g.legend.include_in_layout = False; g.legend.position = XL_LEGEND_POSITION.BOTTOM
        h = pl._element.find(qn('c:holeSize'))
        if h is None:
            h = etree.SubElement(pl._element, qn('c:holeSize'))
        h.set('val', '66')
        for i in range(len(x['valeurs'])):
            q = se.points[i]; q.format.fill.solid(); q.format.fill.fore_color.theme_color = [PRINCIPAL, FONCE, VOILE, GRIS][i % 4]
    else:
        g.has_legend = False; pl.has_data_labels = True
        g.value_axis.visible = False; g.value_axis.has_major_gridlines = False; g.value_axis.minimum_scale = 0
        g.category_axis.format.line.color.theme_color = VOILE
        if forme == 'ligne':
            se.format.line.color.theme_color = PRINCIPAL; se.format.line.width = Pt(4); se.smooth = True
            pl.data_labels.position = XL_LABEL_POSITION.ABOVE
        else:
            pl.gap_width = 50; se.format.fill.solid(); se.format.fill.fore_color.theme_color = PRINCIPAL
            pl.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    ch = x.get('chiffre')
    if ch:
        bx = 860 if droite else 70
        if forme == 'anneau':
            bx = 720 if droite else 70
        d.texte(ch['valeur'], (bx, 270, 360 if forme != 'anneau' else 450, 100), 54, PRINCIPAL, True, AL.CENTER, 'chiffre', (2, 'zoom!', 0), pt_min=30)
        d.texte(ch['libelle'], (bx + 20, 380, 320 if forme != 'anneau' else 410, 90), 17, GRIS, al=AL.CENTER, nom='lab', an=(2, 'fade', 300), pt_min=16)
    m.placer(d, ctx['acteur'], 'petit', zones='BCGI' if droite else 'ABGH')


def processus(d, ctx, m, x):
    titre(d, x['titre'])
    et = x['etapes']; n = len(et)
    cw = (1140 - (n - 1) * 24) / n
    d.forme((70, 300, 1140, 3), VOILE, S.RECTANGLE, 'ligne', (0, 'wipe', 300))
    for i, e in enumerate(et):
        e = e if isinstance(e, dict) else {'titre': e}
        cx = 70 + i * (cw + 24); dia = 46 + i * 12
        d.forme(sq(cx + dia / 2, 301, dia), PRINCIPAL if i < n - 1 else FONCE, S.OVAL, f'noeud{i}', (i + 1, 'zoom', 0), obstacle=True)
        d.texte(str(i + 1), sq(cx + dia / 2, 301, dia), 18, FOND, True, AL.CENTER, an=(i + 1, 'zoom', 100), ancre=MSO_ANCHOR.MIDDLE)
        d.texte(e['titre'], (cx, 360, cw, 64), 20, FONCE, True, an=(i + 1, 'rise', 200), pt_min=16)
        if e.get('texte'):
            d.texte(e['texte'], (cx, 432, cw, BAS - 440), 17, GRIS, an=(i + 1, 'fade', 400), pt_min=16)
    m.placer(d, ctx['acteur'], 'petit', zones='BC')


def cycle(d, ctx, m, x):
    titre(d, x['titre'], w=560)
    et = x['etapes']; n = len(et)
    cx, cy, r = 640, 410, 210
    d.forme(sq(cx, cy, 2 * r), None, S.OVAL, 'cycle', (0, 'zoom', 200), ligne=(PRINCIPAL, 2.5))
    for i, e in enumerate(et):
        e = e['titre'] if isinstance(e, dict) else e
        a = -math.pi / 2 + 2 * math.pi * i / n
        x0, y0 = cx + r * math.cos(a), cy + r * math.sin(a)
        d.forme(sq(x0, y0, 56), FONCE, S.OVAL, f'noeud{i}', (i + 1, 'zoom', 0), obstacle=True)
        d.texte(str(i + 1), sq(x0, y0, 56), 18, FOND, True, AL.CENTER, an=(i + 1, 'zoom', 100), ancre=MSO_ANCHOR.MIDDLE)
        gauche = x0 < cx - 5
        lx = x0 - 44 - 330 if gauche else x0 + 44
        dy = -34 * (-math.sin(a)) if abs(math.cos(a)) < .5 else 0  # haut : au-dessus du cercle, bas : dessous
        d.texte(e, (lx, y0 - 28 + dy, 330, 56), 18, FONCE, True, AL.RIGHT if gauche else AL.LEFT, an=(i + 1, 'fade', 250),
                ancre=MSO_ANCHOR.MIDDLE, pt_min=16)
    m.placer(d, ctx['acteur'], None, pos=(cx, cy, 210), halo=True, vivant=True)


def avant_apres(d, ctx, m, x):
    titre(d, x['titre'])
    d.forme((-60, 170, 720, 470), VOILE, S.PARALLELOGRAM, 'avant', (0, 'left', 150), adj=(.2,), obstacle=False)
    d.forme((600, 170, 740, 470), PRINCIPAL, S.PARALLELOGRAM, 'apres', (1, 'right', 0), adj=(.2,), obstacle=False)
    for g, (bx, cle, tc) in enumerate([(110, 'avant', FONCE), (790, 'apres', FOND)]):
        bloc = x[cle]
        d.texte(bloc['titre'], (bx, 205, 380, 60), 34, PRINCIPAL if g == 0 else FONCE, True, an=(g, 'fade', 300), pt_min=24)
        pas = 300 / max(1, len(bloc['points']))
        for i, s in enumerate(bloc['points']):
            d.texte(s, (bx, 290 + i * pas, 380, pas - 10), 18, tc, True, an=(g, 'rise', 500 + i * 220), pt_min=16)
    m.placer(d, ctx['acteur'], 'petit', zones='C')


def question(d, ctx, m, x):
    d.texte(x['texte'], (240, 210, 800, 250), 30, FONCE, True, AL.CENTER, 'titre', (0, 'zoom', 200), MSO_ANCHOR.MIDDLE, pt_min=22)
    haut = d.obstacles[-1][1]
    d.forme((610, haut - 30, 60, 5), PRINCIPAL, S.RECTANGLE, 'accent', (0, 'wipe', 0))
    if x.get('sous_texte'):
        d.texte(x['sous_texte'], (340, 490, 600, 40), 17, PRINCIPAL, True, AL.CENTER, an=(0, 'rise', 900), pt_min=14)
    m.placer(d, ctx['acteur'], 'moyen', zones='ACGI', halo=True, vivant=True)
    m.placer(d, ctx['second'], 'petit', zones='ACGI')


def video(d, ctx, m, x):
    v = ctx['variante'] % 4
    b, rot, ovale, tb, zs = {
        0: ((70, 170, 620, 349), 0, False, (740, 200, 470, 300), 'CI'),            # carte à gauche, texte à droite
        1: (sq(860, 400, 400), 0, True, (70, 200, 560, 300), 'AG'),               # médaillon rond
        2: ((0, 250, 1280, 300), 0, False, (70, 570, 1000, 70), 'C'),             # bande horizontale
        3: ((560, 170, 600, 338), -4, False, (70, 220, 440, 300), 'GH'),          # carte inclinée
    }[v]
    titre(d, x['titre'], w=1000 if v == 2 else 900)
    poster = ctx['poster'](x['video'])
    q = d.s.shapes.add_movie(x['video'], u(b[0]), u(b[1]), u(b[2]), u(b[3]), poster_frame_image=poster, mime_type='video/mp4')
    q.name = '!!video'; q.rotation = rot
    if ovale:
        q.auto_shape_type = S.OVAL
    d.obstacle(b)
    d.video = (q.shape_id, 600000)
    if x.get('texte'):
        d.texte(x['texte'], tb, 18, FONCE, an=(1, 'fade', 0), pt_min=16)
    if x.get('legende'):
        d.texte(x['legende'], (b[0] + (20 if v != 2 else 70), b[1] + b[3] + 10 if v != 2 else 205, 500, 28), 13, GRIS,
                an=(0, 'rise', 600), pt_min=11)
    m.placer(d, ctx['acteur'], 'petit', zones=zs)


# ───────────── fin ─────────────
def conclusion_phrase(d, ctx, m, x):
    d.forme((-310, -590, 1900, 1900), PRINCIPAL, S.OVAL, 'maree', fond=True)
    d.texte(x['phrase'], (190, 170, 900, 330), 38, FOND, True, AL.CENTER, 'titre', (0, 'wipe', 300), MSO_ANCHOR.MIDDLE, pt_min=24)
    d.texte(ctx['mots']['conclusion'], (440, 540, 400, 30), 18, FONCE, True, AL.CENTER, an=(0, 'rise', 1100))
    m.placer(d, ctx['acteur'], 'petit', zones='ACGI')
    m.placer(d, ctx['second'], 'moyen', zones='ACGI')


def conclusion_bilan(d, ctx, m, x):
    mo = ctx['mots']
    titre(d, x.get('titre') or mo['conclusion'])
    for g, (bx, cle, lab) in enumerate([(70, 'bilan', mo['bilan']), (660, 'perspectives', mo['perspectives'])]):
        pts = x.get(cle) or []
        if not pts:
            continue
        d.forme((bx, 175, 520, 6), PRINCIPAL if g == 0 else FONCE, S.RECTANGLE, an=(g + 1, 'wipe', 0), obstacle=True)
        d.texte(lab, (bx, 196, 520, 44), 26, PRINCIPAL if g == 0 else FONCE, True, an=(g + 1, 'left' if g == 0 else 'right', 100))
        pas = (BAS - 260) / len(pts)
        for i, s in enumerate(pts):
            d.texte(s, (bx, 260 + i * pas, 500, pas - 12), 17, FONCE, an=(g + 1, 'rise', 300 + i * 200), pt_min=16)
    m.placer(d, ctx['acteur'], 'petit', zones='BC')


def merci(d, ctx, m, x):
    mo = ctx['mots']
    d.texte(x.get('texte') or mo['merci'], (340, 450, 600, 110), 60, FONCE, True, AL.CENTER, 'titre', (0, 'zoom', 300), pt_min=36)
    d.texte(x.get('sous_texte') or mo['questions'], (340, 580, 600, 40), 22, PRINCIPAL, True, AL.CENTER, 'auteur', (0, 'rise', 900))
    m.placer(d, 'anneau', None, pos=(640, 250, 420), halo=True, vivant=True)
    m.placer(d, 'sphere', None, pos=(640, 250, 170))
    for n, z in (('arc', 'A'), ('cube', 'C'), ('capsule', 'G'), ('galets', 'I')):
        m.placer(d, n, 'petit', zones=z)


# Variantes de « points clés », choisies pour ne pas répéter la précédente
VARIANTES_POINTS = [('mots', mots, lambda it: all(t for t, _ in it)),
                    ('tuiles', tuiles, lambda it: 3 <= len(it) <= 4),
                    ('escalier', escalier, lambda it: True),
                    ('coins', coins, lambda it: len(it) == 4),
                    ('liste', liste, lambda it: True)]
CONTENUS = {'chiffres_cles': chiffres, 'texte_image': texte_image, 'galerie': galerie, 'tableau': tableau,
            'graphique': graphique, 'processus': processus, 'cycle': cycle, 'avant_apres': avant_apres,
            'question': question, 'video': video}
