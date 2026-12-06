# Extraction Word et PDF (étape 3 du CDC, première moitié) : plan de construction

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**But :** lire un .docx ou un .pdf d'étudiant et en tirer, sans IA, un document structuré. Il contient les blocs dans l'ordre (titres avec leur niveau, paragraphes, tableaux, images, légendes), chacun avec sa page, plus le texte brut de chaque page. Un fichier invalide est refusé avec un message clair : mauvais type, trop lourd, plus de 200 pages, PDF scanné, PDF protégé, Word avec macros ou ancien `.doc`. Le document est ensuite découpé en parties, rapprochées du plan modèle de son type, et les parties attendues mais absentes sont signalées.

**Architecture :** un paquet `extraction/` à la racine, à côté de `generateur/` et `serveur/`.
- **PDF :** pdfplumber lit les mots avec leur taille de police et leur position. Les titres se reconnaissent à leur taille, au gras et à la numérotation, ou aux signets du PDF quand il y en a. Les en-têtes et pieds de page répétés sont retirés.
- **Word :** python-docx lit l'ordre exact du document (styles de titres, tableaux, images). Les pages viennent d'une conversion en PDF : on retrouve dans quelle page apparaît le début de chaque bloc.
- **Conversion :** LibreOffice (`soffice`) sur le serveur, Word en automatisation sur le PC de Bigflo, toujours avec un délai maximal.
- **Résultat :** un `DocumentExtrait`, enregistrable en JSON. Il servira aux résumés par l'IA et au contrôle « chaque chiffre vient de sa page ».

**Outils :** python-docx (MIT), pypdf (BSD), pdfplumber (MIT, avec pdfminer.six MIT et pypdfium2 Apache/BSD), Pillow. reportlab (BSD) sert seulement à fabriquer les PDF de test. **Pas de PyMuPDF**, à cause de sa licence AGPL.

**Conception :** `docs/superpowers/specs/2026-12-06-systeme-axi-power-design.md`, partie 6 (étapes 1 à 3) et partie 9 (sécurité).

## Contraintes globales
- **Limites :** 25 Mo et 200 pages au maximum (CDC). Le nombre de pages d'un Word est celui de sa conversion en PDF.
- **Aucun document d'étudiant dans le dépôt ni dans les tests.** Les fichiers de test sont fabriqués dans `tmp_path`. Les vrais documents de démonstration restent dans `documents_etudiants/`, ignoré par git.
- **Rien n'est inventé :**
  - une partie absente est signalée, jamais créée ;
  - un texte illisible est refusé, jamais deviné ;
  - le texte n'est jamais réécrit, seulement découpé (espaces et coupures de mots en fin de ligne recollés).
- **Les macros ne sont jamais exécutées.** Un fichier Word à macros est refusé.
- **Conversion isolée :** elle tourne dans un processus séparé, avec un délai de 120 s par défaut.
- **Messages de refus :** en français, ils disent quoi faire, sans jargon. Ce sont eux qu'affichera l'écran « Document » de la maquette validée.
- **Numérotation :** les pages commencent à 1, comme dans le lecteur PDF de l'étudiant.
- **Format du JSON :** il porte `"version": 1`.

## Points d'attention (Review Focus)
1. **Un PDF « mixte »,** avec quelques pages scannées au milieu de pages de texte : il n'est pas refusé, mais les pages sans texte sont listées dans `pages_sans_texte`. Testé à la Task 3.
2. **Un mémoire avec des titres en gras manuel,** sans les styles de Word : les titres sont quand même reconnus grâce au gras, à leur longueur courte et à la numérotation. Testé à la Task 4.
3. **Le sommaire :** ses lignes (« Introduction ........ 3 ») ne deviennent pas des titres en double. Testé aux Tasks 2 et 4.
4. **Un fichier `.pdf` qui n'est pas un PDF,** ou un `.docx` corrompu : il est refusé comme « illisible », sans trace d'erreur brute. Testé à la Task 1.
5. **Un document en anglais :** les parties sont reconnues avec les mots-clés anglais (Methodology, Results…). Testé à la Task 5.
6. **Word bloqué** pendant la conversion : après le délai, on arrête proprement avec `ConversionImpossible`, et le travailleur continue. Testé à la Task 4 avec un délai artificiel.

