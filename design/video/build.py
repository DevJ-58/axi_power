"""Construit la présentation de la vidéo du site (12 plans, Morph, avance automatique).

Principe : chaque élément porte un nom « !!… » et existe sur toutes les diapos ; quand il ne
joue pas, il est garé hors cadre, du côté le plus proche, pour que Morph le fasse entrer ou
sortir par le bord. Les textes importants ne sont pas dans la vidéo : ils sont posés en HTML
par le site ; chaque plan réserve donc une « zone texte » vide d'objets (écrite dans plans.json).

Prérequis : design/video/rendre.py (images 3D), le mot du logo en PNG et l'exemple rouge rendu
(voir README de ce dossier). Sortie : sortie/video/site.pptx et sortie/video/plans.json.
Usage : .venv/Scripts/python design/video/build.py
"""
import json
import math
import os
import sys

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt

RACINE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, RACINE)
from generateur.animations import timing  # noqa: E402

IMG = os.path.join(RACINE, 'sortie', 'video', 'img')
DIAPOS = os.path.join(RACINE, 'sortie', 'video', 'exemple_rouge')
SORTIE = os.path.join(RACINE, 'sortie', 'video')
W, H = 1280, 720
ROUGE, NOIR, BLANC, GRIS = 'C8121F', '141010', 'FFFFFF', 'D9D0CE'
TITRE, CORPS = 'Impact', 'Segoe UI Semibold'   # polices présentes sur tout Windows


def u(v):
    return Emu(int(round(v * 9525)))


# ───── les éléments, dans l'ordre d'empilement (du fond vers l'avant) ─────
# type : pic (image), rect, pill (forme + texte), txt
ELEMENTS = [
    ('soie', 'pic'), ('voile', 'rect'), ('lueur', 'pic'), ('fantome', 'txt'),
    ('anneau', 'pic'), ('sphere1', 'pic'), ('sphere2', 'pic'), ('sphere3', 'pic'),
    *[(f'd{i}', 'pic') for i in range(6)],
    ('page', 'rect'), ('tete', 'rect'), *[(f'L{i}', 'rect') for i in range(7)], ('tableau', 'rect'), ('scan', 'rect'),
    *[(f'etiq{i}', 'pill') for i in range(3)],
    ('manque', 'rect'), ('apercu', 'pic'), ('filigrane', 'txt'),
    *[(f'pay{i}', 'pill') for i in range(4)],
    ('fichier', 'pill'), ('notes', 'pill'), ('jury', 'pill'),
    ('prix', 'txt'), ('a', 'pic'), ('mot', 'pic'),
]
GENRE = dict(ELEMENTS)


def carre(cx, cy, d):
    return (cx - d / 2, cy - d / 2, d, d)


# ───── la page de mémoire : lignes posées dans le repère de la page ─────
PAGE_W, PAGE_H = 400, 540
LIGNES = [(40, 96, 300), (40, 128, 320), (40, 160, 250), (40, 192, 310), (40, 224, 200), (40, 430, 320), (40, 462, 270)]
TETE = (40, 44, 190, 22)
TABLEAU = (40, 268, 320, 132)


def sur_page(page, rot, rel):
    """Place un rectangle défini dans le repère de la page (400 x 540) sur la diapo, avec la rotation de la page."""
    px, py, pw, ph = page
    k = pw / PAGE_W
    rx, ry, rw, rh = rel
    cx, cy = px + pw / 2, py + ph / 2
    lx, ly = (rx + rw / 2) * k - pw / 2, (ry + rh / 2) * k - ph / 2
    a = math.radians(rot)
    x = cx + lx * math.cos(a) - ly * math.sin(a)
    y = cy + lx * math.sin(a) + ly * math.cos(a)
    return (x - rw * k / 2, y - rh * k / 2, rw * k, rh * k)


