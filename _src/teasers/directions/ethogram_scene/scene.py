"""Builds and renders the scene tour.py describes, in Blender 3.3 (Cycles): blender -b --factory-startup -P scene.py -- cfg.json"""
import bpy,sys,json,os,math,time,numpy as np
from mathutils import Matrix,Quaternion,Vector
C=json.load(open(sys.argv[sys.argv.index('--')+1]))
blend=C.get('blend');cached=bool(blend and os.path.exists(blend))
if cached: bpy.ops.wm.open_mainfile(filepath=blend)
else: bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene;col=sc.collection
def mat(name,rgb,rough=.5,metal=0,alpha=1):
    m=bpy.data.materials.get(name)
    if m: return m
    m=bpy.data.materials.new(name);m.use_nodes=True;b=m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*rgb,1);b.inputs['Roughness'].default_value=rough;b.inputs['Metallic'].default_value=metal
    b.inputs['Specular'].default_value=.35
    if alpha<1: b.inputs['Alpha'].default_value=max(alpha,.25)
    return m
def smooth(me):
    me.polygons.foreach_set('use_smooth',[True]*len(me.polygons));me.use_auto_smooth=True;me.auto_smooth_angle=math.radians(35)
def stl(path):
    raw=open(path,'rb').read();n=int(np.frombuffer(raw[80:84],'<u4')[0])
    assert len(raw)>=84+50*n,path
    a=np.frombuffer(raw,dtype=np.dtype([('n','<f4',3),('v','<f4',(3,3)),('a','<u2')]),count=n,offset=84)['v'].reshape(-1,3)
    u,i=np.unique(np.round(a,7 if np.abs(a).max()<5 else 4),axis=0,return_inverse=True);i=i.reshape(-1,3)
    i=i[(i[:,0]!=i[:,1])&(i[:,1]!=i[:,2])&(i[:,0]!=i[:,2])]
    me=bpy.data.meshes.new(os.path.basename(path));me.from_pydata(u.tolist(),[],i.tolist());me.validate();me.update();return me
def obj(path):
    before=set(bpy.data.objects);bpy.ops.wm.obj_import(filepath=path,forward_axis='Y',up_axis='Z')
    new=[o for o in bpy.data.objects if o not in before]
    for o in new: o.select_set(True)
    if len(new)>1:
        bpy.context.view_layer.objects.active=new[0];bpy.ops.object.join();new=[bpy.context.view_layer.objects.active]
    o=new[0];o.data.transform(o.matrix_world);me=o.data;bpy.data.objects.remove(o);return me
cache={}
def lift(m):
    '''the original renderer's tone mapping lifts saturated colours: do the same in the albedo'''
    if not m or not m.use_nodes or m.get('lifted'): return
    m['lifted']=1;nt=m.node_tree;b=nt.nodes.get('Principled BSDF')
    if not b: return
    i=b.inputs['Base Color']
    if i.is_linked:
        src=i.links[0].from_socket;g=nt.nodes.new('ShaderNodeGamma');g.inputs[1].default_value=.8;nt.links.new(src,g.inputs[0]);nt.links.new(g.outputs[0],i)
    else:
        c=list(i.default_value)[:3];e=.64 if max(c)>.15 else .92;i.default_value=(*[x**e for x in c],1)
def decimate(me,target):
    n=len(me.polygons)
    if n<=target: return me
    o=bpy.data.objects.new('d',me);col.objects.link(o);m=o.modifiers.new('d','DECIMATE');m.ratio=target/n
    dg=bpy.context.evaluated_depsgraph_get();r=bpy.data.meshes.new_from_object(o.evaluated_get(dg),depsgraph=dg);bpy.data.objects.remove(o);return r
def robotcolor(p):
    r=p['rgba'] or [.7]*4
    if r[1]>.9 and r[0]<.3: return mat('elastomer',(.12,.75,.2),.5)
    if r[0]<.3: return mat('qc',(.06,.06,.06),.5)
    return mat('shell',(.72,.73,.75) if r[2]>.9 else (.78,.78,.77),.42)
