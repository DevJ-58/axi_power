# Résumé et plan (moteur, morceau 2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** À la validation de l'écran 3, le travailleur résume le document partie par partie avec l'IA, répartit les diapos par le code, puis obtient de l'IA le plan (titres et pages), rangé dans `analyse.json`.

**Architecture:** Des modules purs dans `moteur/` (répartition, résumé, plan) testés sans base ni IA ; un module `moteur/analyse.py` qui fait **une étape par passage** (un seul appel IA) et range l'avancement dans `analyse.partiel.json` ; le travailleur exécute la tâche `analyser` et la remet en file tant qu'il reste une étape.

**Tech Stack:** Python 3.13, SQLAlchemy 2, PostgreSQL (schéma `tests` pour les tests), pytest, `moteur/ia.py` (IA simulée dans les tests).

**Spec:** `docs/superpowers/specs/2026-12-07-resume-plan-design.md` (s'appuie sur `2026-12-06-socle-ia-design.md`).

## Global Constraints

- Ne jamais inventer : idées, titres, chiffres viennent du document ; parties manquantes signalées, jamais remplies.
- Chaque diapo du plan a des `pages`, toutes dans les pages de sa partie.
- Rien de personnel vers l'IA ni au journal : texte anonymisé une seule fois pour tout le document (une seule `table`).
- Aucun document d'étudiant, aucune clé dans le dépôt : textes de test fictifs, clé seulement dans `.env`.
- Trame complète si `nb_diapos >= 25`, courte sinon. Fixes complète : 2 ouverture + couverture + sommaire + 1 intercalaire par partie + 2 conclusion (si partie conclusion) + merci. Fixes courte : couverture + sommaire + 1 conclusion (si partie conclusion) + merci.
- Plafond par partie : `max(1, mots // 120)` diapos de contenu ; au moins 1 par partie.
- Morceaux de résumé : 6 000 mots au plus, coupés à la limite d'un bloc.
- Une étape (un appel IA) par passage de tâche ; chaque appel noté au journal sans texte.
- Messages en français simple ; commit après chaque tâche (`git -c user.name=bigflo -c user.email=bigflo@axi-power.local commit`, message terminé par `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`).

## Review Focus

- Une seule partie de plus de 6 000 mots : plusieurs morceaux, idées mises bout à bout, pages justes.
- Le même nom dans deux blocs éloignés reçoit le même repère, et aucun repère ne chevauche deux blocs.
- L'IA cite une page hors de la partie ou un chiffre absent de sa page : redemandé ; après 3 essais, la commande passe `echec` avec `refus='analyse'`.
- Quota atteint au milieu : seule l'étape en cours est refaite (les résumés déjà rangés ne sont pas redemandés).
- Double clic sur « Lancer l'analyse » : une seule tâche `analyser` (le second PUT reçoit déjà 409, la commande n'étant plus `creee`).

Ruling (préparation du plan) : `verifier_ouverte` refuse déjà tout PUT de style quand la commande n'est plus `creee`, et l'extraction pose `pages` dans la même transaction que le fichier `extrait`. Donc l'étudiant ne peut pas revalider l'écran 3 après le lancement, et l'extraction est toujours finie quand l'analyse démarre. Les points « revalidation » et « report d'une minute » de la spec deviennent sans objet ; un `extrait` absent est traité comme une erreur.

---

### Task 1: Socle : contrôle dans `demander`, anonymisation du document entier

**Files:**
- Modify: `moteur/ia.py` (`demander`)
- Modify: `moteur/anonymisation.py` (nouvelle fonction)
- Test: `tests/test_moteur_ia.py`, `tests/test_moteur_anonymisation.py`