def page(etat, boite, rot=0, allumees=(), a=1.0):
    """Ajoute la page et ses lignes à l'état d'un plan."""
    etat['page'] = dict(b=boite, rot=rot, c=BLANC, a=.96 * a)
    etat['tete'] = dict(b=sur_page(boite, rot, TETE), rot=rot, c=ROUGE, a=a)
    for i, (x, y, w) in enumerate(LIGNES):
        etat[f'L{i}'] = dict(b=sur_page(boite, rot, (x, y, w, 12)), rot=rot, c=ROUGE if i in allumees else GRIS, a=a)
    etat['tableau'] = dict(b=sur_page(boite, rot, TABLEAU), rot=rot, c=ROUGE if 'tableau' in allumees else 'EFE8E6', a=a)


def fond(etat, clair=False, voile=.38, pan=0):
    etat['soie'] = dict(b=(-pan, -90, 2400, 900), img='soie_claire.jpg' if clair else 'soie_rouge.jpg')
    etat['voile'] = dict(b=(-20, -20, 1320, 760), c='F4F0EE' if clair else '0C0305', a=voile)


# ───── les 12 plans ─────
# Chaque plan : état des éléments, zone texte HTML (x, y, l, h, alignement), texte, durée de transition.
PLANS = []


def plan(nom, etat, texte='', zone=None, align='left', trans=1200, tenue=1400, clair=False):
    PLANS.append(dict(nom=nom, etat=etat, texte=texte, zone=zone, align=align, trans=trans, tenue=tenue, clair=clair))


# 1. Graine : le noir, une lueur minuscule
e = {}
fond(e, voile=.97)
e['lueur'] = dict(b=carre(640, 360, 220), img='lueur_rouge.png')
e['a'] = dict(b=carre(640, 360, 16), img='a_face.png')
plan('graine', e, trans=0, tenue=900)

# 2. Le logo se déploie dans la soie
e = {}
fond(e, pan=0)
e['lueur'] = dict(b=carre(640, 300, 1000), img='lueur_rouge.png')
e['anneau'] = dict(b=carre(640, 300, 760), img='anneau_fin.png', rot=-12)
e['a'] = dict(b=carre(640, 290, 380), img='a_face.png')
e['mot'] = dict(b=(410, 520, 460, 107), img='mot_blanc.png')
e['sphere1'] = dict(b=carre(1150, 110, 70), img='sphere.png')
e['sphere2'] = dict(b=carre(150, 620, 46), img='sphere.png')
plan('logo', e, trans=1800, tenue=1600)

# 3. Le document : une page de mémoire flotte, le « a » tourne autour
e = {}
fond(e, pan=260)
page(e, (760, 100, 380, 513), rot=-6)
e['lueur'] = dict(b=carre(950, 360, 900), img='lueur_rouge.png')
e['a'] = dict(b=carre(1170, 120, 230), img='a_trois_quarts.png', rot=8)
e['anneau'] = dict(b=carre(880, 650, 330), img='anneau.png', rot=20)
e['sphere1'] = dict(b=carre(640, 90, 60), img='sphere.png')
e['sphere2'] = dict(b=carre(100, 640, 90), img='sphere.png')
e['fantome'] = dict(b=(60, 470, 700, 260), t='PDF', taille=200, a=.07)
plan('document', e, 'Ton mémoire devient ta soutenance.', (70, 200, 560, 240), bouton=None) if False else \
    plan('document', e, 'Ton mémoire devient ta soutenance.', (70, 200, 560, 260))

# 4. La lecture : plan très rapproché, une ligne rouge parcourt la page
e = {}
fond(e, pan=520)
page(e, (540, -260, 1000, 1350), rot=0, allumees=(0, 1, 'tableau'))
e['scan'] = dict(b=(560, 175, 960, 6), c=ROUGE)
e['lueur'] = dict(b=carre(300, 600, 700), img='lueur_rouge.png')
e['a'] = dict(b=carre(150, 600, 190), img='a_couche.png', rot=-10)
e['sphere1'] = dict(b=carre(470, 80, 40), img='sphere.png')
plan('lecture', e, 'On lit chaque titre, chaque tableau, chaque chiffre.', (70, 170, 420, 300))

