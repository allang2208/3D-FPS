"""Keep the functional light groups and luminous output. Adjust apparent emissive area and highlight gain for selected strips."""
from kit import *
def reflect(lookup,amount):
    changes={}
    for label,info in read(base/'lighting.json').items():
        if 'props' not in info or info['kind']!='RectLightComponent':continue
        if label.startswith('AP_Light_Gym_'):target=(.282,.75,.46)
        elif label in ('AP_Light_Bed2','AP_Light_Bed3','AP_Light_Living','AP_Light_Kitchen','AP_Light_Foyer','AP_Light_Laundry','AP_Light_Bath2'):target=(.239,.753,.512)
        elif label.startswith('AP_Light_BathV5_'):target=(.247,.817,.67)
        elif label=='A23_Light_EntryCab':target=(.697,.862,.84)
        elif label=='A23_Light_Training':target=(.415,.86,.752)
        elif label=='A23_Light_GymDetail':target=(.66,.94,.75)
        elif label in ('A23_Light_DeskA','A23_Light_DeskB','A23_Light_OfficeScreen','A23_Light_SofaBack','A23_Light_Sofa','A23_Light_KitchenTop','A23_Light_Vanity','A23_Light_Worktop'):target=(.29,.953,.91)
        else:continue
        a=lookup[label]
        c=a.get_component_by_class(u.RectLightComponent)
        initial=info['props']
        strength=initial['specular_scale']+(target[0]-initial['specular_scale'])*amount
        params=dict(specular_scale=strength,source_width=initial['source_width']*target[1],source_height=initial['source_height']*target[2])
        a.modify();c.modify()
        setp(c,**params);changes[label]=params
    if len(changes)<12:raise ValueError(('Missing area lights',list(changes)))
    return changes
