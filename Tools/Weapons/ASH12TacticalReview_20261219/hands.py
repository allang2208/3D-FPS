from common import *
arm=Path(__file__).resolve().parents[3]/'Work/ASH12_Oden_Game_20261218/SupportR2/Contact'
def surface(i,g,part='gloves'):
    base=['OT','EX','RL'][i];path=arm/(base+'_'+g+'.npz')
    raw=np.load(path)[part]
    v=raw.reshape(-1,3)*[-10,10,10]+[0,-295,82.5]
    return v,np.arange(len(v)).reshape(-1,3)
hands=['base','angled','vertical','tactical_vertical','canted','prism']
