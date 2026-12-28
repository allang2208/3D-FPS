"""Hand-authored silhouette levels. Preserve the shell aperture and each scale at every distance."""
from needle import M,grid,np
# The small rolled edges, stitching and stitches are below a screen pixel at these distances.
thread=('stitch','thread','prick','seam','binding','purl','running','eyelet','hem_inset_turned','waxed_','knuckle_','pierce',
        'fraying','pivot','stitch','ridge','rolled','piping','sizing_hole','bronze_eye','scarf_roll','keeper_edge','loose_indigo','page_leaves')
far=('collar_trim','button','protection','pocket_tack','hem_inset','lace','heel_counter','eye_stay','quarter','wool_selvage','pencil',
     'disc','rivet','welt_seal','sleeve_welt','pouch_ear','felled','fine_welt','fold','leaves','case_stud','keeper','tack','ribbon',
     'deckle','punch','_turned','welt_thread','scarf_edge','edge_thread','finger','knuckle','bound_hem','coat_fold','gather')
cols={'Coat':109,'Tunic':81,'Scarf':81,'Shawl':113,'Mantle':113,'Cuirass_indigo':121,'Waist':145,'High_neck_lining':81,
      'Seat_gusset':21,'Bias_back_stay':27,'Strap_front':8,'Strap_back':8,'Ankle_keeper':65,'Boot_quarter':8,
      'Heel_counter':41,'Eye_stay':8,'Bias_neck_return':81,'Arm_binding':41}
for k in ('l','r'):
    for prefix,n in [('Boot_',65),('Welt_',65),('Boot_turn_',65),('Turn_',41),('Leg_',37),('Sleeve_',41)]:
        cols[prefix+k]=n
def cuts(n,step):
    return np.unique(np.r_[0,np.arange(0,n,step),n-1])
def author_lods(source):
    for lod in (1,2):
        output=[]
        for part in source:
            P,W,U,F,slot,name=part
            key=name.lower()
            if key.startswith('tide_filament') or key.startswith('tide_saddle'):continue
            if lod==2 and key.startswith(('tide_highlight','tide_boat','tide_tack')):continue
            if slot==3:
                # A two-sided face with the same buried heel, crown and stagger. No disconnected shards.
                idx=np.arange(35).reshape(5,7)
                chosen=idx[[0,2,3,4]][:,[0,1,3,5,6]] if lod==1 else idx[[0,2,4]][:,[0,3,6]]
                tri=grid(*chosen.shape)
                if F[0,0]!=0:tri=tri[:,::-1]
                ids=chosen.ravel()
                output.append((P[ids],W[ids],U[ids],tri,slot,name))
                continue
            if any(k in key for k in thread) and name!='Arm_binding':continue
            if lod==2 and any(k in key for k in far):continue
            if name in cols or name=='Tide_reverse':
                n=cols.get(name,109);h=len(P)//n
                if h*n==len(P) and len(F)==2*(h-1)*(n-1):
                    rstep=lod+1 if h>10 else 1
                    cstep=lod+1 if n>12 else 1
                    rows=cuts(h,rstep)
                    if name in ('Boot_r','Boot_l'):
                        rows=np.unique(np.r_[rows,35,45,48,55])
                    # Keep full collar and sole loops where they meet narrow return panels.
                    idx=np.arange(len(P)).reshape(h,n)[rows][:,cuts(n,cstep)]
                    tri=grid(*idx.shape)
                    if F[0,0]!=0:tri=tri[:,::-1]
                    ids=idx.ravel()
                    output.append((P[ids],W[ids],U[ids],tri,slot,name))
                    continue
            output.append(part)
        M.parts=output
        M.export('WhiteDragon_LOD'+str(lod))
    M.parts=source