def mesh(p,lod):
    key=(p.get('file') or json.dumps(p['dims']),p['kind'],tuple(p.get('scale',[1])),tuple(p.get('objscale',[1])),str(p['rgba']),lod)
    if key in cache: return cache[key]
    if p['kind']=='mesh':
        f=p['file'];me=stl(f) if f.lower().endswith('.stl') else obj(f)
        me.transform(Matrix.Diagonal((*p['scale'],1)))
    else:
        import bmesh
        bm=bmesh.new();d=p['dims']
        if p['kind']=='box': bmesh.ops.create_cube(bm,size=1);bm.transform(Matrix.Diagonal((*d['size'],1)))
        elif p['kind']=='cylinder': bmesh.ops.create_cone(bm,cap_ends=True,segments=48,radius1=d['radius'][0],radius2=d['radius'][0],depth=d['length'][0])
        else: bmesh.ops.create_uvsphere(bm,u_segments=32,v_segments=16,radius=d['radius'][0])
        me=bpy.data.meshes.new('prim');bm.to_mesh(me);bm.free()
    if p.get('objscale'): me.transform(Matrix.Diagonal((*p['objscale'],1)))
    if lod: me=decimate(me,C.get('lod_robot',4000) if p['group']=='robot' else C.get('lod_obj',12000))
    smooth(me)
    if p['group']=='robot': me.materials.clear();me.materials.append(robotcolor(p))
    else:
        ok=[m for m in me.materials if m]
        tex=any(n.type=='TEX_IMAGE' and n.image and n.image.size[0] for m in ok if m.use_nodes for n in m.node_tree.nodes)
        if not tex and p['rgba'] and len(set(m.name.split('.')[0] for m in ok))<2:
            me.materials.clear();r=p['rgba'];me.materials.append(mat('c%s'%[round(x,3) for x in r],[pow(x,C.get('objgamma',1.)) for x in r[:3]],.45,0,r[3]))
        for m in me.materials:
            if m and m.use_nodes:
                b=m.node_tree.nodes.get('Principled BSDF')
                if b and not b.inputs['Metallic'].is_linked: b.inputs['Metallic'].default_value=min(b.inputs['Metallic'].default_value,.3);b.inputs['Roughness'].default_value=max(.4,b.inputs['Roughness'].default_value)
                for n in m.node_tree.nodes:
                    if n.type=='TEX_IMAGE' and n.image and lod and max(n.image.size)>512:
                        s=512/max(n.image.size);n.image.scale(max(1,int(n.image.size[0]*s)),max(1,int(n.image.size[1]*s)))
    if not any(me.materials):      # no colour anywhere in the asset: the original renderer's default grey
        me.materials.clear();me.materials.append(mat('nocolour',(.075,.075,.078),.4))
    if p['group']!='robot':
        for m in me.materials: lift(m)
    cache[key]=me;return me
t0=time.time();parts=[]
import bmesh
def box(name,size,loc,m):
    if cached: return
    me=bpy.data.meshes.get(name)
    if not me:
        bm=bmesh.new();bmesh.ops.create_cube(bm,size=1);bm.transform(Matrix.Diagonal((*size,1)))
        bmesh.ops.bevel(bm,geom=bm.edges[:],offset=.004,segments=2,affect='EDGES');me=bpy.data.meshes.new(name);bm.to_mesh(me);bm.free();me.materials.append(m)
    o=bpy.data.objects.new(name,me);o.location=loc;col.objects.link(o)
if not cached:      # meshes first, while the scene is empty: import operators slow down with the object count
    for st in C['stations']:
        for p in json.load(open(f"{C['prep']}/{st['v']}.json"))['parts']: mesh(p,st.get('lod',1))
    print('MESHES',round(time.time()-t0,1),'s',flush=True)
tm=mat('table',C.get('table_rgb',(.74,.72,.66)),.5)
for st in C['stations']:
    d=json.load(open(f"{C['prep']}/{st['v']}.json"));z=np.load(f"{C['prep']}/{st['v']}.npz");off=np.array([st['x'],st['y'],0.])
    t=d['table'];cx,cy=t['center_xy_m'];sx,sy,sz=t['size_m']
    box('table_%g'%sz,(sx,sy,sz),(cx+off[0],cy+off[1],-sz/2),tm)
    for a in(-1,1):
        for b in(-1,1): box('leg',(.04,.04,.66),(cx+off[0]+a*(sx/2-.05),cy+off[1]+b*(sy/2-.05),-.37),tm)
    for i,p in enumerate(d['parts']):
        o=bpy.data.objects.new('P%05d'%len(parts),mesh(p,st.get('lod',1))) if not cached else bpy.data.objects['P%05d'%len(parts)];o.rotation_mode='QUATERNION';cached or col.objects.link(o)
        parts.append((o,z['loc'][i]+off,z['quat'][i]))