**Interfaces:**
- Produces: `demander(fournisseur, consigne, document, schema, journal=None, verifier=None) -> dict` ; `verifier(valeur: dict) -> str | None` : une chaîne = réponse refusée, redemandée (compte dans les 3 essais), la chaîne est ajoutée à la consigne de l'essai suivant (« Réponse précédente refusée : … »).
- Produces: `anonymiser_document(doc: DocumentExtrait, connus: dict) -> tuple[DocumentExtrait, dict[str, str]]` : copie du document dont `blocs[*].texte`, `blocs[*].lignes` et `textes_pages` sont anonymisés avec une seule table.
- Produces: `connus_de(commande) -> dict` dans `moteur/anonymisation.py` : `{'etudiant': nom_etudiant, 'ecole': ecole, 'encadreur': encadreur, 'telephone': whatsapp}`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_moteur_ia.py
def test_verifier_refuse_puis_accepte():
    ia = Espion([json.dumps({'titre': 'mauvais'}), json.dumps({'titre': 'bon'})])
    v = demander(ia, 'c', DOC, SCHEMA, verifier=lambda r: None if r['titre'] == 'bon' else 'titre faux')
    assert v == {'titre': 'bon'} and len(ia.appels) == 2
    assert 'titre faux' in ia.appels[1][0] and 'titre faux' not in ia.appels[0][0]

def test_verifier_trois_refus():
    ia = Espion([json.dumps({'titre': 'x'})] * 3)
    with pytest.raises(ReponseInvalide):
        demander(ia, 'c', DOC, SCHEMA, verifier=lambda r: 'non')

# tests/test_moteur_anonymisation.py
def test_document_entier_une_seule_table():
    doc = DocumentExtrait('docx', 2, [Bloc(1, 'paragraphe', 1, 'Rédigé par Awa'),
                                      Bloc(2, 'paragraphe', 2, 'Koné remercie Awa'),
                                      Bloc(3, 'tableau', 2, lignes=[['Nom', 'Awa Koné']])],
                          ['Rédigé par Awa', 'Koné remercie Awa Awa Koné'])
    anonyme, table = anonymiser_document(doc, CONNUS)
    assert anonyme.blocs[0].texte == 'Rédigé par [ÉTUDIANT-1]'
    assert anonyme.blocs[1].texte.endswith('[ÉTUDIANT-1]')  # même repère dans un autre bloc
    assert anonyme.blocs[2].lignes[0][0] == 'Nom' and anonyme.blocs[2].lignes[0][1].startswith('[ÉTUDIANT-')
    assert 'Awa' not in json.dumps(anonyme.vers_dict(), ensure_ascii=False)
    assert doc.blocs[0].texte == 'Rédigé par Awa'  # l'original n'est pas modifié
    assert reinjecter(anonyme.blocs[1].texte, table) == 'Koné remercie Awa'

def test_bloc_qui_finit_et_bloc_qui_commence_ne_se_collent_pas():
    doc = DocumentExtrait('docx', 1, [Bloc(1, 'paragraphe', 1, 'Fin : Awa'), Bloc(2, 'paragraphe', 1, 'Koné débute')], [''])
    anonyme, _ = anonymiser_document(doc, CONNUS)
    assert [b.texte for b in anonyme.blocs] == ['Fin : [ÉTUDIANT-1]', '[ÉTUDIANT-2] débute']
```

- [ ] **Step 2: Run to verify they fail** — `.venv/Scripts/python -m pytest -q tests/test_moteur_ia.py tests/test_moteur_anonymisation.py` → FAIL (`verifier` inconnu, `anonymiser_document` introuvable).
- [ ] **Step 3: Implement.** `anonymiser_document` : joindre tous les textes avec un séparateur qui n'est ni espace, ni apostrophe, ni tiret, ni chiffre, ni lettre (par ex. `'\n¤¤¤\n'`), un seul appel à `anonymiser`, puis redécouper ; vérifier que le nombre de morceaux est inchangé (sinon `ValueError`).
- [ ] **Step 4: Run to verify they pass** — même commande → PASS, puis `.venv/Scripts/python -m pytest -q tests/test_moteur_*.py` → PASS.
- [ ] **Step 5: Commit** — « Moteur : contrôle des réponses dans demander, anonymisation du document entier ».

### Task 2: Répartition des diapos (code, sans IA)

**Files:**
- Create: `moteur/repartition.py`
- Test: `tests/test_moteur_repartition.py`

**Interfaces:**
- Consumes: `extraction.structure.Structure`, `Partie`, `DEBUT`.
- Produces:
  - `@dataclass PartiePlan: titres: list[str]; indices: list[int]  # indices dans Structure.parties ; pages: tuple[int, int]; mots: int; diapos: int`
  - `@dataclass Repartition: trame: str ('complete'|'courte'); parties: list[PartiePlan]; conclusion: list[int]  # indices des parties de rôle conclusion ; fixes: int; ecart: dict | None`
  - `retenues(structure) -> tuple[list[int], list[int]]` : (indices des parties du plan, indices des parties conclusion), selon la spec §2.
  - `repartir(structure, nb_diapos: int) -> Repartition | None` (None = aucune partie exploitable → `trop_pauvre`).

