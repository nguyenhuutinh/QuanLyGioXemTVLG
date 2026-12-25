"""Dọn viền bóng như hau.py rồi xuất webp và biểu tượng cho chon_gio_tv."""
import os, sys, numpy as np
from PIL import Image
GOC = os.path.dirname(os.path.abspath(__file__)); RA = os.path.join(GOC, 'ra_chon', ''); DICH = os.path.join(GOC, '..', 'chon_gio_tv')
def sach(n):
    a = np.asarray(Image.open(RA+n+'.png').convert('RGBA')).astype('f4')/255
    al = a[..., 3]; h, w = al.shape; nen = np.median(np.concatenate([al[0], al[-1], al[:, 0], al[:, -1]]))+.045
    bong = np.clip((al-nen)/(1-nen), 0, 1)*.85; toi = a[..., :3].max(-1) < .02
    yy, xx = np.mgrid[0:h, 0:w]; m = np.minimum.reduce([yy, h-1-yy, xx, w-1-xx])/60.; bong *= np.clip(m, 0, 1)
    a[..., 3] = np.where(toi, bong, al); return Image.fromarray((a*255).round().astype('u1'))
ten = [f[:-4] for f in sorted(os.listdir(RA)) if f.endswith('.png')]
for n in ten: sach(n).save(f'{DICH}/h/{n}.webp', quality=90, method=6)
if {'o1', 'dongho', 'num'} <= set(ten):
    k = sach('o1'); d = sach('dongho').resize((610, 682), Image.LANCZOS); k.alpha_composite(d, (70, 70)); nu = sach('num').resize((101, 101), Image.LANCZOS); k.alpha_composite(nu, (70+255, 70+237))
    k = k.crop((0, 60, 750, 810))
    for t, c in (('icon', 80), ('largeIcon', 130)): k.resize((c, c), Image.LANCZOS).save(f'{DICH}/{t}.png')
print(len(ten), 'hình')