# 5. Les sources : chaque bloc garde sa page
e = {}
fond(e, pan=760)
page(e, (150, 95, 380, 513), rot=4, allumees=(1, 'tableau', 5))
e['lueur'] = dict(b=carre(400, 360, 900), img='lueur_rouge.png')
for i, (y, t) in enumerate([(150, 'p. 4'), (300, 'p. 12'), (460, 'p. 27')]):
    e[f'etiq{i}'] = dict(b=(600 + i * 40, y, 150, 52), t=t, c=ROUGE, tc=BLANC)
e['a'] = dict(b=carre(1120, 150, 240), img='a_profil.png', rot=-6)
e['anneau'] = dict(b=carre(110, 650, 220), img='anneau.png', rot=140)
e['sphere2'] = dict(b=carre(560, 650, 60), img='sphere.png')
plan('sources', e, 'Chaque idée garde sa page source.', (870, 420, 360, 220))

# 6. Le dépli : la page s'ouvre en six diapositives dispersées dans l'espace
e = {}
fond(e, pan=1000)
page(e, (636, 355, 8, 11), rot=0, a=0)  # la page se réduit et s'efface
DISP = [((60, 50, 380, 214), -7), ((520, 30, 300, 169), 4), ((900, 100, 330, 186), -3),
        ((70, 470, 330, 186), 5), ((510, 530, 290, 163), -4), ((880, 440, 360, 203), 6)]
for i, (b, r) in enumerate(DISP):
    e[f'd{i}'] = dict(b=b, rot=r, img=f'd{i}')
e['lueur'] = dict(b=carre(640, 360, 1100), img='lueur_rouge.png')
e['a'] = dict(b=carre(1215, 330, 150), img='a_trois_quarts.png', rot=-20)
e['sphere1'] = dict(b=carre(455, 238, 36), img='sphere.png')
e['sphere3'] = dict(b=carre(830, 470, 44), img='sphere.png')
plan('depli', e, 'Ton document se déplie en diapositives.', (400, 270, 480, 170), 'center', trans=1800, tenue=1600)

# 7. Le plan : les diapos s'alignent, une case manque
e = {}
fond(e, pan=1110)
x0, y0, dw, dh, gap = 960, 22, 190, 107, 10
for i in range(6):
    j = i if i < 3 else i + 1
    e[f'd{i}'] = dict(b=(x0, y0 + j * (dh + gap), dw, dh), rot=0, img=f'd{i}')
e['manque'] = dict(b=(x0, y0 + 3 * (dh + gap), dw, dh), c=ROUGE, a=.0, trait=ROUGE)
e['lueur'] = dict(b=carre(1050, 380, 700), img='lueur_rouge.png')
e['a'] = dict(b=carre(760, 610, 200), img='a_face.png', rot=12)
e['anneau'] = dict(b=carre(150, 640, 240), img='anneau.png', rot=60)
e['fantome'] = dict(b=(40, -40, 900, 300), t='PLAN', taille=230, a=.06)
plan('plan', e, 'Tu vérifies le plan. Rien n’est inventé.', (70, 220, 560, 240))

# 8. Rupture vers le clair : l'aperçu avant de payer
e = {}
fond(e, clair=True, voile=.12, pan=300)
e['lueur'] = dict(b=carre(830, 360, 1000), img='lueur_claire.png')
e['apercu'] = dict(b=(440, 150, 760, 428), rot=-3, img='apercu')
e['filigrane'] = dict(b=(470, 300, 700, 130), t='APERÇU', taille=96, a=.35, rot=-14, c=ROUGE)
e['sphere1'] = dict(b=carre(1170, 110, 170), img='sphere.png')
e['sphere2'] = dict(b=carre(470, 640, 110), img='sphere.png')
e['sphere3'] = dict(b=carre(1200, 640, 80), img='sphere.png')
e['a'] = dict(b=carre(160, 120, 190), img='a_couche.png', rot=-8)
plan('apercu', e, 'Tu vois l’aperçu avant de payer.', (70, 280, 330, 260), trans=1800, tenue=1600, clair=True)

