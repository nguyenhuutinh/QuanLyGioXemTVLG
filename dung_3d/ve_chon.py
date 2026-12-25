"""Hình 3D cho bảng chọn giờ YouTube: dùng lại chất liệu, đèn và chữ của ve.py, vẽ to gấp đôi."""
import os, sys
CHI = set(sys.argv[1:]); sys.argv = [sys.argv[0], '@']      # '@': nạp ve.py mà không vẽ gì
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, math, ve
ve.RA = os.path.join(ve.GOC, 'ra_chon', ''); os.makedirs(ve.RA, exist_ok=True); ve.chi = CHI
sach0 = ve.sach
def sach():
    s = sach0(); s.render.resolution_percentage = 200; s.cycles.samples = 32; return s
ve.sach = sach

def khoi(s, w, h, r, mau, day=.16, vat=.13):
    x, y, r = w/2-vat-r, h/2-vat-r, r; ds = []
    for cx, cy, a0 in ((x, y, 0), (-x, y, 90), (-x, -y, 180), (x, -y, 270)):
        for i in range(25): a = math.radians(a0+90*i/24); ds.append((cx+r*math.cos(a), cy+r*math.sin(a)))
    cu = bpy.data.curves.new('k', 'CURVE'); cu.dimensions = '2D'; cu.fill_mode = 'BOTH'; sp = cu.splines.new('POLY')
    sp.points.add(len(ds)-1)
    for p, (a, b) in zip(sp.points, ds): p.co = (a, b, 0, 1)
    sp.use_cyclic_u = True; cu.extrude = day; cu.bevel_depth = vat; cu.bevel_resolution = 10
    o = bpy.data.objects.new('k', cu); s.collection.objects.link(o); o.location.z = day+vat; cu.materials.append(mau)

for t, m in (('o0', '3B43B4'), ('o1', '0E9A78')):
    ve.lam(t, lambda s, n: (khoi(s, 2.1, 2.5, .36, ve.mat(m, .4, .45)), ve.chup(s, n, 250, 290)))
ve.lam('dongho', ve.dong_ho); ve.lam('num', ve.num)
kem = lambda: ve.mat('FFF6E6', .3, .7, .12)
for k in '0123456789':
    ve.lam('t'+k, lambda s, t: (ve.chu(s, k, .92, kem()), ve.chup(s, t, 84, 104)))
ve.lam('tphut', lambda s, t: (ve.chu(s, 'phút', .46, kem()), ve.chup(s, t, 140, 96)))
