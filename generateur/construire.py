"""JSON de soutenance -> fichier .pptx.

Usage : python -m generateur.construire exemples/soutenance_exemple.json sortie/exemple.pptx
"""
import hashlib
import json
import os
import subprocess
import sys

from pptx import Presentation

from . import animations, mises_en_page as MP, transitions
from .objets3d import preparer
from .palette import Palette, appliquer_theme
from .scene import Diapo, Metteur, u
from .texte import RACINE, TexteTropLong, polices_trouvees

ACTEURS = ['cube', 'capsule', 'arc', 'galets', 'sphere', 'anneau']
LIMITES = {'chiffres_cles': ('valeurs', 2, 4), 'galerie': ('images', 2, 4), 'processus': ('etapes', 3, 5),
           'cycle': ('etapes', 3, 5)}


class ErreurSoutenance(ValueError):
    pass


class TexteTropLongPlan(ErreurSoutenance):
    """Un texte ne tient pas, même coupé : ident nomme l'élément du plan (id de diapo, « partie:k »,
    « conclusion », « couverture », « sommaire »), ou None pour une diapo sans élément modifiable."""

    def __init__(self, ident, message):
        super().__init__(message)
        self.ident, self.message = ident, message


# ───────────── lecture et contrôle du JSON ─────────────
def charger(chemin):
    with open(chemin, encoding='utf-8') as f:
        data = json.load(f)
    base = os.path.dirname(os.path.abspath(chemin))
    erreurs = []
    me = data.get('meta') or {}
    if not me.get('titre'):
        erreurs.append('meta.titre est obligatoire')
    if data.get('langue', 'fr') not in MP.MOTS:
        erreurs.append('langue : « fr » ou « en »')
    parts = data.get('parties') or []
    if not 1 <= len(parts) <= 7:
        erreurs.append('il faut entre 1 et 7 parties')

    def fichier(rel, ou):
        p = rel if os.path.isabs(rel) else os.path.join(base, rel)
        if not os.path.isfile(p):
            erreurs.append(f'{ou} : fichier introuvable « {rel} »')
        return p

    if me.get('logo'):
        me['logo'] = fichier(me['logo'], 'meta.logo')
    for k, p in enumerate(parts):
        if not p.get('titre'):
            erreurs.append(f'partie {k + 1} : titre manquant')
        for j, x in enumerate(p.get('diapos') or []):
            ou = f'partie {k + 1}, diapo {j + 1}'
            t = x.get('type')
            if t != 'points_cles' and t not in MP.CONTENUS:
                erreurs.append(f'{ou} : type inconnu « {t} »'); continue
            if t != 'question' and not x.get('titre'):
                erreurs.append(f'{ou} : titre manquant')
            if t in LIMITES:
                cle, lo, hi = LIMITES[t]
                if not lo <= len(x.get(cle) or []) <= hi:
                    erreurs.append(f'{ou} : {cle} doit contenir de {lo} à {hi} éléments')
            if t == 'points_cles' and len(x.get('puces') or []) < 2:
                erreurs.append(f'{ou} : au moins 2 puces')
            if t == 'texte_image' and x.get('image'):
                x['image'] = fichier(x['image'], ou)
            if t == 'galerie':
                for im in x.get('images', []):
                    im['image'] = fichier(im['image'], ou)
            if t == 'video':
                x['video'] = fichier(x['video'], ou)
            if t == 'graphique' and len(x.get('categories', [])) != len(x.get('valeurs', [])):
                erreurs.append(f'{ou} : autant de catégories que de valeurs')
            if t == 'tableau' and (not x.get('lignes') or len({len(r) for r in x['lignes']}) != 1):
                erreurs.append(f'{ou} : lignes du tableau de même longueur')
    try:
        data['_palette'] = Palette.depuis(data.get('palette') or {'fond': '#FFFFFF', 'principal': '#0A9D52', 'fonce': '#06331D'})
    except ValueError as e:
        erreurs.append(str(e))
    if erreurs:
        raise ErreurSoutenance('JSON invalide :\n- ' + '\n- '.join(erreurs))
    return data


