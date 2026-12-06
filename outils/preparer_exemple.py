"""Crée les médias de l'exemple fictif : 4 images de texture et une courte vidéo.

Tout est calculé ici (aucune image ni vidéo de tiers). Les images sont
légendées « illustration » dans l'exemple : ce ne sont pas des photos réelles.
Usage : python outils/preparer_exemple.py
"""
import os
import subprocess
import sys

import numpy as np
from PIL import Image

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
from generateur.objets3d import preparer  # noqa: E402
from generateur.palette import Palette  # noqa: E402

OUT = os.path.join(RACINE, 'exemples', 'medias')


def texture(nom, graine, w=1200, h=900):
    r = np.random.default_rng(graine)
    x, y = np.meshgrid(np.linspace(0, 1, w), np.linspace(0, 1, h))
    v = .5 + .5 * np.sin((x * np.cos(graine) + y * np.sin(graine) + .04 * np.sin(y * 9 + graine)) * 90)
    n = np.asarray(Image.fromarray((r.random((90, 120)) * 255).astype('uint8')).resize((w, h), Image.BICUBIC)) / 255
    c = np.array([.03, .22, .11]) + (v ** 2)[..., None] * np.array([.2, .55, .12]) + (n - .5)[..., None] * .18
    Image.fromarray((np.clip(c, 0, 1) * 255).astype('uint8')).save(os.path.join(OUT, nom), quality=86)


def video(pal):
    sortie = os.path.join(OUT, 'demo.mp4')
    if os.path.exists(sortie):
        return
    anneau = preparer(pal)['anneau']
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'lavfi', '-i', 'color=c=0xEEF8F0:s=1280x720:d=6',
                    '-loop', '1', '-i', anneau, '-filter_complex',
                    '[1]scale=460:460,format=rgba,rotate=t*0.9:c=none:ow=560:oh=560[r];'
                    '[0][r]overlay=(W-w)/2:(H-h)/2:shortest=1,format=yuv420p',
                    '-t', '6', '-r', '25', '-c:v', 'libx264', '-crf', '28', sortie], check=True)


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    for i in range(1, 5):
        texture(f'illustration{i}.jpg', i)
    video(Palette('FFFFFF', '0A9D52', '06331D'))
    print('Médias prêts dans', OUT)
