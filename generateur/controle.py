"""Contrôle automatique d'une présentation générée (règles de la compétence)."""
from collections import Counter

from .scene import zone_de, _cercle_rect
from .texte import polices_trouvees

ROLES_CONTENU = {'contenu'}


def rapport(diapos, m, polices):
    err, avert, info = [], [], []
    n = len(diapos)
    info.append(f'{n} diapos générées.')
    if n < 25:
        info.append(f'Moins de 25 diapos : le contenu fourni ne permet pas plus, rien n\'a été inventé ni délayé.')
    fams = [d.transition for d in diapos if d.transition]
    familles = Counter(fams)
    info.append('Transitions : ' + ', '.join(f'{f} x{c}' for f, c in familles.most_common()))
    if len(familles) < 6:
        avert.append(f'Seulement {len(familles)} familles de transitions (6 attendues, Morph compris).')
    for a, b in zip(diapos, diapos[1:]):
        if b.transition and b.transition != 'morph' and a.transition == b.transition:
            err.append(f'Diapos {a.n}-{b.n} : même transition « {b.transition} » deux fois de suite.')
        if b.role == 'contenu' and a.role == 'contenu' and a.mise == b.mise:
            avert.append(f'Diapos {a.n}-{b.n} : même mise en page « {b.mise} » deux fois de suite.')
    mises = Counter(d.mise for d in diapos)
    info.append(f'{len(mises)} mises en page différentes.')
    effets_total = Counter()
    for d in diapos:
        eff = Counter(e for _, _, _, e, _ in d.an)
        effets_total.update(eff)
        if d.role in ROLES_CONTENU:
            if len(eff) < 3:
                avert.append(f'Diapo {d.n} : {len(eff)} effets d\'animation différents (3 attendus).')
            trop = [e for e, c in eff.items() if c > 3 and e != 'zoom']
            if trop:
                avert.append(f'Diapo {d.n} : effet répété plus de 3 fois ({", ".join(trop)}).')
        # aucun objet 3D sur un texte ou un contenu
        for nom, (x, y, dd, _) in d.acteurs.items():
            if nom == 'halo':
                continue
            r = dd / 2 * m.rayon[nom]
            if any(_cercle_rect(x, y, r, o, 0) for o in d.obstacles):
                err.append(f'Diapo {d.n} : l\'objet 3D « {nom} » touche un texte ou un contenu.')
        for b, taille, lignes, t in d.textes:
            if taille < 16 and b[1] < 640 and len(t) > 40:
                avert.append(f'Diapo {d.n} : texte de corps à {taille} pt (« {t[:30]}… »).')
    info.append('Effets : ' + ', '.join(f'{e} x{c}' for e, c in effets_total.most_common()))
    # trajectoires des objets 3D
    for a, b in zip(diapos, diapos[1:]):
        for nom in set(a.acteurs) & set(b.acteurs) - {'halo'}:
            za, zb = (zone_de(*a.acteurs[nom][:2]), zone_de(*b.acteurs[nom][:2]))
            if za == zb:
                avert.append(f'Diapos {a.n}-{b.n} : « {nom} » reste dans la zone {za}.')
    for nom, st in m.etat.items():
        if nom != 'halo':
            info.append(f'Objet « {nom} » : zones visitées {"".join(sorted(st["vues"]))}')
            if len(st['vues']) < 5:
                avert.append(f'« {nom} » ne visite que {len(st["vues"])} zones (5 attendues).')
    info.append(f"Mouvements entre rangées (diagonale ou vertical) : {m.mouvements['dv']}, même rangée : {m.mouvements['h']}")
    for p, ok in polices_trouvees(*polices).items():
        if not ok:
            avert.append(f'Police « {p} » absente de cette machine : la mesure des textes utilise une police de repli.')
    lignes = ['== Contrôle =='] + info + [f'ATTENTION : {a}' for a in avert] + [f'ERREUR : {e}' for e in err]
    return dict(ok=not err, erreurs=err, avertissements=avert, infos=info, texte='\n'.join(lignes), n=n)