---

## Structure des fichiers

| Fichier | Rôle |
|---|---|
| `extraction/__init__.py` | `extraire(chemin, dossier_images)` : vérifie, choisit Word ou PDF, renvoie un `DocumentExtrait`. |
| `extraction/modele.py` | Les données : `Bloc`, `DocumentExtrait`, la conversion vers et depuis le JSON. |
| `extraction/refus.py` | `FichierRefuse(raison, message)` et les messages pour l'étudiant. |
| `extraction/verifier.py` | Le vrai type du fichier, sa taille, les macros, le chiffrement, l'archive piégée. |
| `extraction/texte.py` | Normalisation du texte, recherche de la page d'un extrait, motifs (numérotation, légende, ligne de sommaire). |
| `extraction/pdf.py` | Extraction d'un PDF. |
| `extraction/conversion.py` | `convertir_en_pdf` (LibreOffice ou Word) et `compter_pages`. |
| `extraction/docx.py` | Extraction d'un Word. |
| `extraction/structure.py` | Les plans modèles par type, et `structurer`. |
| `extraction/__main__.py` | La commande `python -m extraction fichier [--type memoire] [--json sortie.json]`. |
| `tests/fabrique_docs.py` | Fabrique de .docx et de .pdf de test (python-docx, reportlab, Pillow). |
| `tests/test_extraction_*.py` | Un fichier de test par Task. |

---

### Task 0 : bibliothèques

- [ ] Ajouter à `requirements.txt` : `python-docx>=1.1`, `pypdf>=5.0`, `pdfplumber>=0.11` et `reportlab>=4.2  # tests seulement`. Puis lancer `.venv\Scripts\python -m pip install -r requirements.txt`.
- [ ] Vérification : `.venv\Scripts\python -c "import docx, pypdf, pdfplumber, reportlab"` ne renvoie aucune erreur.

---

### Task 1 : modèle de données et vérification du fichier