if not cached:
    me=bpy.data.meshes.new('floor');s=300;me.from_pydata([(-s,-s,-.7),(s,-s,-.7),(s,s,-.7),(-s,s,-.7)],[],[(0,1,2,3)]);me.materials.append(mat('floor',C.get('floor_rgb',(.62,.58,.53)),.85));col.objects.link(bpy.data.objects.new('floor',me))
    if blend: bpy.ops.wm.save_as_mainfile(filepath=blend,compress=False)
for m in bpy.data.materials:      # broken texture references in two assets
    if not m.use_nodes: continue
    for n in [n for n in m.node_tree.nodes if n.type=='TEX_IMAGE']:
        p=bpy.path.abspath(n.image.filepath) if n.image else ''
        if os.path.exists(p): continue
        alt=os.path.splitext(p)[0]+'.png'
        if p and os.path.exists(alt): n.image=bpy.data.images.load(alt,check_existing=True);continue
        m.node_tree.nodes.remove(n)
        g=[x for x in m.node_tree.nodes if x.type=='GAMMA']
        for x in g:
            if not x.inputs[0].is_linked: x.inputs[0].default_value=(.5,.51,.53,1)
bpy.data.materials['floor'].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(*C.get('floor_rgb',(.62,.58,.53)),1)   # floor override, also for a cached scene
w=bpy.data.worlds.new('w');sc.world=w;w.use_nodes=True;w.node_tree.nodes['Background'].inputs[0].default_value=(1,.985,.96,1);w.node_tree.nodes['Background'].inputs[1].default_value=C.get('sky',.62)
L=bpy.data.lights.new('sun','SUN');L.energy=C.get('sun',2.0);L.angle=math.radians(9);L.color=(1,.97,.92);lo=bpy.data.objects.new('sun',L);lo.rotation_euler=Vector(C.get('sundir',(-.45,-.5,-1.1))).to_track_quat('-Z','Y').to_euler();col.objects.link(lo)
cam=bpy.data.cameras.new('c');co=bpy.data.objects.new('c',cam);col.objects.link(co);sc.camera=co;cam.sensor_width=20.955;cam.lens=C.get('lens',28);cam.clip_start=.02;cam.clip_end=500
r=sc.render;r.resolution_x,r.resolution_y=C.get('size',[1280,720]);r.resolution_percentage=100;r.image_settings.file_format='PNG'
sc.view_settings.view_transform='Standard';sc.view_settings.exposure=C.get('exposure',0)
r.engine='CYCLES';cy=sc.cycles;cy.samples=C.get('samples',48);cy.use_adaptive_sampling=True;cy.adaptive_threshold=.02;cy.use_denoising=True;cy.denoiser='OPENIMAGEDENOISE';cy.max_bounces=4;cy.diffuse_bounces=2;cy.transparent_max_bounces=6;cy.caustics_reflective=cy.caustics_refractive=False
r.use_persistent_data=True;r.threads_mode='AUTO'
pr=bpy.context.preferences.addons['cycles'].preferences;pr.compute_device_type='METAL';pr.get_devices()
for d in pr.devices: d.use=d.type=='METAL'
cy.device='GPU'
print('BUILD',len(parts),'objects',sum(len(m.polygons) for m in cache.values()),'faces in',len(cache),'meshes',round(time.time()-t0,1),'s',flush=True)
os.makedirs(C['out'],exist_ok=True)
for f in C['frames']:
    out=f"{C['out']}/{f:04d}.png"
    if os.path.exists(out) and not C.get('force'): continue
    t=time.time()
    for o,l,q in parts:
        k=min(f,len(l)-1);o.location=l[k];o.rotation_quaternion=q[k]
    eye,tgt=(Vector(x) for x in C['cam'][f] );co.location=eye;co.rotation_euler=(tgt-eye).to_track_quat('-Z','Y').to_euler()
    r.filepath=out;bpy.ops.render.render(write_still=True);print('FRAME',f,round(time.time()-t,1),'s',flush=True)
