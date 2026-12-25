import bpy, math, sys, os
from mathutils import Vector
GOC=os.path.dirname(os.path.abspath(__file__)); RA=os.path.join(GOC,'ra','')
PHONG=os.environ.get('PHONG',os.path.join(GOC,'phong.ttf'))      # font Baloo 2, tải riêng (OFL)
os.makedirs(RA,exist_ok=True)
chi=set(sys.argv[1:])          # chỉ vẽ những hình được nêu, không nêu thì vẽ hết
NGHIENG=math.radians(24)

def sach():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene; s.render.engine='CYCLES'; s.cycles.device='CPU'; s.cycles.samples=80; s.cycles.use_denoising=True
    s.cycles.max_bounces=5; s.render.film_transparent=True; s.view_settings.view_transform='Standard'
    s.render.image_settings.file_format='PNG'; s.render.image_settings.color_mode='RGBA'
    w=bpy.data.worlds.new('w'); s.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.75,.83,1,1); w.node_tree.nodes['Background'].inputs[1].default_value=.42
    def den(vt,cx,cn,mau):
        l=bpy.data.lights.new('l','AREA'); l.energy=cn; l.size=cx; l.color=mau; o=bpy.data.objects.new('l',l); s.collection.objects.link(o)
        o.location=vt; o.rotation_euler=(-Vector(vt)).to_track_quat('-Z','Y').to_euler()
    den((-2.6,3.6,5.2),2.6,330,(1,.96,.9)); den((3.6,1.2,3.2),1.6,75,(.8,.88,1)); den((0,-4.5,2.4),2.5,42,(1,.85,.8))
    return s

def hex_(h):
    c=[int(h[i:i+2],16)/255 for i in (0,2,4)]; return [((x+.055)/1.055)**2.4 if x>.04045 else x/12.92 for x in c]+[1]

def mat(h,nham=.28,bong=.6,ss=.0):
    m=bpy.data.materials.new('m'); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=hex_(h)
    b.inputs['Roughness'].default_value=nham; b.inputs['Coat Weight'].default_value=bong; b.inputs['Coat Roughness'].default_value=.12
    if ss: b.inputs['Subsurface Weight'].default_value=ss; b.inputs['Subsurface Radius'].default_value=(.08,.05,.04)
    return m

def chup(s,ten,w,h,san=0,bong=True):
    if bong:
        bpy.ops.mesh.primitive_plane_add(size=30,location=(0,0,san)); bpy.context.object.is_shadow_catcher=True
    c=bpy.data.cameras.new('c'); c.type='ORTHO'; c.ortho_scale=max(w,h)/100; o=bpy.data.objects.new('c',c); s.collection.objects.link(o); s.camera=o
    o.location=(0,-12*math.sin(NGHIENG),12*math.cos(NGHIENG)); o.rotation_euler=(NGHIENG,0,0)
    s.render.resolution_x=int(w*1.5); s.render.resolution_y=int(h*1.5); s.render.filepath=RA+ten+'.png'; bpy.ops.render.render(write_still=True)

def chu(s,t,co,mau,day=.07):
    c=bpy.data.curves.new('t','FONT'); c.body=t; c.font=bpy.data.fonts.load(PHONG); c.size=co; c.align_x='CENTER'
    k=co/.78; c.extrude=day*k; c.bevel_depth=.034*k; c.bevel_resolution=8; c.offset=-.02*k; c.resolution_u=24; c.space_character=1.06
    o=bpy.data.objects.new('t',c); s.collection.objects.link(o); o.location=(0,-.24*k,(day+.034)*k); c.materials.append(mau)
    # chuyển sang khối lưới rồi nặn lại: hết nếp gấp ở góc chữ, bề mặt mềm như đất nặn
    bpy.context.view_layer.objects.active=o; o.select_set(True); bpy.ops.object.convert(target='MESH'); o=bpy.context.object
    r=o.modifiers.new('r','REMESH'); r.mode='VOXEL'; r.voxel_size=.0075*k; r.use_smooth_shade=True
    m=o.modifiers.new('s','SMOOTH'); m.factor=.5; m.iterations=9; o.select_set(False); return o

