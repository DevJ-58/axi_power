"""Palette de 3 couleurs et thème PowerPoint.

Les couleurs sont écrites dans le thème du fichier : l'étudiant peut changer
de palette dans PowerPoint (Création > Variantes) sans casser le design.
Les nuances claires (voile, gris) sont des mélanges des 3 couleurs, pas de
nouvelles teintes.
"""
import re
from dataclasses import dataclass

from lxml import etree
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_THEME_COLOR
from pptx.opc.constants import RELATIONSHIP_TYPE as RT

HEX = re.compile(r'^#?[0-9A-Fa-f]{6}$')
A = 'http://schemas.openxmlformats.org/drawingml/2006/main'

# Rôle de chaque couleur dans le thème : on dessine toujours avec ces rôles.
FOND, PRINCIPAL, FONCE, VOILE, GRIS = (MSO_THEME_COLOR.LIGHT_1, MSO_THEME_COLOR.ACCENT_1,
                                      MSO_THEME_COLOR.DARK_2, MSO_THEME_COLOR.LIGHT_2,
                                      MSO_THEME_COLOR.ACCENT_4)


def _rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _hex(c):
    return '%02X%02X%02X' % tuple(int(round(v)) for v in c)


def melange(a, b, t):
    """Mélange deux couleurs hex : t=0 donne a, t=1 donne b."""
    ca, cb = _rgb(a), _rgb(b)
    return _hex([x + (y - x) * t for x, y in zip(ca, cb)])


@dataclass
class Palette:
    fond: str
    principal: str
    fonce: str

    @classmethod
    def depuis(cls, d):
        cles = ['fond', 'principal', 'fonce']
        inconnues = set(d) - set(cles)
        if inconnues:
            raise ValueError(f'Palette : 3 couleurs au maximum (fond, principal, fonce). En trop : {sorted(inconnues)}')
        for k in cles:
            if not HEX.match(d.get(k, '')):
                raise ValueError(f'Palette : couleur « {k} » absente ou invalide (format #RRGGBB)')
        return cls(*(d[k].lstrip('#').upper() for k in cles))

    @property
    def voile(self):
        return melange(self.fond, self.principal, .09)

    @property
    def gris(self):
        return melange(self.fonce, self.fond, .32)

    def rgb(self, nom):
        return RGBColor.from_string(getattr(self, nom))

    def rgb01(self, nom):
        return tuple(v / 255 for v in _rgb(getattr(self, nom)))


def appliquer_theme(prs, pal, police_titres, police_texte):
    """Réécrit les couleurs et polices du thème du masque."""
    part = prs.slide_masters[0].part.part_related_by(RT.THEME)
    root = etree.fromstring(part.blob)
    cs = root.find(f'.//{{{A}}}clrScheme')
    cs.set('name', 'axi_power')
    valeurs = {'dk1': pal.fonce, 'lt1': pal.fond, 'dk2': pal.fonce, 'lt2': pal.voile,
               'accent1': pal.principal, 'accent2': pal.fonce, 'accent3': pal.voile,
               'accent4': pal.gris, 'accent5': pal.principal, 'accent6': pal.fonce,
               'hlink': pal.principal, 'folHlink': pal.fonce}
    for el in cs:
        tag = etree.QName(el).localname
        if tag in valeurs:
            for c in list(el):
                el.remove(c)
            etree.SubElement(el, f'{{{A}}}srgbClr', val=valeurs[tag])
    fs = root.find(f'.//{{{A}}}fontScheme')
    fs.set('name', 'axi_power')
    for tag, nom in (('majorFont', police_titres), ('minorFont', police_texte)):
        latin = fs.find(f'{{{A}}}{tag}/{{{A}}}latin')
        latin.set('typeface', nom)
    part._blob = etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)
