"""The Robot Data Engines card's Ethogram clip: 144 simulated demonstrations replayed in one room, a table and a robot each.
One take: four close-ups along a row (cut, pour, sweep, stir), then the camera pulls back over the floor.

usage: python3 tour.py <Ethogram multiview_work dir (variants/<variant>/{trajectory.npz,scene.json})>
       <dir with the Ethogram release's unpacked assets (ic_toy/, far-tianji-sharpa-urdf/)> <work dir> <out.mp4>
env BLENDER=<blender 3.3>. 537 frames at 1280x720, about 5 s each on an M1 Pro. Rerunning goes on from the frames already
there; after changing the shots, clear the work dir's frames/ and scene.blend.
"""
import json,random,math,os,subprocess,sys,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))   # -I leaves this folder off the path
sys.argv+=['']*(5-len(sys.argv));DATA,ASSETS,WORK,OUT=(os.path.abspath(a) for a in sys.argv[1:5])
os.environ.update(ETHOGRAM_VARIANTS=f'{DATA}/variants',ETHOGRAM_ASSETS=ASSETS)
from concurrent.futures import ProcessPoolExecutor
import prep
FPS=30;PX,PY=1.7,1.4;ROWS=COLS=12;HR=4
P=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'picks.txt')).read().split()   # 144 demonstrations, the predicates in turn
# variant, clip start (s), column, target (table frame), distance, azimuth, elevation, shown from, to (s)
SHOTS=[('cut-chop_down-t40-v13',12.2,4,(.531,-.366,.031),.665,-9.6,30.2,0,2.0),
       ('pour-into_receptacle-t01-v31',9.1,5,(.60,-.21,.085),.70,20,27,3.3,5.1),
       ('sweep-off_edge_into_receiver-t50-v09',6.7,6,(.56,.12,.11),.84,-14,33,6.4,8.2),
       ('stir-on_support-t222-v05',1.25,7,(.565,-.36,.115),.72,-28,30,9.5,11.0)]
PULL=6.4;SECS=SHOTS[-1][-1]+PULL+.5
END=dict(t=(-1.5,-1.25,0),d=10.8,az=-14,el=44)
FIX={s[0]:s for s in SHOTS}
def start(v):
    if v in FIX: return FIX[v][1]
    n=len(np.load(prep.W+v+'/trajectory.npz')['t'])/20;r=random.Random(v)
    return r.uniform(0,n-SECS) if n>SECS+2 else n-SECS-r.uniform(0,min(3,.3*n))
def one(v):
    a,l,q,m=prep.build(v,start(v),SECS,FPS);np.savez(f'{WORK}/poses/{v}.npz',loc=l,quat=q);json.dump(dict(parts=a,**m),open(f'{WORK}/poses/{v}.json','w'))
ease=lambda u:(lambda u:u*u*u*(u*(6*u-15)+10))(min(max(u,0),1))
def cam(t):
    """target, log distance, azimuth, elevation: each shot drifts slowly; shots blend with a rise in between"""
    def shot(k):
        s=SHOTS[k];w=2*math.tanh((t-(s[7]+s[8])/2)/2)
        return np.array([*(np.array(s[3])+[0,(s[2]-6)*PY,0]),math.log(s[4])-.025*w,s[5]+2.5*w*(1 if s[5]<0 else -1),s[6]+.8*w])
    p=shot(0);lift=0
    for k in range(1,len(SHOTS)):
        a,b=SHOTS[k-1][8],SHOTS[k][7];w=ease((t-a)/(b-a));p=p*(1-w)+shot(k)*w;lift+=16*(w*(1-w))**2
    p[3]+=.62*lift;p[5]+=9*lift
    u=min(max((t-SHOTS[-1][8])/PULL,0),1);u=u*u*(3-2*u);d0=math.exp(p[3]);d=d0*(END['d']/d0)**u;a=(d-d0)/(END['d']-d0);w=min(1,2.6*u);w=w*w*w*(w*(6*w-15)+10)
    T=p[:3]*(1-a)+np.array(END['t'])*a;x=min(1,2.2*u);p[5]+=15*16*(x*(1-x))**2;az=math.radians(p[4]+(END['az']-p[4])*u);el=math.radians(p[5]+(END['el']-p[5])*w)
    return [(T+d*np.array([math.cos(el)*math.cos(az),math.cos(el)*math.sin(az),math.sin(el)])).tolist(),T.tolist()]
def cfg(prepdir,**k):
    o=[v for v in P if v not in FIX];random.Random(3).shuffle(o);at={s[2]:s[0] for s in SHOTS};st=[]
    for r in range(ROWS):
        for c in range(COLS):
            v=at[c] if r==HR and c in at else o.pop()
            st.append(dict(v=v,x=(HR-r)*PX,y=(c-6)*PY,lod=0 if 3<=r<=6 and 2<=c<=9 else 1))
    return dict(dict(prep=prepdir,stations=st,cam=[cam(i/FPS) for i in range(round(SECS*FPS))],lens=19.5,exposure=-.1,floor_rgb=[.12,.12,.125],blend=f'{WORK}/scene.blend'),**k)
if __name__=='__main__':
    os.makedirs(f'{WORK}/poses',exist_ok=True)
    with ProcessPoolExecutor(6) as ex: list(ex.map(one,P))
    json.dump(cfg(f'{WORK}/poses',size=[1280,720],samples=24,out=f'{WORK}/frames',frames=list(range(round(SECS*FPS)))),open(f'{WORK}/cfg.json','w'))
    if OUT.endswith('.mp4'):
        subprocess.run([os.environ.get('BLENDER','/Applications/Blender.app/Contents/MacOS/Blender'),'-b','--factory-startup','--python-exit-code','1','-P',
                        os.path.join(os.path.dirname(os.path.abspath(__file__)),'scene.py'),'--',f'{WORK}/cfg.json'],check=True)
        subprocess.run(['ffmpeg','-loglevel','error','-y','-framerate',str(FPS),'-i',f'{WORK}/frames/%04d.png','-c:v','libx264','-crf','16','-preset','slow',
                        '-pix_fmt','yuv420p',OUT],check=True)