# 9. Paiement : quatre pastilles en orbite autour du « a »
e = {}
fond(e, clair=True, voile=.12, pan=600)
e['lueur'] = dict(b=carre(840, 370, 900), img='lueur_claire.png')
e['anneau'] = dict(b=carre(840, 370, 640), img='anneau_fin.png', rot=-10)
e['a'] = dict(b=carre(840, 360, 250), img='a_face.png', rot=-4)
for i, (x, y, t) in enumerate([(530, 170, 'Wave'), (980, 120, 'Orange Money'), (1040, 520, 'MTN MoMo'), (560, 560, 'Carte')]):
    e[f'pay{i}'] = dict(b=(x, y, 210, 58), t=t, c=BLANC, tc=NOIR, a=.92, trait=ROUGE)
e['sphere3'] = dict(b=carre(1220, 300, 60), img='sphere.png')
plan('paiement', e, 'Tu paies quand tu es convaincu.', (70, 270, 400, 220), clair=True)

# 10. Livraison : le fichier tombe, notes et questions du jury s'empilent
e = {}
fond(e, clair=True, voile=.12, pan=900)
e['lueur'] = dict(b=carre(900, 380, 900), img='lueur_claire.png')
e['fichier'] = dict(b=(700, 100, 250, 300), rot=-6, t='PPTX', c=ROUGE, tc=BLANC, taille=54, titre=True)
e['notes'] = dict(b=(880, 380, 300, 110), rot=4, t='Notes de l’orateur', c=BLANC, tc=NOIR, trait=ROUGE)
e['jury'] = dict(b=(800, 525, 340, 110), rot=-2, t='Questions du jury', c=NOIR, tc=BLANC)
e['a'] = dict(b=carre(1180, 110, 170), img='a_trois_quarts.png', rot=10)
e['sphere1'] = dict(b=carre(640, 640, 90), img='sphere.png')
e['sphere2'] = dict(b=carre(1220, 640, 60), img='sphere.png')
plan('livraison', e, 'PowerPoint modifiable, notes, questions du jury.', (70, 250, 500, 240), clair=True)

# 11. Le prix
e = {}
fond(e, clair=True, voile=.12, pan=1110)
e['lueur'] = dict(b=carre(1060, 380, 800), img='lueur_claire.png')
e['prix'] = dict(b=(70, 250, 820, 260), t='3 000 F', taille=190, c=ROUGE)
e['anneau'] = dict(b=carre(1090, 370, 470), img='anneau.png', rot=-30)
e['a'] = dict(b=carre(1090, 370, 190), img='a_face.png', rot=6)
e['sphere3'] = dict(b=carre(600, 100, 60), img='sphere.png')
plan('prix', e, 'À partir de', (70, 170, 500, 70), clair=True)

# 12. Retour au noir : le « a » reprend sa pose du début
e = {}
fond(e, pan=0)
e['lueur'] = dict(b=carre(640, 290, 1000), img='lueur_rouge.png')
e['anneau'] = dict(b=carre(640, 290, 760), img='anneau_fin.png', rot=-12)
e['a'] = dict(b=carre(640, 270, 340), img='a_face.png')
e['mot'] = dict(b=(440, 470, 400, 93), img='mot_blanc.png')
e['sphere1'] = dict(b=carre(1150, 110, 70), img='sphere.png')
e['sphere2'] = dict(b=carre(150, 620, 46), img='sphere.png')
plan('retour', e, '', (440, 600, 400, 70), 'center', trans=1800, tenue=1800)


# ───── garage hors cadre ─────
def garer(b):
    """Pousse une boîte hors cadre par le bord le plus proche."""
    x, y, w, h = b
    cx, cy = x + w / 2, y + h / 2
    d = {'g': cx, 'd': W - cx, 'h': cy, 'b': H - cy}
    bord = min(d, key=d.get)
    if bord == 'g':
        return (-w - 60, y, w, h)
    if bord == 'd':
        return (W + 60, y, w, h)
    if bord == 'h':
        return (x, -h - 60, w, h)
    return (x, H + 60, w, h)


