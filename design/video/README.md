# Vidéo du site : fabrication

La vidéo qui défile sur l'accueil est une présentation PowerPoint (Morph entre 12 plans,
avance automatique) exportée par PowerPoint, puis découpée en images. Le scénario est dans
`scenario.md`. Rien n'est commité de ce qui est généré : tout sort dans `sortie/video/`.

## Refaire la vidéo (Windows, PowerPoint installé)

```powershell
# 1. Images 3D (le « a » sous quatre angles, anneaux, sphère, soies) : environ 2 minutes
.venv\Scripts\python design\video\rendre.py
# 2. Le mot du logo en PNG (blanc et noir), avec le script render_png de la compétence logo-design,
#    vers sortie\video\img\mot_blanc.png et mot_noir.png (1896 x 440)
# 3. Les diapos d'exemple aux couleurs du site : l'exemple de soutenance avec la palette
#    FFFFFF / C8121F / 141010, rendu en images dans sortie\video\exemple_rouge\
# 4. La présentation (sortie\video\site.pptx et plans.json)
.venv\Scripts\python design\video\build.py
# 5. L'export vidéo (1920 x 1080, 30 images/s) : environ 2 minutes
powershell -ExecutionPolicy Bypass -File design\video\exporter_video.ps1 -Pptx sortie\video\site.pptx -Mp4 sortie\video\site.mp4
# 6. Les images pour le site : 12 par seconde, 1600 px (ordinateur) et 800 px (téléphone)
ffmpeg -i sortie\video\site.mp4 -vf "fps=12,scale=1600:-1" -c:v libwebp -quality 72 d_%04d.webp
ffmpeg -i sortie\video\site.mp4 -vf "fps=12,scale=800:-1" -c:v libwebp -quality 65 m_%04d.webp
```

Résultat actuel : 33,8 s de vidéo, 406 images, 12 Mo pour l'ordinateur, 5 Mo pour le téléphone.

## Règles à garder

- Chaque élément s'appelle `!!nom` et existe sur toutes les diapos ; hors jeu, il est garé hors
  cadre du côté le plus proche. C'est ce qui permet à Morph de tout faire glisser.
- Les phrases du site ne sont pas dans la vidéo : elles sont en HTML, posées dans la « zone texte »
  de chaque plan (`plans.json`). Aucun objet ne doit entrer dans ces zones.
- Pas d'animation en boucle infinie : PowerPoint attendrait la fin de chaque boucle avant d'avancer
  (la vidéo passait de 33 s à 88 s).
- Polices de la vidéo : Impact et Segoe UI, présentes sur tout Windows. Le site utilise Anton.
