from core import *
def survey(m,work):
    take=m['ids'].ravel()
    out={'v':m['points'],'grid0':m['ids'][np.concatenate(m['groups'])]}
    for i in range(3):
        corners=np.fromfile(work/('corners%d.bin'%i),dtype='<u4')
        out['grid'+str(i+1)]=take[corners].reshape(-1,3)
    np.savez(work/'survey.npz',**out)
    with (work/'displacements.log').open('x',encoding='utf8')as log:
        subprocess.run([BLENDER,'--background','--factory-startup','--python-exit-code','17','--python',Path(__file__).with_name('fit_surface.py'),'--',work],stdout=log,stderr=subprocess.STDOUT,check=True)
    return load(work/'surface.json')