- [ ] **Step 1: Write the failing tests** (Structures construites à la main avec `Partie(titre, 1, 0, 0, (p1, p2), mots, role=…)`):
  - `test_parties_ecartees` : `DEBUT`, `hors_presentation`, 0 mot → absentes ; rôle `conclusion` → dans `conclusion`, pas dans `parties`.
  - `test_trame_complete_25` : 6 parties de 2 000 mots + conclusion, `nb_diapos=25` → `trame == 'complete'`, `fixes == 2+1+1+6+2+1 == 13`, somme des diapos == 12, chacune 2.
  - `test_trame_courte_8` : 3 parties + conclusion, `nb=8` → `fixes == 4`, contenu 4, chaque partie ≥ 1.
  - `test_sans_conclusion` : pas de partie conclusion, `nb=8` → `fixes == 3`, contenu 5.
  - `test_prorata` : parties de 6 000, 2 000, 2 000 mots, `nb=14` courte avec conclusion → contenu 10 → diapos `[6, 2, 2]` (plus fort reste).
  - `test_plafond_et_ecart` : 2 parties de 200 mots, `nb=20` → diapos `[1, 1]`, `ecart == {'demande': 20, 'possible': fixes + 2}`.
  - `test_fusion_des_plus_courtes` : 10 parties (mots 1000, 100, 1000…), `nb=25` complète → nombre de parties réduit jusqu'à `2*N <= 25 - 7` ; la plus courte est fusionnée avec sa voisine précédente (la première avec la suivante) ; `titres`, `indices`, `pages` et `mots` cumulés ; `fixes` recalculé avec le nouveau N.
  - `test_aucune_partie` → `None`.
- [ ] **Step 2: Run to verify they fail** — `pytest -q tests/test_moteur_repartition.py` → FAIL (module absent).
- [ ] **Step 3: Implement** `retenues` et `repartir`. Répartition : 1 par partie, puis le reste au prorata des mots par la méthode du plus fort reste, sans dépasser le plafond ; reste non plaçable → `ecart`.
- [ ] **Step 4: Run to verify they pass** → PASS.
- [ ] **Step 5: Commit** — « Moteur : répartition des diapos entre les parties ».

### Task 3: Résumé d'une partie

**Files:**
- Create: `moteur/resume.py`
- Test: `tests/test_moteur_resume.py`

**Interfaces:**
- Consumes: `DocumentExtrait` anonymisé (Task 1), `Structure` / `Partie`.
- Produces:
  - `MOTS_MAX = 6000`
  - `morceaux(doc, partie) -> list[str]` : texte de la partie, chaque bloc précédé de `[p. N]` (tableaux : une ligne par rangée, cellules séparées par ` | `), coupé en morceaux ≤ 6 000 mots à la limite d'un bloc (un bloc seul plus long reste entier).
  - `SCHEMA_RESUME` (spec §3 : `idees[{texte, pages[int]}]`, `chiffres[{valeur, sens, page}]`, les deux requis).
  - `CONSIGNE_RESUME` : résumer en idées principales dans la langue du document, chaque idée avec ses pages, recopier les chiffres importants tels qu'écrits, ne rien ajouter.
  - `verifier_resume(doc, partie) -> Callable[[dict], str | None]` : refuse une page hors `partie.pages`, une liste `pages` vide, un `chiffre.valeur` absent du texte de sa page (`doc.textes_pages[page-1]`, comparaison sans espaces, espaces insécables compris).