def completer():
    """Donne à chaque élément absent d'un plan une position garée, près de sa dernière (ou prochaine) apparition."""
    for nom, _ in ELEMENTS:
        presents = [i for i, p in enumerate(PLANS) if nom in p['etat']]
        if not presents:
            continue
        for i, p in enumerate(PLANS):
            if nom in p['etat']:
                continue
            avant = [j for j in presents if j < i]
            j = avant[-1] if avant else presents[0]
            ref = dict(PLANS[j]['etat'][nom])
            ref['b'] = garer(ref['b'])
            ref['gare'] = True
            p['etat'][nom] = ref


# ───── écriture PowerPoint ─────
def alpha(remplissage, a):
    """Transparence : la balise alpha va dans la couleur (srgbClr), pas dans le remplissage."""
    etree.SubElement(remplissage[0], qn('a:alpha')).set('val', str(int(a * 100000)))


def remplir(sh, c, a=1.0):
    sh.fill.solid()
    sh.fill.fore_color.rgb = RGBColor.from_string(c)
    if a < 1:
        alpha(sh._element.spPr.find(qn('a:solidFill')), a)


def image_de(st, nom):
    f = st.get('img')
    if f in ('apercu',) or (f and f.startswith('d') and f[1:].isdigit()):
        n = {'d0': 3, 'd1': 5, 'd2': 6, 'd3': 13, 'd4': 18, 'd5': 24, 'apercu': 14}[f]
        return os.path.join(DIAPOS, f'diapo_{n:02d}.png')
    return os.path.join(IMG, f)


def poser(s, nom, st, clair):
    genre = GENRE[nom]
    x, y, w, h = st['b']
    if genre == 'pic':
        sh = s.shapes.add_picture(image_de(st, nom), u(x), u(y), u(w), u(h))
    elif genre == 'txt':
        sh = s.shapes.add_textbox(u(x), u(y), u(w), u(h))
        f = sh.text_frame
        f.word_wrap = False
        f.vertical_anchor = MSO_ANCHOR.MIDDLE
        f.margin_left = f.margin_right = f.margin_top = f.margin_bottom = 0
        p = f.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT
        r = p.add_run()
        r.text = st['t']
        r.font.size = Pt(st['taille'] * .75)
        r.font.name = TITRE
        r.font.color.rgb = RGBColor.from_string(st.get('c', NOIR if clair else BLANC))
        if st.get('a', 1) < 1:
            alpha(r._r.get_or_add_rPr().find(qn('a:solidFill')), st['a'])
    else:
        forme = MSO_SHAPE.ROUNDED_RECTANGLE
        sh = s.shapes.add_shape(forme, u(x), u(y), u(w), u(h))
        sh.adjustments[0] = .5 if genre == 'pill' and nom.startswith(('etiq', 'pay')) else min(.5, 9 / max(1, min(w, h)))
        if nom.startswith('L') or nom in ('scan', 'tete'):
            sh.adjustments[0] = .5
        remplir(sh, st.get('c', BLANC), st.get('a', 1))
        if st.get('trait'):
            sh.line.color.rgb = RGBColor.from_string(st['trait'])
            sh.line.width = Pt(2.25 if nom == 'manque' else 1.5)
            if nom == 'manque':
                sh.line.dash_style = 4  # tirets
        else:
            sh.line.fill.background()
        sh.shadow.inherit = False
        if genre == 'pill':
            f = sh.text_frame
            f.margin_left = f.margin_right = u(10)
            f.vertical_anchor = MSO_ANCHOR.MIDDLE
            f.word_wrap = False
            p = f.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            r = p.add_run()
            r.text = st['t']
            r.font.size = Pt(st.get('taille', 22) * .75)
            r.font.name = TITRE if st.get('titre') else CORPS
            r.font.color.rgb = RGBColor.from_string(st.get('tc', NOIR))
    sh.name = '!!' + nom
    sh.rotation = st.get('rot', 0) % 360
    return sh


