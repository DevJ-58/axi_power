"""Assemble les rendus en planches de 4 diapos (2 x 2) pour la relecture.
Usage : python outils/planches.py sortie/rendu sortie/planches"""
import glob, os, sys
from PIL import Image, ImageDraw
src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
fs = sorted(glob.glob(os.path.join(src, 'diapo_*.png')))
for k in range(0, len(fs), 4):
    pl = Image.new('RGB', (1290, 730), (120, 120, 120))
    for j, f in enumerate(fs[k:k + 4]):
        im = Image.open(f).convert('RGB').resize((640, 360))
        ImageDraw.Draw(im).text((6, 4), os.path.basename(f)[6:8], fill=(255, 0, 0))
        pl.paste(im, (5 + (j % 2) * 645, 5 + (j // 2) * 365))
    pl.save(os.path.join(out, f'planche_{k // 4 + 1}.png'))
print('ok')