- [ ] **Step 1: Write the failing tests**
  - `test_morceaux_pages_et_tableau` : partie de 3 blocs (titre p.2, paragraphe p.2, tableau p.3) → un morceau contenant `[p. 2]`, `[p. 3]` et `A | B`.
  - `test_morceaux_coupes_a_6000_mots` : 5 paragraphes de 2 000 mots → 3 morceaux (4 000, 4 000, 2 000 mots environ), aucun bloc coupé.
  - `test_verifier_resume` : page hors plage → message ; `pages: []` → message ; chiffre `'1 250'` présent comme `'1250'` sur sa page → None ; chiffre absent → message.
  - `test_resume_avec_ia_simulee` : `demander(IASimulee([réponse hors plage, réponse juste]), CONSIGNE_RESUME, morceau, SCHEMA_RESUME, verifier=…)` → la réponse juste.
- [ ] **Step 2: Run to verify they fail** → FAIL (module absent).
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run to verify they pass** → PASS.
- [ ] **Step 5: Commit** — « Moteur : résumé d'une partie, pages et chiffres contrôlés ».

### Task 4: Le plan

**Files:**
- Create: `moteur/plan.py`
- Test: `tests/test_moteur_plan.py`

**Interfaces:**
- Consumes: `Repartition` (Task 2), résumés `{indice_partie: {'idees': [...], 'chiffres': [...]}}` (Task 3, morceaux d'une même partie déjà mis bout à bout).
- Produces:
  - `entree_plan(rep, resumes, langue, type_document) -> str` : texte envoyé comme document (JSON lisible) : pour chaque partie du plan, `titres`, `pages`, `diapos` voulues, `idees` ; puis les idées de la conclusion.
  - `SCHEMA_PLAN` (spec §5), `consigne_plan(langue) -> str` (titres qui affirment, une idée par diapo, rien hors des idées reçues, langue `fr` → français, `en` → anglais).
  - `verifier_plan(rep) -> Callable[[dict], str | None]` : nombre de parties, nombre exact de diapos par partie, pages dans la plage de la partie, titres non vides.
  - `assembler(rep, plan_ia) -> dict` : le plan final ; `conclusion` remplacée par `{}` s'il n'y a pas de partie conclusion.

- [ ] **Step 1: Write the failing tests**
  - `test_entree_plan_contient_les_budgets` : 2 parties (diapos 3 et 2) → l'entrée JSON contient `"diapos": 3`, `"diapos": 2`, les idées, et aucune idée de partie écartée.
  - `test_verifier_plan` : une partie en trop → message ; 2 diapos au lieu de 3 → message ; page 40 pour une partie p. 2-9 → message ; plan juste → None.
  - `test_consigne_langue` : `consigne_plan('en')` mentionne l'anglais, `consigne_plan('fr')` le français.
  - `test_assembler_sans_conclusion` → `conclusion == {}`.
- [ ] **Step 2: Run to verify they fail** → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run to verify they pass** → PASS.
- [ ] **Step 5: Commit** — « Moteur : plan des diapos, nombre et pages contrôlés ».

### Task 5: L'analyse pas à pas dans le travailleur

**Files:**
- Create: `moteur/analyse.py`
- Modify: `serveur/travailleur.py` (tâche `analyser`, `ReponseInvalide`, échec définitif)
- Modify: `extraction/refus.py` (message `analyse`)
- Test: `tests/test_moteur_analyse.py`

**Interfaces:**
- Consumes: Tasks 1-4 ; `creer_fournisseur(charger_reglages())` ; `Fichier` rôles `source`, `extrait`.
- Produces:
  - `fournisseur()` (fonction du module, remplacée par `monkeypatch` dans les tests).
  - `etape(session, commande) -> str` : `'suite'` (un appel fait, il reste du travail), `'fini'`, ou `'arret'` (refus, sans accord → journal `analyse_sans_accord`, `trop_pauvre`). Lit `extrait` ; anonymise (Task 1) ; liste les unités `p{indice}m{n}` (parties du plan puis conclusion) ; fait **la première unité sans résultat** dans `analyse.partiel.json` (Fichier rôle `analyse_partiel`, créé au premier passage, `supprimer_le` à 7 jours) ; quand tout est résumé, fait le plan et écrit `analyse.json` (Fichier rôle `analyse`) au format de la spec §6, avec `table`.
  - `analyser(session, tache)` dans `serveur/travailleur.py`, inscrit dans `TACHES` : appelle `etape` ; si `'suite'`, ajoute une nouvelle tâche `analyser` pour la même commande (essais à zéro).
  - Journal à chaque appel : `Journal(niveau='info', action='ia_appel', detail={**note_de_demander, 'commande': id, 'etape': 'p3m0' | 'plan'})`.
  - `ReponseInvalide` : la tâche passe directement en `echec` (pas de nouvel essai). Toute tâche `analyser` qui finit en `echec` : commande `statut=echec`, `refus='analyse'`. `MESSAGES['analyse'] = "On n'a pas réussi à analyser ton document. Écris-nous sur WhatsApp avec ton code de suivi : tu n'as rien payé."`

- [ ] **Step 1: Write the failing tests** (commande et fichier `extrait.json` fictifs écrits dans `tmp_path`, `fournisseur` remplacé par une `IASimulee` dont les réponses sont calculées pour le document fictif ; un mémoire fictif de 3 parties + conclusion, nom d'étudiant « Awa Koné » dans le texte) :
  - `test_une_etape_par_passage` : 1er `executer_une` → 1 appel, `analyse.partiel.json` contient 1 unité, une nouvelle tâche `analyser` attend ; en boucle jusqu'à la fin → `analyse.json` existe, nombre d'appels = unités + 1, plus aucune tâche `analyser` en attente.
  - `test_rien_de_personnel_vers_l_ia` : aucun des contenus reçus par l'IA ne contient `Awa` ni `Koné` ; le journal `ia_appel` ne contient aucun texte du document.
  - `test_resultat_au_format` : `analyse.json` a `version`, `trame`, `langue`, `manquantes`, `ecart`, `parties`, `plan`, `table` ; chaque diapo a des `pages` dans sa partie ; `reinjecter(plan, table)` remet « Awa Koné ».
  - `test_quota_au_milieu` : `QuotaAtteint` au 2e appel → tâche reportée ; au passage suivant, l'unité 1 n'est pas redemandée.
  - `test_reponse_invalide_echec_commande` : 3 réponses refusées → tâche `echec`, commande `echec`, `refus == 'analyse'`.
  - `test_sans_accord` : `consentement_ia_le = None` → aucun appel, journal `analyse_sans_accord`, tâche `faite`.
  - `test_trop_pauvre` : extrait sans partie exploitable → aucun appel, `analyse.json` avec `trop_pauvre: true`.
- [ ] **Step 2: Run to verify they fail** — `pytest -q tests/test_moteur_analyse.py` → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run to verify they pass** → PASS, puis `pytest -q tests/test_moteur_file.py tests/test_socle_travailleur.py` → PASS.
- [ ] **Step 5: Commit** — « Moteur : analyse pas à pas (résumés puis plan) dans le travailleur ».

### Task 6: Lancement depuis l'écran 3, README

**Files:**
- Modify: `serveur/style.py` (`enregistrer_style`)
- Modify: `README.md`
- Test: `tests/test_style_api.py`

**Interfaces:**
- Consumes: `ajouter_tache` ; tâche `analyser` (Task 5).
- Produces: après un style valide, `commande.statut = en_analyse` et une tâche `analyser` (si aucune `analyser` de la commande n'est `attente` ou `en_cours`).

- [ ] **Step 1: Write the failing tests**
  - `test_style_lance_l_analyse` : PUT valide → 200, commande `en_analyse`, exactement 1 tâche `analyser` en attente pour cette commande.
  - `test_second_put_refuse_sans_doublon` : second PUT → 409, toujours 1 seule tâche `analyser`.
  - Les tests existants qui refont un PUT après un premier PUT réussi sont adaptés (la commande n'est plus `creee`) : relever chaque cas et noter la règle dans le registre.
- [ ] **Step 2: Run to verify they fail** → FAIL.
- [ ] **Step 3: Implement**, puis README : section « Le moteur d'analyse (morceau 2 : résumé et plan) » (lancement, étapes, trames, contrôles, fichier `analyse.json`, limites).
- [ ] **Step 4: Run** `pytest -q` (toute la suite) et `npm --prefix site test` → PASS.
- [ ] **Step 5: Commit** — « Moteur : l'écran 3 lance l'analyse ; README ».
