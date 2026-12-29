"""Near geometry, material IDs, sockets, collision and UV layout stay intact."""
def apply_mag_lods(u,st,sm,extended):
    levels=[(1.,1.),(.48,.100),(.21,.043),(.085,.017)] if extended else [(1.,1.),(.48,.083),(.2,.031)]
    if st.get_lod_count(sm)!=1:raise RuntimeError('Only apply to the original single LOD')
    opts=u.StaticMeshReductionOptions()
    opts.auto_compute_lod_screen_size=False
    opts.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=ratio,screen_size=size) for ratio,size in levels]
    st.set_lods(sm,opts)
    if st.get_lod_count(sm)!=len(levels):raise RuntimeError('Missing magazine LOD')
    if not st.set_lod_screen_sizes(sm,[size for ratio,size in levels]):raise RuntimeError('Magazine screen sizes')
