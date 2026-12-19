"""Build local-space mesh samples for wrist and digit review."""
from solve import *
js=json.loads((r2/'mesh.json').read_text())
record=np.load(r2/'body.npz')
def mesh(bonesToKeep,key=''):
    bits=[]
    for i,(name,b,_) in enumerate(js):
        if b not in bonesToKeep:continue
        v=record[str(i)][:,:3]*model_scale
        if key:
            amount=smooth(6.7,8.95,-v[:,2]/model_scale) if 'MagazineShell' in name else np.ones(len(v))
            v+=amount[:,None]*extension(key)
        bits.append(v)
    return np.vstack(bits)
def samples(name,frames):
    orig=lastclip(name) if "inspect" in name else oldclip(name);recent=corrected(name)
    poses=[]
    for a in [orig,recent]:
        b=a['bones'][frames].astype('d');m=a['actors'][frames].astype('d')
        poses.append(deform(inv(m[:,0])[:,None]@b))
    np.savez(work/(name+'_fitcheck.npz'),source=poses[0],result=poses[1],sample=frames,mag=inv(m[:,0])@m[:,9],slide=inv(m[:,0])@m[:,1])
if __name__=='__main__':
    np.savez(work/'contacts.npz',tri=faces,w=wts,labels=bones,grip=mesh(['WPN_root','WPN_Safety','WPN_SlideRelease','WPN_MagRelease','N9_GripSafety','WPN_Trigger']),slide=mesh(['WPN_Slide']),mag=mesh(['WPN_SOCKET_Magazine']),xmag=mesh(['WPN_SOCKET_Magazine'],'xmag'),xmaglrg=mesh(['WPN_SOCKET_Magazine'],'xmaglrg'))
    samples('idle',[0,40,80,300,500,1000])
    samples('ads_in',[0,3,6,8,13])
    samples('inspect',[90,120,145,156,162,167,175,400])
    samples('inspect_empty',[78,102,124,135,151,288,300,305,310,314,320,332,344,350,354,358,360])
    samples('inspect_xmag_empty',[124,292,294,296,297,298,300,310,320,333,350])
    samples('inspect_xmaglrg_empty',[124,292,294,296,297,298,300,310,320,333,350])
