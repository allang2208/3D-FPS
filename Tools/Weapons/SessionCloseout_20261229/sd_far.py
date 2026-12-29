"""Apply to the two distant, authored levels only. Do not replace with a reduction from LOD0."""
def fit_far(st,obj):
    lod0=obj.get_num_triangles(0)
    if st.get_lod_count(obj)!=4 or not 35500<=lod0<=43000:raise ValueError(obj.get_name())
    for i,limit,target in [(2,11500,9800),(3,7500,4800)]:
        n=obj.get_num_triangles(i)
        if n<=limit:continue
        cfg=st.get_lod_reduction_settings(obj,i)
        if cfg.get_editor_property('percent_triangles')<.999:raise ValueError('Existing reduction '+obj.get_name())
        cfg.set_editor_property('base_lod_model',i)
        cfg.set_editor_property('percent_triangles',target/n)
        st.set_lod_reduction_settings(obj,i,cfg)
