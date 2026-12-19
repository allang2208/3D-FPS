from anatomy import *
def layer():
    for f in ('T_R10_IndexDetail.npz','T_R10_IndexDetail.png'):shutil.copy2(de_root/f,out/f)
def nightjar():
    for key in ('Bind.npz','Library.json','SoundEvents.json'):shutil.copy2(legacy/key,out/key)
    for key in ('Poses','Audio','Exchange'):
        shutil.copytree(legacy/key,out/key,dirs_exist_ok=True,ignore=shutil.ignore_patterns('A_N9_inspect*.fbx','SK_N9_V9_Primary.fbx'))
    layer()
    _,_,delta=pose9(previous('inspect'))
    np.savez(out/'V9_Index.npz',zone=zone,delta=delta)
    for k in inspects:
        a=previous(k);b,u,_=pose9(a)
        a.update(bones=b,index_weight=u.astype('f'))
        np.savez(clips/(k+'.npz'),**a)
    print('N9',len(inspects),len(all_keys))
def desert():
    for f in ('Timeline.json','Prop.json','T_R10_IndexDetail.npz','T_R10_IndexDetail.png','SoundEvents.json'):shutil.copy2(de_root/f,de_out/f)
    shutil.copytree(de_root/'Audio',de_out/'Audio',dirs_exist_ok=True)
    a=eagle()
    ids=np.arange(123,738)
    shapes=np.load(de_work/'inspect/shapes.npy','r')
    result=[]
    for i in ids:
        j=skin_matrix(a['bones'][i].astype('d'))
        result.append(shapes[i,zone]+unskin(j,pose50(a,i)-skin(j,shapes[i,zone])))
    np.savez(de_out/'V9_Index_R13.npz',zone=zone,ids=ids,coords=np.array(result,'f'),base=str(de_root/'DE50X_V9_Standard_R12.blend'))
    print('DE',len(ids))
if __name__=='__main__':
    if 'layer' in sys.argv:layer()
    else:nightjar();desert()
