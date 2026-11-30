import numpy as np
from scipy.ndimage import distance_transform_edt,gaussian_filter,map_coordinates

def contact_field(v,mask,field):
    z=field['polar_z'];radii=field['radius'];centers=field['centers'];bins=radii.shape[1]
    shift_z=float(field['shoulder_shift']) if 'shoulder_shift' in field else 0.

    def polar(q):
        c=np.column_stack([np.interp(q[:,2],z,centers[:,axis]) for axis in [0,1]])
        d=q[:,:2]-c;radius=np.linalg.norm(d,axis=1);directions=d/np.maximum(radius[:,None],.001)
        angle=np.mod(np.arctan2(d[:,1],d[:,0]),2*np.pi)*bins/(2*np.pi)
        return radius,directions,angle

    radius,directions,angles=polar(v)
    target=map_coordinates(np.c_[radii,radii[:,0]],np.vstack([(v[:,2]-z[0])/(z[1]-z[0]),angles]),order=1,mode='nearest')
    valid=(mask<.15)&np.isfinite(target)&(v[:,2]>=z[0])&(v[:,2]<=z[-1])
    z0=np.floor(v[:,2].min())-2;count=int(np.ceil(v[:,2].max())-z0)+3
    grid=np.full((count,bins),-np.inf);zi=np.rint(v[:,2]-z0).astype(int);ai=np.rint(angles).astype(int)%bins
    # Snug 1.0 mm inner-face clearance (allows tasteful local seam grazing without floating)
    wanted=np.clip(target+.10-radius,-8.,6.5)
    np.maximum.at(grid,(zi[valid],ai[valid]),wanted[valid])
    present=np.isfinite(grid)
    if not present.any():raise RuntimeError('No fixed harness contact stations')
    tiled=np.tile(grid,(1,3));missing=~np.isfinite(tiled)
    nearest=distance_transform_edt(missing,return_distances=False,return_indices=True)
    filled=tiled[tuple(nearest)][:,bins:bins*2]
    smooth=gaussian_filter(filled,(1.6,1.4),mode=('nearest','wrap'))
    local_ref=gaussian_filter(filled,(.8,.8),mode=('nearest','wrap'))
    smooth=np.maximum(smooth,local_ref-.22)
    field_grid=np.c_[smooth[:,-2:],smooth,smooth[:,:2]]

    # 3D vertical seating over the clavicle/trapezius shoulder saddle
    has_sh='sh_top' in field and 'sh_xs' in field and 'sh_ys' in field
    if has_sh:
        sx,sy,stop=field['sh_xs'],field['sh_ys'],field['sh_top']
        s_valid=np.isfinite(stop)
        if s_valid.any():
            s_near=distance_transform_edt(~s_valid,return_distances=False,return_indices=True)
            stop_filled=gaussian_filter(stop[tuple(s_near)],1.0)
            target_z=map_coordinates(stop_filled,np.vstack([(v[:,0]-sx[0])/(sx[1]-sx[0]),(v[:,1]-sy[0])/(sy[1]-sy[0])]),order=1,mode='nearest')
            in_saddle=(mask<.18)&(np.abs(v[:,0])>=4.5)&(np.abs(v[:,0])<=16.5)&(v[:,1]>=-12.5)&(v[:,1]<=8.5)&(v[:,2]>=132.+shift_z)
            dz_grid=np.full((len(sx),len(sy)),-np.inf)
            sxi=np.clip(np.rint((v[:,0]-sx[0])/(sx[1]-sx[0])).astype(int),0,len(sx)-1)
            syi=np.clip(np.rint((v[:,1]-sy[0])/(sy[1]-sy[0])).astype(int),0,len(sy)-1)
            # Inner/bottom face of shoulder strap has smallest v[:,2], so target_z - v[:,2] is largest on inner face
            wanted_z=np.clip(target_z+.10-v[:,2],-4.5,4.5)
            if np.any(in_saddle):
                np.maximum.at(dz_grid,(sxi[in_saddle],syi[in_saddle]),wanted_z[in_saddle])
                dz_pres=np.isfinite(dz_grid)
                if dz_pres.any():
                    dz_near=distance_transform_edt(~dz_pres,return_distances=False,return_indices=True)
                    dz_smooth=gaussian_filter(dz_grid[tuple(dz_near)],1.6)
                else:
                    has_sh=False
            else:
                has_sh=False
        else:
            has_sh=False

    def deform(q):
        _,direction,angle=polar(q)
        # Taper radial XY displacement out at the very top of the shoulder arch where normal is vertical (+Z)
        top_taper=1.-.65*np.clip((q[:,2]-(138.+shift_z))/6.,0.,1.)*np.clip(1.-np.abs(q[:,1]+2.)/9.,0.,1.)
        amount=map_coordinates(field_grid,np.vstack([q[:,2]-z0,angle+2]),order=1,mode='nearest')*top_taper
        dz=np.zeros(len(q))
        if has_sh:
            raw_dz=map_coordinates(dz_smooth,np.vstack([(q[:,0]-sx[0])/(sx[1]-sx[0]),(q[:,1]-sy[0])/(sy[1]-sy[0])]),order=1,mode='nearest')
            w_z=np.clip((q[:,2]-(131.+shift_z))/5.,0.,1.)
            w_x=np.clip((np.abs(q[:,0])-4.)/2.5,0.,1.)*np.clip((17.-np.abs(q[:,0]))/2.5,0.,1.)
            w_y=np.clip((q[:,1]+13.)/3.5,0.,1.)*np.clip((9.-q[:,1])/3.5,0.,1.)
            dz=raw_dz*(w_z*w_x*w_y)
        return np.column_stack([direction*amount[:,None],dz])
    return deform
