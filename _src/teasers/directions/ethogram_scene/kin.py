"""URDF visuals and forward kinematics over whole trajectories (numpy only)."""
import numpy as np, xml.etree.ElementTree as ET, os
def fl(s,n=3): return np.array([float(x) for x in s.split()]) if s else np.zeros(n)
def rpy(r):
    cr,cp,cy=np.cos(r);sr,sp,sy=np.sin(r)
    return np.array([[cy*cp,cy*sp*sr-sy*cr,cy*sp*cr+sy*sr],[sy*cp,sy*sp*sr+cy*cr,sy*sp*cr-cy*sr],[-sp,cp*sr,cp*cr]])
def org(e):
    M=np.eye(4)
    if e is not None: M[:3,:3]=rpy(fl(e.get('rpy')));M[:3,3]=fl(e.get('xyz'))
    return M
def axang(a,q):
    a=a/np.linalg.norm(a);K=np.array([[0,-a[2],a[1]],[a[2],0,-a[0]],[-a[1],a[0],0]])
    q=np.asarray(q)[:,None,None];M=np.tile(np.eye(4),(len(q),1,1));M[:,:3,:3]=np.eye(3)+np.sin(q)*K+(1-np.cos(q))*(K@K);return M
def pose(p):
    p=np.asarray(p,float);w,x,y,z=(p[:,3:]/np.linalg.norm(p[:,3:],axis=1,keepdims=True)).T
    M=np.tile(np.eye(4),(len(p),1,1));M[:,:3,3]=p[:,:3]
    M[:,:3,:3]=np.stack([1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w),2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w),2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)],-1).reshape(-1,3,3)
    return M
class URDF:
    def __init__(s,path):
        r=ET.parse(path).getroot();s.path=path;d=os.path.dirname(path)
        gm={m.get('name'):m for m in r.findall('material') if m.get('name')}
        s.links=[l.get('name') for l in r.findall('link')];s.visuals=[]
        for l in r.findall('link'):
            for v in l.findall('visual'):
                g=v.find('geometry');m=g.find('mesh');mt=v.find('material');rgba=None
                if mt is not None:
                    c=mt.find('color')
                    if c is None and mt.get('name') in gm: c=gm[mt.get('name')].find('color')
                    if c is not None: rgba=[float(x) for x in c.get('rgba').split()]
                e=dict(link=l.get('name'),name=v.get('name'),origin=org(v.find('origin')).tolist(),rgba=rgba)
                if m is not None:
                    e.update(kind='mesh',file=os.path.normpath(os.path.join(d,m.get('filename'))),scale=fl(m.get('scale')).tolist() if m.get('scale') else [1,1,1])
                else:
                    c=[x for x in g][0]; e.update(kind=c.tag,dims={k:fl(x).tolist() for k,x in c.attrib.items()})
                s.visuals.append(e)
        s.joints=[dict(name=j.get('name'),type=j.get('type'),parent=j.find('parent').get('link'),child=j.find('child').get('link'),o=org(j.find('origin')),axis=fl(j.find('axis').get('xyz')) if j.find('axis') is not None else np.array([1.,0,0])) for j in r.findall('joint')]
        ch={j['child'] for j in s.joints};s.root=[l for l in s.links if l not in ch][0]
    def fk(s,q,root,scale=1.0):
        """q: name->(T,), root (T,4,4)"""
        T=len(root);out={s.root:root};todo=list(s.joints)
        while todo:
            n=len(todo)
            for j in list(todo):
                if j['parent'] in out:
                    M=np.tile(np.eye(4),(T,1,1));o=j['o'].copy();o[:3,3]*=scale
                    if j['name'] in q:
                        if j['type']=='prismatic': M[:,:3,3]=np.outer(q[j['name']],j['axis'])*scale
                        elif j['type']!='fixed': M=axang(j['axis'],q[j['name']])
                    out[j['child']]=out[j['parent']]@o@M;todo.remove(j)
            assert len(todo)<n
        return out