# ───────────── plan des diapos ─────────────
def planifier(data, a_couper=frozenset(), version=0):
    """Liste ordonnée des diapos. a_couper : index de diapos « points clés » trop longues à scinder.
    version : 0 pour le rendu de base ; 1, 2… décalent les variantes de mise en page (même texte).
    Trame courte (data['trame'] == 'courte') : ni ouverture, ni intercalaire, conclusion en 1 diapo."""
    courte = data.get('trame') == 'courte'
    fixes = data.get('notes_fixes') or {}
    intercalaires = fixes.get('intercalaires') or []
    plan = [] if courte else [dict(role='ouverture', typ='graine', fn=MP.graine),
                              dict(role='ouverture', typ='deploiement', fn=MP.deploiement)]
    plan += [dict(role='couverture', typ='couverture', fn=MP.couverture, ident='couverture',
                  notes_fixe=fixes.get('couverture') or ''),
             dict(role='plan', typ='sommaire', fn=MP.sommaire, ident='sommaire', notes_fixe=fixes.get('sommaire') or '')]
    noms = [w[0] for w in MP.VARIANTES_POINTS]
    r = version % len(noms)
    ordre = noms[r:] + noms[:r]  # chaque version préfère d'autres mises en page de points clés
    usage, prec, compte = {}, None, {}
    for k, p in enumerate(data['parties']):
        if not courte:
            plan.append(dict(role='intercalaire', typ='intercalaire', partie=k, v=k, ident=f'partie:{k}',
                             notes_fixe=intercalaires[k] if k < len(intercalaires) else ''))
        for x in p.get('diapos') or []:
            morceaux = [x]
            if x['type'] == 'points_cles':
                it = x['puces']
                n_max = 4 if len(it) > 5 else 5
                if len(it) > 5 or (len(plan) in a_couper and len(it) >= 2):
                    tr = max(1, min(n_max, (len(it) + 1) // 2))
                    blocs = [it[i:i + tr] for i in range(0, len(it), tr)]
                    morceaux = [dict(x, puces=b, titre=x['titre'] + (f' ({i + 1}/{len(blocs)})')) for i, b in enumerate(blocs)]
            for mx in morceaux:
                e = dict(role='contenu', typ=mx['type'], partie=k, data=mx, ident=mx.get('id'))
                if mx['type'] == 'points_cles':
                    items = MP.puces(mx['puces'])
                    ok = [(n, f) for n, f, c in MP.VARIANTES_POINTS if c(items) and n != prec]
                    n, f = min(ok, key=lambda v: (usage.get(v[0], 0), ordre.index(v[0])))
                    usage[n] = usage.get(n, 0) + 1; prec = n
                    e.update(fn=f, mise=n)
                n_type = compte.get(mx['type'], 0); compte[mx['type']] = n_type + 1
                e['variante'] = n_type + version
                if mx['type'] != 'points_cles':
                    nv = {'chiffres_cles': 2, 'texte_image': 2, 'video': 4, 'graphique': 2}.get(mx['type'], 1)
                    mise = mx['type'] + (f"_{mx.get('forme', '')}" if mx['type'] == 'graphique' else '') + \
                        (f"_{e['variante'] % nv}" if nv > 1 else '')
                    e.update(fn=MP.CONTENUS[mx['type']], mise=mise)
                    prec = mise
                plan.append(e)
    c = data.get('conclusion') or {}
    if c.get('phrase'):
        plan.append(dict(role='conclusion', typ='conclusion', fn=MP.conclusion_phrase, data=c, ident='conclusion'))
    if (c.get('bilan') or c.get('perspectives')) and not (courte and c.get('phrase')):
        plan.append(dict(role='conclusion', typ='bilan', fn=MP.conclusion_bilan, data=c, ident='conclusion'))
    plan.append(dict(role='merci', typ='merci', fn=MP.merci, data=data.get('merci') or {}))
    return plan


def _poster(video):
    """Première image de la vidéo (via ffmpeg) pour l'affiche."""
    cle = hashlib.sha1(os.path.abspath(video).encode()).hexdigest()[:10]
    d = os.path.join(RACINE, 'cache', 'affiches'); os.makedirs(d, exist_ok=True)
    out = os.path.join(d, cle + '.png')
    if not os.path.exists(out):
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', '0.3', '-i', video, '-frames:v', '1', out], check=True)
    return out


CLAIR_INTERCALAIRE = {0: (True, False, True), 1: (False, True, False), 2: (True, True, True),
                      3: (False, False, False), 4: (False, False, False), 5: (False, False, False)}


def _chrome(d, chapitre, total, clair):
    from pptx.enum.shapes import MSO_SHAPE as S
    from pptx.enum.text import PP_ALIGN as AL
    from .palette import FOND, FONCE, PRINCIPAL, VOILE
    cc, cf, cb = clair
    if chapitre:
        d.texte(chapitre.upper(), (70, 674, 760, 20), 11, FOND if cc else PRINCIPAL, True, nom='chapitre', pt_min=9)
    d.texte(f'{d.n:02d}', (1130, 666, 80, 28), 14, FOND if cf else FONCE, True, AL.RIGHT, 'folio')
    d.forme((70, 706, 1140, 3), VOILE, S.RECTANGLE, 'piste')
    d.forme((70, 706, max(8, 1140 * d.n / total), 3), FOND if cb else PRINCIPAL, S.RECTANGLE, 'progres')


def _construire_une_fois(data, plan, sortie, version=0):
    pal = data['_palette']
    pol = data.get('polices') or {}
    polices = (pol.get('titres', 'Syne'), pol.get('texte', 'Manrope'))
    prs = Presentation(); prs.slide_width, prs.slide_height = u(1280), u(720)
    appliquer_theme(prs, pal, *polices)
    deck = type('Deck', (), {})(); deck.prs = prs; deck.polices = polices
    m = Metteur(preparer(pal), graine=7 + version)  # autre version : objets 3D placés autrement
    langue = data.get('langue', 'fr')
    base = dict(meta=data['meta'], mots=MP.MOTS[langue], parties=data['parties'], poster=_poster)
    total, diapos = len(plan), []
    for i, e in enumerate(plan):
        d = Diapo(deck, e['role'], e['typ'], e.get('partie'))
        d.mise = e.get('mise', e['typ'])
        k = e.get('partie')
        if e['role'] in ('ouverture', 'couverture', 'plan', 'merci'):
            act, sec = 'anneau', 'sphere'
        elif e['role'] == 'conclusion':
            act, sec = 'sphere', 'arc'
        else:
            act, sec = ACTEURS[k % 6], ACTEURS[(k + 1) % 6]
        ctx = dict(base, acteur=act, second=sec, variante=e.get('variante', 0))
        try:
            if e['role'] not in ('ouverture',):  # repères d'abord : les objets 3D les évitent
                chap = data['parties'][k]['titre'] if k is not None else (MP.MOTS[langue]['conclusion'] if e['role'] == 'conclusion' else '')
                clair = CLAIR_INTERCALAIRE[e['v'] % 6] if e['role'] == 'intercalaire' else \
                    ((True, True, True) if e['typ'] == 'conclusion' else (False, False, False))
                _chrome(d, chap, total, clair)
            if e['role'] == 'intercalaire':
                MP.intercalaire(d, ctx, m, k, e['v'])
            elif 'data' in e:
                e['fn'](d, ctx, m, e['data'])
            else:
                e['fn'](d, ctx, m)
            if e['role'] == 'contenu' and i % 2 == 0:
                # objet d'appoint : celui qui a visité le moins de zones, pour couvrir tout l'espace
                libres = [n for n in ACTEURS if n not in d.acteurs]
                if libres:
                    n = min(libres, key=lambda a: len(m.etat.get(a, {}).get('vues', ())))
                    m.placer(d, n, 'graine' if i % 4 == 0 else 'petit')
        except TexteTropLong as ex:
            ex.index = i
            raise
        m.finir(d)
        notes = [str(e.get('data', {}).get('notes', ''))] if e.get('data', {}).get('notes') else []
        if e.get('notes_fixe'):
            notes.append(str(e['notes_fixe']))
        src = e.get('data', {}).get('source')
        if src:
            notes.append(f"{MP.MOTS[langue]['source']} : {src}")
        if notes:
            d.s.notes_slide.notes_text_frame.text = '\n'.join(notes)
        diapos.append(d)
    trans = transitions.planifier([(d.role, d.typ) for d in diapos])
    for d, (fam, dur) in zip(diapos, trans):
        transitions.appliquer(d.s, fam, dur)
        d.transition = fam
        g = {}
        for n, sid, kind, eff, dl in d.an:
            g.setdefault(n, []).append((sid, kind, eff, dl))
        if d.n > 1 and (g or d.flotte or d.video):
            animations.timing(d.s, [g.get(0, [])] + [g[n] for n in sorted(g) if n], None, d.flotte, d.video)
    os.makedirs(os.path.dirname(os.path.abspath(sortie)), exist_ok=True)
    prs.save(sortie)
    return diapos, m, polices


def construire(chemin_json, sortie, version=0):
    data = charger(chemin_json)
    a_couper = set()
    for _ in range(12):
        plan = planifier(data, frozenset(a_couper), version)
        try:
            diapos, m, polices = _construire_une_fois(data, plan, sortie, version)
            break
        except TexteTropLong as ex:
            i = getattr(ex, 'index', None)
            e = plan[i] if i is not None else None
            if e and e['typ'] == 'points_cles' and len(e['data']['puces']) >= 2 and i not in a_couper:
                a_couper.add(i); continue
            ou = f"diapo {i + 1} ({e['typ']})" if e else 'diapo inconnue'
            raise TexteTropLongPlan(e.get('ident') if e else None,
                                    f'{ou} : {ex}. Raccourcir ce texte dans le plan.') from None
    else:
        raise ErreurSoutenance('Impossible de répartir les textes trop longs.')
    from .controle import rapport
    return rapport(diapos, m, polices)


if __name__ == '__main__':
    if len(sys.argv) != 3:
        print(__doc__); sys.exit(1)
    try:
        r = construire(sys.argv[1], sys.argv[2])
    except ErreurSoutenance as e:
        print(e); sys.exit(2)
    print(r['texte'])
    sys.exit(0 if r['ok'] else 3)
