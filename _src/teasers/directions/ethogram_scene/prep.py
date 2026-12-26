"""A demonstration as world poses of every visual part of its robot and objects, per output frame (table top at z = 0).
ETHOGRAM_VARIANTS = the folder of <variant>/{trajectory.npz,scene.json}, ETHOGRAM_ASSETS = the unpacked release assets."""
import sys,json,os,numpy as np
from kin import *
A=os.environ['ETHOGRAM_ASSETS']+'/';W=os.environ['ETHOGRAM_VARIANTS']+'/'
R=URDF(A+'far-tianji-sharpa-urdf/urdf/far_tianji_marvin/far_dexbot_right_arm_real.urdf')
def lp(x,s=2.5):
    r=int(3*s+.5);k=np.exp(-.5*(np.arange(-r,r+1)/s)**2);k/=k.sum()
    p=np.concatenate([np.repeat(x[:1],r,0),x,np.repeat(x[-1:],r,0)]);return sum(k[i]*p[i:i+len(x)] for i in range(2*r+1))
def cont(q):
    q=q.copy()
    for t in range(1,len(q)):
        if q[t]@q[t-1]<0:q[t]=-q[t]
    return q
def at(x,t):
    t=np.clip(t,0,len(x)-1);i=np.minimum(t.astype(int),len(x)-2);a=(t-i).reshape(-1,*[1]*(x.ndim-1));return x[i]*(1-a)+x[i+1]*a
def quat(M):
    # rotation matrices -> wxyz, via the eigen form (robust everywhere)
    m=M[:,:3,:3];K=np.zeros((len(m),4,4))
    a=m;K[:,0,0]=a[:,0,0]+a[:,1,1]+a[:,2,2]
    K[:,0,1]=K[:,1,0]=a[:,2,1]-a[:,1,2];K[:,0,2]=K[:,2,0]=a[:,0,2]-a[:,2,0];K[:,0,3]=K[:,3,0]=a[:,1,0]-a[:,0,1]
    K[:,1,1]=a[:,0,0]-a[:,1,1]-a[:,2,2];K[:,2,2]=a[:,1,1]-a[:,0,0]-a[:,2,2];K[:,3,3]=a[:,2,2]-a[:,0,0]-a[:,1,1]
    K[:,1,2]=K[:,2,1]=a[:,0,1]+a[:,1,0];K[:,1,3]=K[:,3,1]=a[:,0,2]+a[:,2,0];K[:,2,3]=K[:,3,2]=a[:,1,2]+a[:,2,1]
    return np.linalg.eigh(K)[1][:,:,3]
LOOP={'stir-loop_stir-t45-v01':(225,268,5)}   # recorded stirring too short for the take: after frame b go on from frame a, n bridging steps
def looped(z,v,reps=8):
    """the demonstration with its last circle repeated; the short gap from b back to a is a cubic that keeps position and speed"""
    a,b,n=LOOP[v];N=len(z['t']);o={k:z[k] for k in z.files};u=(np.arange(1,n)/n)
    for k,x in o.items():
        if x.ndim==0 or len(x)!=N or not(k=='t' or k=='robot_qpos' or k.startswith(('object_pose/','joint_pos/'))): continue
        x=x.astype(float);w=u.reshape(-1,*[1]*(x.ndim-1));q0,q1=x[b],x[a].copy();v0=(x[b]-x[b-2])/2*n;v1=(x[a+2]-x[a])/2*n
        if k.startswith('object_pose/') and q0[3:]@q1[3:]<0: q1[3:]*=-1;v1[3:]*=-1
        g=(2*w**3-3*w**2+1)*q0+(w**3-2*w**2+w)*v0+(3*w**2-2*w**3)*q1+(w**3-w**2)*v1
        o[k]=np.concatenate([x[:b+1],*[g,x[a:b+1]]*reps])
    o['t']=np.arange(len(o['t']))/float(z['fps']);return o
def build(v,start,secs,fps):
    z=np.load(W+v+'/trajectory.npz')
    if v in LOOP: z=looped(z,v)
    s=json.load(open(W+v+'/scene.json'))
    tt=(start+np.arange(round(secs*fps))/fps)*float(z['fps'])
    def tr(p): 
        p=np.asarray(p,float);return pose(np.concatenate([at(lp(p[:,:3]),tt),at(lp(cont(p[:,3:])),tt)],1))
    q=at(lp(z['robot_qpos'].astype(float)),tt);b=np.tile(np.eye(4),(len(tt),1,1));b[:,2,3]=-.7
    f=R.fk(dict(zip(z['robot_joint_names'],q.T)),b);parts=[];M=[]
    for p in R.visuals: parts.append(dict(p,group='robot'));M.append(f[p['link']]@np.array(p['origin']))
    for n,o in s['objects'].items():
        up=(o.get('asset_files') or {}).get('urdf')
        if not up: print('NO URDF',v,n,o.get('asset'),o.get('kind'));continue
        u=URDF(A+up);sc=np.array(o.get('scale') or [1,1,1],float).ravel();sc=np.resize(sc,3)
        pre=f'joint_pos/{n}/';qq={k[len(pre):]:at(lp(z[k].astype(float).reshape(len(z['t']))),tt) for k in z if k.startswith(pre)}
        g=u.fk(qq,tr(z['object_pose/'+n]),sc[0])
        for p in u.visuals:
            O=np.array(p['origin']);O[:3,3]*=sc;parts.append(dict(p,group=n,asset=o['asset'],objscale=sc.tolist()));M.append(g[p['link']]@O)
    M=np.array(M);loc=M[:,:,:3,3];Q=np.array([quat(m) for m in M])
    return parts,loc.astype('f4'),Q.astype('f4'),dict(table=s['table'],dur=len(z['t'])/float(z['fps']))
