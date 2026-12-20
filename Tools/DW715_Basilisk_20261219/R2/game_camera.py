"""715 single, factory irons. Camera extrinsics in Blender armature centimetres."""
from paths715 import *
import re,math,numpy as np
def unit(v):return v/np.linalg.norm(v)
def cameras(targets):
    root=project/'Source/FPSGAME'
    header=(root/'FPSGAMECharacter.h').read_text('utf-8-sig')
    init=(root/'FPSGAMECharacterInitialization.cpp').read_text('utf-8-sig')
    body=(root/'Characters/FPSPlayerBodyCamera.cpp').read_text('utf-8-sig')
    def number(t,pat):return float(re.search(pat,t).group(1))
    hip=number(header,r'BaseVerticalFieldOfView\s*=\s*([\d.]+)')
    ads=number(header,r'ADSVerticalFieldOfView\s*=\s*([\d.]+)')
    hip_vec=re.search(r'RevolverHipViewmodelLocation\s*=\s*FVector\((.*?)\)',header)[1]
    fwd,right,up=[float(x.strip().rstrip('f')) for x in hip_vec.split(',')]
    distance=number(init,r'HipViewmodelLocation\s*=\s*RevolverHipViewmodelLocation;\s*ADSRearEyeDistance\s*=\s*([\d.]+)')
    near=number((project/'Config/DefaultEngine.ini').read_text('utf-8-sig'),r'\bNearClipPlane=([\d.]+)')
    scale=number(body,r'View\.FirstPersonScale\s*=\s*bWarhammer\?1\.f:([\d.]+)')
    names=targets['names'].tolist()
    aim=targets['aim'][0]
    rear,front=[aim[names.index('WPN_'+n+'Sight'),:3,3] for n in ('Rear','Front')]
    bore=unit(front-rear);z=aim[names.index('WPN_root'),:3,2]
    x=unit(np.cross(bore,z));y=np.cross(x,bore)
    def camera(pos,r,v):
        m=np.eye(4);m[:3,:3]=r;m[:3,3]=pos
        tan=math.tan(math.radians(v/2))*16/9
        return dict(world=m.tolist(),vertical_deg=v,horizontal_deg=math.degrees(2*math.atan(tan)),lens_mm=18./tan,near_cm=near/scale)
    # Undo the component's translation after -90 yaw. Blender -Y becomes UE +X,
    # Blender -X becomes UE +Y. The uniform first-person scale affects depth only.
    return dict(hip=camera([right,fwd,-up],np.array([[-1.,0.,0.],[0.,0.,1.],[0.,1.,0.]]),hip),
                ads=camera(rear-bore*distance,np.column_stack((x,y,-bore)),ads),
                hip_offset_ue_cm=[fwd,right,up],eye_relief_cm=distance,depth_scale=scale,near_plane_cm=near,
                basis='16:9, single factory DW715. Idle camera, no wall, accessory, shake, sprint or player motion.')
