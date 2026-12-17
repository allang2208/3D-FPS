"""Centimetres for both the level and procedural HISM pools. No global scalability changes."""
def family(key):
    if key.startswith('wall49_leaf_'):return 'wall_sprigs49',8000
    if key.startswith('wall_crown46_'):return 'wall_sprigs46',11200
    if key.startswith('wall_spray46_'):return 'wall_sprigs46',8000
    if key.startswith('ivy50_'):return 'ivy50_finish',7800 if int(key[6:])>=12 else 9200
    if key.startswith(('garden_climber','garden_crest','garden_cascade','garden_shelf')):return 'wall_climber52',8000
def screens(radius,levels):
    # FPSGAMECharacterCamera converts 75 vertical degrees to horizontal at 16:9.
    # UE screen diameter is projected sphere radius / distance times max(P00,P11).
    import math
    ranges={3:(4000.,6400.),4:(4000.,5200.,6400.)}[levels]
    return [1.]+[radius/(cm*math.tan(math.radians(37.5))) for cm in ranges]