def tam(s,w,h,mau,day=.09,vat=.075,z=0):
    r=h/2-vat; x=w/2-vat-r; cu=bpy.data.curves.new('p','CURVE'); cu.dimensions='2D'; cu.fill_mode='BOTH'; sp=cu.splines.new('POLY'); N=40; ds=[]
    for i in range(N+1): a=-math.pi/2+math.pi*i/N; ds.append((x+r*math.cos(a),r*math.sin(a)))
    for i in range(N+1): a=math.pi/2+math.pi*i/N; ds.append((-x+r*math.cos(a),r*math.sin(a)))
    sp.points.add(len(ds)-1)
    for p,(a,b) in zip(sp.points,ds): p.co=(a,b,0,1)
    sp.use_cyclic_u=True; cu.extrude=day; cu.bevel_depth=vat; cu.bevel_resolution=8; o=bpy.data.objects.new('p',cu); s.collection.objects.link(o); o.location.z=z+day+vat; cu.materials.append(mau)

def lam(ten,ham):
    if chi and not any(ten.startswith(c) for c in chi): return
    ham(sach(),ten); print('xong',ten,flush=True)

for bo,m in (('t','FFF6E6'),):
    for i,k in enumerate('0123456789:'):
        lam(f'{bo}{"c" if k==":" else k}',lambda s,t:(chu(s,k,.92,mat(m,.3,.7,.12)),chup(s,t,84,104)))
lam('phut',lambda s,t:(chu(s,'phút',.46,mat('FFF6E6',.3,.7,.1)),chup(s,t,140,96)))
lam('hetgio',lambda s,t:(chu(s,'Hết giờ',.6,mat('FFF6E6',.3,.7,.1)),chup(s,t,270,116)))
for t,m in (('nen0','20256A'),('nen2','D9372B')):
    lam(t,lambda s,n:(tam(s,3.0,.86,mat(m,.33,.55)),chup(s,n,380,170)))

def dong_ho(s,ten):
    do=mat('FF6A4D',.27,.8); vang=mat('FFC533',.22,.9); kem=mat('FFF7E8',.5,.2); toi=mat('4A3550',.35,.5)
    def tru(r,d,vt,m,vat=.05,quay=(0,0,0)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=96,radius=r,depth=d,location=vt,rotation=quay); o=bpy.context.object
        b=o.modifiers.new('b','BEVEL'); b.width=vat; b.segments=8; o.data.materials.append(m); bpy.ops.object.shade_smooth(); return o
    def cau(r,vt,tl,m,quay=(0,0,0)):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=64,ring_count=32,radius=r,location=vt,rotation=quay); o=bpy.context.object; o.scale=tl; o.data.materials.append(m); bpy.ops.object.shade_smooth(); return o
    for x in (-1,1):
        tru(.06,.26,(x*.26,-.41,.07),toi,.035,(math.pi/2,0,x*.5))              # chân
        cau(.17,(x*.29,.40,.2),(1,.78,.95),vang,(0,0,-x*.62)); cau(.04,(x*.355,.505,.2),(1,1,1),toi)
    tru(.028,.2,(0,.47,.2),toi,.01,(math.pi/2,0,0)); cau(.06,(0,.575,.2),(1,.8,.8),toi)
    tru(.45,.30,(0,0,.17),do,.11)
    bpy.ops.mesh.primitive_torus_add(major_radius=.375,minor_radius=.042,major_segments=96,minor_segments=24,location=(0,0,.315)); o=bpy.context.object; o.data.materials.append(do); bpy.ops.object.shade_smooth()
    tru(.36,.02,(0,0,.315),kem,.005)
    chup(s,ten,170,190)
lam('dongho',dong_ho)
def num(s,ten):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=24,radius=.06,location=(0,0,.03)); o=bpy.context.object; o.scale=(1,1,.7); o.data.materials.append(mat('4A3550',.3,.7)); bpy.ops.object.shade_smooth(); chup(s,ten,28,28)
lam('num',num)