P_NS = 'http://schemas.openxmlformats.org/presentationml/2006/main'


def transition(slide, dur, avance):
    racine = slide._element
    ancre = racine.find(qn('p:clrMapOvr'))
    if ancre is None:
        ancre = racine.find(qn('p:cSld'))
    if dur == 0:
        ancre.addnext(etree.fromstring(f'<p:transition xmlns:p="{P_NS}" advTm="{avance}"/>'))
        return
    xml = ('<mc:AlternateContent xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
           f'xmlns:p="{P_NS}">'
           '<mc:Choice xmlns:p159="http://schemas.microsoft.com/office/powerpoint/2015/09/main" Requires="p159">'
           f'<p:transition xmlns:p14="http://schemas.microsoft.com/office/powerpoint/2010/main" spd="slow" p14:dur="{dur}" advTm="{avance}">'
           '<p159:morph option="byObject"/></p:transition></mc:Choice>'
           f'<mc:Fallback><p:transition spd="slow" advTm="{avance}"><p:fade/></p:transition></mc:Fallback></mc:AlternateContent>')
    ancre.addnext(etree.fromstring(xml))


# effets d'entrée pour les éléments qui apparaissent sans venir d'un plan précédent
EFFETS = {'etiq': 'rise', 'pay': 'rise', 'fichier': 'up', 'notes': 'wipe', 'jury': 'wipe', 'scan': 'wipe',
          'filigrane': 'fade', 'manque': 'fade', 'prix': 'up', 'fantome': 'fade', 'mot': 'rise'}


def construire():
    completer()
    prs = Presentation()
    prs.slide_width, prs.slide_height = u(W), u(H)
    t, minutage = 0.0, []
    for k, pl in enumerate(PLANS):
        s = prs.slides.add_slide(prs.slide_layouts[6])
        s.background.fill.solid()
        s.background.fill.fore_color.rgb = RGBColor.from_string('F4F0EE' if pl['clair'] else '0C0305')
        ids = {}
        for nom, _ in ELEMENTS:
            st = pl['etat'].get(nom)
            if st is not None:
                ids[nom] = poser(s, nom, st, pl['clair'])
        # animations natives : entrée des éléments qui apparaissent ici, flottement du « a »
        groupe, delai = [], 300
        for nom, sh in ids.items():
            st = pl['etat'][nom]
            if st.get('gare') or k == 0:
                continue
            prec = PLANS[k - 1]['etat'].get(nom)
            if prec is not None and not prec.get('gare'):
                continue
            eff = next((v for c, v in EFFETS.items() if nom.startswith(c)), None)
            if eff:
                groupe.append((sh.shape_id, 'text' if GENRE[nom] in ('txt', 'pill') else 'shape', eff, delai))
                delai += 160
        # pas de flottement en boucle : PowerPoint attendrait la fin de chaque boucle avant d'avancer
        if groupe:
            timing(s, [groupe])
        transition(s, pl['trans'], pl['tenue'])
        debut = t + pl['trans'] / 1000
        fin = debut + pl['tenue'] / 1000
        minutage.append(dict(n=k + 1, nom=pl['nom'], debut=round(t, 3), visible=round(debut, 3), fin=round(fin, 3),
                             texte=pl['texte'], zone=pl['zone'], align=pl['align'], clair=pl['clair']))
        t = fin
    os.makedirs(SORTIE, exist_ok=True)
    prs.save(os.path.join(SORTIE, 'site.pptx'))
    json.dump(dict(duree=round(t, 3), largeur=W, hauteur=H, plans=minutage),
              open(os.path.join(SORTIE, 'plans.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'{len(PLANS)} plans, {t:.1f} s -> sortie/video/site.pptx')


if __name__ == '__main__':
    construire()