**Fichiers :** créer `extraction/__init__.py` (vide pour l'instant), `extraction/modele.py`, `extraction/refus.py`, `extraction/verifier.py` et `tests/fabrique_docs.py`. Test : `tests/test_extraction_verifier.py`.

**Interfaces produites :**
- `@dataclass Bloc` avec les champs suivants :
  - `id: int`
  - `type: Literal['titre','paragraphe','tableau','image','legende']`
  - `page: int | None`
  - `texte: str = ''`
  - `niveau: int | None = None` (pour les titres : 1 est le plus haut)
  - `lignes: list[list[str]] | None = None` (pour les tableaux)
  - `image: str | None = None` (chemin du PNG, relatif au dossier des images)
  - `lie_a: int | None = None` (pour une légende : l'`id` du tableau ou de l'image)
  - `gras: bool = False`
- `@dataclass DocumentExtrait` avec les champs suivants :
  - `source: Literal['docx','pdf']`
  - `pages: int`
  - `blocs: list[Bloc]`
  - `textes_pages: list[str]` (le texte brut de chaque page, l'indice 0 étant la page 1)
  - `pages_sans_texte: list[int]`
  - `version: int = 1`
  - les méthodes `vers_dict() -> dict` et `@classmethod depuis_dict(d) -> DocumentExtrait`
- `class FichierRefuse(Exception)` avec `raison: str` et `message: str`. Les raisons et leurs messages exacts :
  - `type` : « Ce fichier n'est ni un Word (.docx) ni un PDF. Envoie ton document dans l'un de ces deux formats. »
  - `ancien_word` : « Ce fichier est à l'ancien format Word (.doc). Ouvre-le dans Word et enregistre-le en .docx. »
  - `taille` : « Ton fichier fait {mo} Mo : la limite est de 25 Mo. Compresse les images dans Word (Fichier, Compresser les images) ou enregistre un PDF plus léger. »
  - `pages` : « Ton document fait {n} pages : la limite est de 200 pages. Envoie la partie à présenter, sans les annexes. »
  - `scanne` : « Ce PDF est une suite de photos de pages : on ne peut pas lire son texte sans l'inventer. Envoie le fichier Word d'origine, ou un PDF enregistré depuis Word. »
  - `protege` : « Ce PDF est protégé par un mot de passe. Enregistre-le sans protection, puis renvoie-le. »
  - `macros` : « Ce fichier Word contient des macros. Enregistre-le en « Document Word (.docx) », sans macros. »
  - `illisible` : « On n'arrive pas à ouvrir ce fichier : il est peut-être abîmé. Ouvre-le sur ton ordinateur, enregistre-le de nouveau et renvoie-le. »
- `TAILLE_MAX = 25 * 1024 * 1024`, `PAGES_MAX = 200` et `DECOMPRESSE_MAX = 300 * 1024 * 1024`.
- `verifier_fichier(chemin: Path) -> Literal['docx','pdf']`. On lit les premiers octets :
  - `%PDF-` : c'est un PDF. S'il est chiffré, pypdf le dit (`PdfReader(...).is_encrypted`) et on lève `protege`.
  - `PK\x03\x04` : c'est une archive zip. On l'ouvre avec `zipfile` :
    - sans `word/document.xml`, on lève `type` ;
    - avec `word/vbaProject.bin`, ou un type `macroEnabled` dans `[Content_Types].xml`, on lève `macros` ;
    - si la somme des tailles décompressées dépasse `DECOMPRESSE_MAX`, on lève `illisible`.
  - `D0 CF 11 E0` : c'est un ancien `.doc`, on lève `ancien_word`.
  - Dans tous les autres cas, on lève `type`.
  - La taille est vérifiée avant tout le reste. Une erreur zip ou pypdf devient `illisible`.
- `tests/fabrique_docs.py` contient :
  - `faire_pdf(chemin, pages: list[list[tuple]], entete=None, pied_numero=True, signets=None)`. Chaque tuple vaut `('titre1'|'titre2'|'para'|'tableau'|'image'|'legende', contenu)`. Les tailles sont : titre1 en 18 pt gras, titre2 en 14 pt gras, paragraphe en 11 pt.
  - `faire_pdf_image(chemin, n_pages)` : des pages qui ne contiennent qu'une image (une page scannée simulée).
  - `faire_docx(chemin, elements)`, avec les éléments `('titre', niveau, texte)`, `('gras', texte)`, `('para', texte)`, `('tableau', lignes)`, `('image', (w, h))`, `('legende', texte)`, `('saut',)` et `('sommaire', [(titre, page)])`.

- [ ] **Étape 1 : écrire les tests qui échouent.**

```python
def test_pdf_et_docx_reconnus(tmp_path):
    faire_pdf(tmp_path/'a.pdf', [[('para', 'Bonjour')]]); faire_docx(tmp_path/'b.docx', [('para', 'Bonjour')])
    assert verifier_fichier(tmp_path/'a.pdf') == 'pdf' and verifier_fichier(tmp_path/'b.docx') == 'docx'

@pytest.mark.parametrize('contenu, raison', [
    (b'Bonjour', 'type'), (b'\xd0\xcf\x11\xe0' + b'\0'*600, 'ancien_word'), (b'%PDF-1.4 abime', 'illisible')])
def test_refus_par_contenu(tmp_path, contenu, raison):
    f = tmp_path/'faux.pdf'; f.write_bytes(contenu)
    with pytest.raises(FichierRefuse) as e: verifier_fichier(f)
    assert e.value.raison == raison and e.value.message

def test_trop_lourd(tmp_path):
    f = tmp_path/'gros.pdf'
    with open(f, 'wb') as h: h.write(b'%PDF-1.4\n'); h.truncate(TAILLE_MAX + 1)
    with pytest.raises(FichierRefuse) as e: verifier_fichier(f)
    assert e.value.raison == 'taille' and '25 Mo' in e.value.message

def test_pdf_protege(tmp_path): ...       # pypdf PdfWriter.encrypt('x') → raison 'protege'
def test_docx_a_macros(tmp_path): ...     # docx valide + ajout de word/vbaProject.bin dans le zip → 'macros'
def test_zip_sans_word(tmp_path): ...     # zip contenant a.txt renommé .docx → 'type'

def test_json_aller_retour():
    d = DocumentExtrait('pdf', 2, [Bloc(1, 'titre', 1, 'Introduction', niveau=1),
                                   Bloc(2, 'tableau', 2, lignes=[['a', 'b']])], ['Introduction', 'a b'], [])
    assert DocumentExtrait.depuis_dict(json.loads(json.dumps(d.vers_dict()))) == d
```

- [ ] **Étape 2 :** lancer `.venv\Scripts\python -m pytest tests/test_extraction_verifier.py -q`. Résultat attendu : ÉCHEC à l'import.
- [ ] **Étape 3 :** écrire le code ci-dessus.
- [ ] **Étape 4 :** relancer. Résultat attendu : tous les tests réussissent (10).
- [ ] **Étape 5 :** commiter avec le message `Extraction : modèle de données et vérification du fichier`.

---

### Task 2 : PDF, texte, titres, en-têtes et sommaire

**Fichiers :** créer `extraction/texte.py` et `extraction/pdf.py`. Test : `tests/test_extraction_pdf.py`.

**Interfaces produites :**
- `normaliser(t: str) -> str` : minuscules, sans accents, espaces réduits, coupures de mots en fin de ligne recollées (`irri-\ngation` donne `irrigation`).
- `RE_NUMERO` : la numérotation de titre (`1.`, `1.2`, `I.`, `IV -`, `A.`, `Chapitre 2`, `Partie II`).
- `RE_LEGENDE` : `^(figure|fig\.|tableau|photo|image|graphique|carte|source)\s*\d*\s*[:.\-–]`, sans tenir compte de la casse.
- `RE_SOMMAIRE` : une ligne qui finit par des points ou des espaces suivis d'un numéro de page (`Introduction ....... 3`).
- `extraire_pdf(chemin: Path, dossier_images: Path) -> DocumentExtrait`. La Task 3 y ajoute les tableaux, les images, les légendes et les deux refus.

**Algorithme (ce que le code doit faire) :**
1. **Mots :** `pdfplumber.open`, puis pour chaque page `extract_words(extra_attrs=['size','fontname'])`. On regroupe les mots en lignes, à 3 pt près sur `top`.
2. **En-têtes et pieds de page :** une ligne située dans les 8 % du haut ou du bas de la page est retirée quand son texte normalisé, chiffres retirés, revient sur au moins la moitié des pages (et au moins 3 pages). Une ligne qui n'est qu'un numéro (`12`, `- 12 -`, `Page 12`) est toujours retirée.
3. **Taille du corps de texte :** c'est la taille la plus fréquente, pondérée par le nombre de caractères.
4. **Titre :** une ligne est un titre si sa longueur est d'au plus 150 caractères, si elle ne correspond pas à `RE_SOMMAIRE`, et si l'une de ces conditions est remplie :
   - sa taille vaut au moins 1,15 fois celle du corps ;
   - elle est entièrement en gras (`Bold` dans le nom de la police), ne finit pas par un point et fait au plus 100 caractères ;
   - elle commence par `RE_NUMERO`, est en gras ou plus grande que le corps, et fait au plus 120 caractères.

   Le **niveau** se déduit du rang de la taille parmi les tailles des titres, de la plus grande à la plus petite : 1, 2, puis 3 au maximum. Un titre de la taille du corps (gras seulement) a le niveau le plus bas, sans dépasser 3.
5. **Signets :** si le PDF a des signets (`pypdf.PdfReader(...).outline`), ils font foi pour le niveau des titres trouvés à la même page avec le même texte normalisé. Un titre qui n'est pas dans les signets reste un titre.
6. **Paragraphes :** les lignes non titres qui se suivent forment un paragraphe tant que l'écart vertical reste inférieur à 1,6 fois la hauteur de ligne et que la taille ne change pas. Un paragraphe ne traverse pas une page : sa suite sur la page suivante devient un nouveau bloc.
7. **Sommaire :** les lignes qui correspondent à `RE_SOMMAIRE` sont ignorées, mais elles restent dans `textes_pages`.
8. **Texte de chaque page :** `textes_pages[i]` vaut `page.extract_text()` (en-têtes compris : c'est la référence du contrôle des chiffres).

- [ ] **Étape 1 : écrire les tests qui échouent.** Ils portent sur un PDF fabriqué de 3 pages :
  - page 1 : un sommaire (« Introduction ..... 2 », « Résultats ..... 3 ») ;
  - page 2 : un titre1 « 1. Introduction », 2 paragraphes, un titre2 « 1.1 Contexte » et un paragraphe ;
  - page 3 : un titre1 « 2. Résultats » et un paragraphe qui contient « 40 % » ;
  - un en-tête « Mémoire de licence 2026 » et le numéro de page sur chaque page.

```python
def test_titres_et_niveaux(doc3):
    titres = [(b.texte, b.niveau, b.page) for b in doc3.blocs if b.type == 'titre']
    assert titres == [('1. Introduction', 1, 2), ('1.1 Contexte', 2, 2), ('2. Résultats', 1, 3)]

def test_entete_et_numeros_retires(doc3):
    assert not any('Mémoire de licence' in b.texte or b.texte.strip().isdigit() for b in doc3.blocs)

def test_sommaire_ignore(doc3):
    assert all(b.page != 1 for b in doc3.blocs)

def test_paragraphes_avec_page(doc3):
    p = [b for b in doc3.blocs if b.type == 'paragraphe']
    assert len(p) == 4 and p[-1].page == 3 and '40 %' in p[-1].texte

def test_textes_pages_complets(doc3):
    assert doc3.pages == 3 and '40 %' in doc3.textes_pages[2]

def test_titres_en_gras_sans_taille(tmp_path): ...   # titre en 11 pt gras « Méthodologie » : reconnu, niveau ≥ 1
def test_signets_donnent_le_niveau(tmp_path): ...     # titre 14 pt marqué niveau 1 dans les signets → niveau 1
def test_coupure_de_mot_recollee(tmp_path): ...      # « irri-» en fin de ligne + « gation » → « irrigation »
```

- [ ] **Étape 2 :** lancer les tests. Résultat attendu : ÉCHEC.
- [ ] **Étape 3 :** écrire `texte.py` et `pdf.py`.
- [ ] **Étape 4 :** relancer. Résultat attendu : tous les tests réussissent.
- [ ] **Étape 5 :** commiter avec le message `Extraction : lecture des PDF (titres, paragraphes, pages, en-têtes retirés)`.

---

### Task 3 : PDF, tableaux, images, légendes et refus

**Fichiers :** modifier `extraction/pdf.py`. Test : `tests/test_extraction_pdf_contenu.py`.

**Comportement :**
- **Tableaux :** `page.find_tables()`. Chaque tableau devient un bloc `tableau`, avec `lignes` (les cellules `None` deviennent `''`) et son `texte` (les cellules jointes). Les mots situés dans le cadre d'un tableau sont retirés des lignes de texte. Le bloc prend sa place dans l'ordre vertical de la page.
- **Images :** on prend les images de `page.images` qui font au moins 60 × 60 pt. Elles sont rendues en PNG à 150 dpi avec `page.crop(bbox).to_image(resolution=150).save(...)` et nommées `p{page:03d}_{n}.png` dans `dossier_images`. Le chemin est enregistré relatif au dossier. Une image de plus de 90 % de la page n'est pas gardée comme image : c'est le cas de la page scannée, traité plus bas.
- **Légende :** un paragraphe qui correspond à `RE_LEGENDE`, placé juste avant ou juste après un tableau ou une image de la même page, devient un bloc `legende`, avec `lie_a` égal à l'`id` du tableau ou de l'image le plus proche.
- **Pages sans texte :** une page dont le texte fait moins de 30 caractères (sans les en-têtes) est ajoutée à `pages_sans_texte`.
- **Refus :**
  - si plus de 60 % des pages sont sans texte, ou si le document entier fait moins de 200 caractères, on lève `FichierRefuse('scanne')` ;
  - si `pages > PAGES_MAX`, on lève `FichierRefuse('pages')`. Ce contrôle est fait avant de lire les mots, avec `len(pdf.pages)`.

- [ ] **Étape 1 : écrire les tests qui échouent.**

```python
def test_tableau_avec_lignes_et_legende(tmp_path): ...  # tableau 3x2 + « Tableau 1 : Coûts » dessous → bloc tableau, legende.lie_a == tableau.id
def test_image_extraite_et_legendee(tmp_path): ...       # image 300x200 + « Figure 1 : Parcelle » → PNG existe, page juste, légende liée
def test_petite_icone_ignoree(tmp_path): ...             # image 20x20 pt → aucun bloc image
def test_pdf_scanne_refuse(tmp_path):
    faire_pdf_image(tmp_path/'s.pdf', 3)
    with pytest.raises(FichierRefuse) as e: extraire_pdf(tmp_path/'s.pdf', tmp_path/'img')
    assert e.value.raison == 'scanne'
def test_pdf_mixte_accepte(tmp_path): ...                # 4 pages texte + 1 page image → accepté, pages_sans_texte == [3]
def test_plus_de_200_pages(tmp_path): ...                # 201 pages d'une ligne → raison 'pages', '201' dans le message
```

- [ ] **Étapes 2 à 4 :** les tests échouent, puis on écrit le code, puis tous les tests réussissent. Relancer aussi `tests/test_extraction_pdf.py`.
- [ ] **Étape 5 :** commiter avec le message `Extraction : tableaux, images et légendes des PDF, refus des PDF scannés`.

---

### Task 4 : conversion et Word

**Fichiers :** créer `extraction/conversion.py` et `extraction/docx.py`. Modifier `extraction/__init__.py`. Test : `tests/test_extraction_docx.py`.

**Interfaces produites :**
- `class ConversionImpossible(RuntimeError)`.
- `convertir_en_pdf(docx: Path, dossier: Path, delai: float = 120) -> Path`. Elle essaie dans cet ordre :
  1. `soffice --headless --convert-to pdf --outdir dossier docx`, si `shutil.which('soffice')` ou le chemin Windows standard existe ;
  2. sinon, sur Windows, Word en automatisation, par `powershell -NoProfile -Command` avec un script qui :
     - ouvre le document en lecture seule, sans fenêtre (`Visible=$false`, `DisplayAlerts=0`), en le désactivant aussi dans les fichiers récents ;
     - lance `ExportAsFixedFormat(sortie, 17)` ;
     - fait `Close(0)` puis `Quit()` dans un bloc `finally`.

  L'appel passe par `subprocess.run(..., timeout=delai)`. En cas de dépassement, on tue le processus et on lève `ConversionImpossible('délai dépassé')`. Si aucun convertisseur n'est disponible, on lève `ConversionImpossible('aucun convertisseur')`.
- `compter_pages(chemin: Path, dossier_travail: Path) -> int` : pour un PDF, c'est `len(PdfReader.pages)` ; pour un Word, c'est le nombre de pages de sa conversion.
- `extraire_docx(chemin: Path, dossier_images: Path, pdf: Path) -> DocumentExtrait` :
  - **Ordre :** on parcourt `document.element.body` dans l'ordre (paragraphes `w:p` et tableaux `w:tbl`).
  - **Titres :**
    - un style `Heading N`, `Titre N` ou `Title` donne le niveau N (`Title` vaut 1) ;
    - sinon, un paragraphe dont tout le texte est en gras, qui fait au plus 100 caractères et ne finit pas par un point, est un titre. Son niveau vaut 1 s'il commence par un chiffre romain ou par « Chapitre » ou « Partie », 2 s'il commence par `\d+\.\d+`, et 2 sinon.
  - **Sommaire :** les styles `TOC N` et `Table des matières N`, et les lignes `RE_SOMMAIRE`, sont ignorés.
  - **Images :** pour chaque `a:blip r:embed` d'un paragraphe, on récupère l'image par `document.part.related_parts`. Si sa taille affichée (`wp:extent`) fait au moins 2 × 2 cm, on l'enregistre en PNG avec Pillow sous le nom `d{n:03d}.png`.
  - **Légendes :** le style `Caption` ou `Légende`, ou `RE_LEGENDE`, donne un bloc `legende` lié au bloc image ou tableau le plus proche.
  - **Pages :** les `textes_pages` sont ceux de `pdf` (lus avec pdfplumber). La page de chaque bloc se trouve avec `situer(textes_pages, debut_du_bloc, depuis=page_precedente)` (dans `texte.py`) : on compare les 50 premiers caractères normalisés en avançant de page en page à partir de la page du bloc précédent. Si rien n'est trouvé, le bloc garde la page du bloc précédent.
  - Le refus `pages` est appliqué au nombre de pages du PDF converti.
- `extraire(chemin: Path, dossier_images: Path, dossier_travail: Path | None = None) -> DocumentExtrait` : elle vérifie le fichier, puis choisit `extraire_pdf`, ou `convertir_en_pdf` suivi de `extraire_docx`.

- [ ] **Étape 1 : écrire les tests qui échouent.** Les tests qui ont besoin d'un convertisseur sont sautés avec la raison « ni LibreOffice ni Word » si aucun n'existe. Ils tournent sur le PC de Bigflo.

```python
def test_docx_titres_tableau_image_legende(docx_converti): ...  # Heading 1/2, tableau 2x2 + légende, image 6x4 cm + légende
def test_docx_pages_apres_saut(docx_converti):
    p = [b for b in docx_converti.blocs if b.texte.startswith('Après le saut')]
    assert p[0].page == 2
def test_docx_titres_en_gras_manuel(tmp_path): ...   # ('gras','II. Méthodologie') → titre niveau 1 ; ('gras','2.1 Terrain') → niveau 2
def test_docx_sommaire_ignore(tmp_path): ...
def test_conversion_trop_longue(monkeypatch, tmp_path): ...  # subprocess.run lève TimeoutExpired → ConversionImpossible
def test_aucun_convertisseur(monkeypatch, tmp_path): ...    # shutil.which → None, os.name simulé ≠ 'nt' → ConversionImpossible
def test_extraire_choisit_le_bon_lecteur(tmp_path): ...     # extraire(pdf) passe par extraire_pdf, sans conversion
```

- [ ] **Étapes 2 à 4 :** les tests échouent, puis on écrit le code, puis tous les tests réussissent.
- [ ] **Étape 5 :** commiter avec le message `Extraction : lecture des Word avec pages retrouvées par conversion en PDF`.

---

### Task 5 : structure et plan modèle

**Fichiers :** créer `extraction/structure.py`. Test : `tests/test_extraction_structure.py`.

**Interfaces produites :**
- `@dataclass Partie` avec les champs `titre: str`, `niveau: int`, `premier_bloc: int`, `dernier_bloc: int`, `pages: tuple[int, int]`, `mots: int`, `role: str | None` et `hors_presentation: bool`.
- `@dataclass Structure` avec les champs `type_document: str`, `parties: list[Partie]` et `manquantes: list[str]`. Elle a une méthode `vers_dict()`.
- `PLANS_MODELES: dict[str, list[tuple[str, str, tuple[str, ...]]]]` : pour chaque type, une liste de (rôle, nom affiché, mots-clés en français et en anglais, normalisés). Les quatre plans :
  - **memoire :**
    - introduction (« Introduction » : introduction, introduction generale)
    - cadre (« Revue de littérature » : revue, litterature, cadre theorique, etat de l'art, literature review)
    - methodologie (« Méthodologie » : methodologie, materiel et methode(s), methodes, approche methodologique, methodology, methods)
    - resultats (« Résultats » : resultats, results, analyse des resultats, presentation des resultats)
    - discussion (« Discussion » : discussion, interpretation)
    - conclusion (« Conclusion » : conclusion, conclusion generale, recommandations, perspectives)
  - **stage :**
    - introduction
    - structure (« Présentation de la structure d'accueil » : presentation de l'entreprise, structure d'accueil, l'entreprise, organisme d'accueil, company)
    - activites (« Déroulement du stage » : deroulement, activites, missions, taches, travaux realises, tasks)
    - bilan (« Apports et difficultés » : apports, difficultes, bilan, acquis, lessons)
    - conclusion
  - **expose :** introduction, developpement (« Développement » : toute partie de niveau 1 non reconnue compte comme développement), conclusion.
  - **projet :**
    - contexte (« Contexte et problème » : contexte, probleme, problematique, constat, background)
    - objectifs (« Objectifs » : objectifs, objectives, buts)
    - solution (« Solution proposée » : solution, proposition, approche, concept)
    - moyens (« Moyens et planning » : moyens, budget, planning, calendrier, ressources, plan d'action)
    - conclusion
- `HORS_PRESENTATION` : dedicace, remerciements, sommaire, table des matieres, liste des (figures, tableaux, sigles, abreviations), resume, abstract, bibliographie, references, webographie, annexe(s), glossaire. Les parties concernées restent dans `parties` avec `hors_presentation=True`, mais ne sont jamais comptées comme manquantes. **Résumé et abstract sont gardés** (`hors_presentation=True`) : ils pourront aider l'IA.
- `structurer(doc: DocumentExtrait, type_document: str) -> Structure` :
  - les parties sont découpées sur les titres du **niveau le plus haut présent** (en général 1) ;
  - le texte avant le premier titre forme une partie « Début du document » ;
  - le rôle d'une partie est le premier rôle dont un mot-clé apparaît dans le titre normalisé, numérotation retirée ;
  - `manquantes` contient les noms affichés des rôles du plan modèle qu'aucune partie n'a reçus (sauf `developpement` pour un exposé, qui est rempli dès qu'une partie n'a pas de rôle) ;
  - `mots` compte les mots des blocs de la partie.

- [ ] **Étape 1 : écrire les tests qui échouent.** Les `DocumentExtrait` sont construits directement en code, sans fichier.

```python
def test_memoire_methodologie_manquante():
    s = structurer(doc_titres(['Remerciements', 'Introduction générale', 'I. Revue de la littérature',
                               'II. Résultats', 'III. Discussion', 'Conclusion', 'Bibliographie']), 'memoire')
    assert s.manquantes == ['Méthodologie']
    assert [p.hors_presentation for p in s.parties if p.titre in ('Remerciements', 'Bibliographie')] == [True, True]

def test_anglais_reconnu():
    s = structurer(doc_titres(['Introduction', 'Literature review', 'Methodology', 'Results', 'Discussion', 'Conclusion']), 'memoire')
    assert s.manquantes == []

def test_expose_sans_role_compte_comme_developpement(): ...
def test_stage_structure_d_accueil(): ...
def test_texte_avant_le_premier_titre(): ...    # partie « Début du document »
def test_mots_et_pages_par_partie(): ...
```

- [ ] **Étapes 2 à 4 :** les tests échouent, puis on écrit le code, puis tous les tests réussissent.
- [ ] **Étape 5 :** commiter avec le message `Extraction : découpage en parties et parties manquantes selon le type de document`.

---

### Task 6 : commande de démonstration, README et essai sur de vrais documents

**Fichiers :** créer `extraction/__main__.py`. Modifier `README.md`. Test : `tests/test_extraction_cli.py`.

- **Lancement :** `python -m extraction FICHIER [--type memoire|stage|expose|projet] [--json SORTIE] [--images DOSSIER]`.
- **Affichage :**
  - pages, nombre de blocs par type, pages sans texte ;
  - les titres indentés selon leur niveau, avec leur page ;
  - les parties avec leur rôle et leur nombre de mots ;
  - les parties manquantes.
- **Code de sortie :** 0 si tout va bien. En cas de refus, le code vaut 2 et la commande n'affiche que le message de l'étudiant.
- **Test :** la commande, lancée sur un PDF fabriqué, réussit et écrit un JSON relisible avec `DocumentExtrait.depuis_dict`. Sur un PDF scanné, elle sort avec le code 2.
- **README :** une section « Extraction » qui explique la commande et les refus, en une phrase simple par choix technique.
- **Essai réel (Bigflo) :** Bigflo place 2 ou 3 vrais documents, utilisés avec l'accord de leurs auteurs, dans `documents_etudiants/`, qui est ignoré par git.
  - Je lance la commande sur chacun, puis je compare les titres trouvés avec le sommaire du document.
  - Je note les écarts dans le rapport. Je ne copie jamais de contenu de ces documents dans le dépôt ni dans les tests.
- **Tests :** toute la suite, `.venv\Scripts\python -m pytest -q`, doit réussir.
- **Commit :** avec le message `Extraction : commande de démonstration et README`.
