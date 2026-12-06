"""Transitions : Morph par défaut, autres familles choisies selon le sens.

Solution pour les PowerPoint sans Morph (2013, 2016 hors abonnement,
LibreOffice, Google Slides) : chaque transition est écrite dans un bloc
« AlternateContent ». Un logiciel qui connaît Morph le joue ; les autres
lisent le bloc de repli. Le repli n'est pas un simple fondu partout : on
choisit une transition classique (Pousser, Couvrir, Balayer...) proche du
mouvement prévu, connue de toutes les versions depuis PowerPoint 2007.
"""
from lxml import etree
from pptx.oxml.ns import qn

P = 'http://schemas.openxmlformats.org/presentationml/2006/main'
P14 = 'http://schemas.microsoft.com/office/powerpoint/2010/main'
P159 = 'http://schemas.microsoft.com/office/powerpoint/2015/09/main'
NS = f'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" xmlns:p="{P}"'

# famille : (exigence, corps, repli 2007)
FAMILLES = {
    'morph': ('p159', '<p159:morph option="byObject"/>', '<p:fade/>'),
    'circle': (None, '<p:circle/>', None),
    'diamond': (None, '<p:diamond/>', None),
    'wheel': (None, '<p:wheel spokes="1"/>', None),
    'split': (None, '<p:split orient="vert" dir="out"/>', None),
    'push_u': (None, '<p:push dir="u"/>', None),
    'cover': (None, '<p:cover dir="l"/>', None),
    'ripple': ('p14', '<p14:ripple/>', '<p:circle/>'),
    'doors': ('p14', '<p14:doors dir="vert"/>', '<p:split orient="vert" dir="out"/>'),
    'window': ('p14', '<p14:window dir="vert"/>', '<p:split orient="vert" dir="in"/>'),
    'flythrough': ('p14', '<p14:flythrough/>', '<p:zoom/>'),
    'prism': ('p14', '<p14:prism/>', '<p:push dir="l"/>'),
    'vortex': ('p14', '<p14:vortex dir="r"/>', '<p:wheel spokes="4"/>'),
}
INTERCALAIRES = ['ripple', 'doors', 'flythrough', 'vortex', 'prism', 'window']
PAR_TYPE = {'cycle': 'wheel', 'avant_apres': 'split', 'chiffres_cles': 'cover', 'sommaire': 'circle',
            'conclusion': 'diamond', 'question': 'push_u', 'galerie': 'window', 'tableau': 'prism'}


def planifier(roles):
    """roles : liste de (role, type). Renvoie [(famille ou None, durée ms)]."""
    res, prec_non_morph, k_inter = [], None, 0
    for i, (role, typ) in enumerate(roles):
        if i == 0:
            res.append((None, 0)); continue
        if role == 'intercalaire':
            fam = INTERCALAIRES[k_inter % len(INTERCALAIRES)]; k_inter += 1
            dur = 1800
        else:
            fam = PAR_TYPE.get(typ, 'morph')
            dur = 1500 if fam == 'morph' else 1200
        # Jamais deux fois la même famille de suite (hors Morph)
        if fam != 'morph' and res and res[-1][0] == fam:
            fam, dur = 'morph', 1500
        res.append((fam, dur))
    return res


def xml_transition(fam, dur, avance_auto=None):
    if fam is None:
        return f'<p:transition xmlns:p="{P}" advTm="{avance_auto or 600}"/>'
    req, corps, repli = FAMILLES[fam]
    if req is None:  # transition classique : la durée précise (p14:dur) passe aussi par un bloc à repli
        req, repli = 'p14', corps
    ns = P159 if req == 'p159' else P14
    return (f'<mc:AlternateContent {NS}><mc:Choice xmlns:{req}="{ns}" Requires="{req}">'
            f'<p:transition xmlns:p14="{P14}" spd="slow" p14:dur="{dur}">{corps}</p:transition></mc:Choice>'
            f'<mc:Fallback><p:transition spd="slow">{repli}</p:transition></mc:Fallback></mc:AlternateContent>')


def appliquer(slide, fam, dur, avance_auto=None):
    root = slide._element
    for el in list(root):
        if el.tag in (qn('p:transition'),) or el.tag.endswith('}AlternateContent'):
            root.remove(el)
    root.find(qn('p:clrMapOvr')).addnext(etree.fromstring(xml_transition(fam, dur, avance_auto)))
