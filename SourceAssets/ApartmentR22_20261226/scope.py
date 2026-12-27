import re,hashlib
def room(p):
    if p in ('/Game/PN_tropicalGroundPlants/Meshes/tropicalPlant_01_01','/Game/PN_tropicalGroundPlants/Meshes/tropicalPlant_02_01'):return True
    return (p.startswith(('/Game/Dungeons/','/Game/Props/CyberpunkApartmentCables','/Game/Props/CyberpunkApartmentKitchen','/Game/Props/CyberpunkKitchenRepair','/Game/Props/CyberpunkBedroomPilot'))
            or (p.startswith('/Game/Props/CyberpunkApartmentRebuild') and (re.search(r'/RefinementV(2|3|4|5|7|12|13|14|20)/',p) or p.endswith('_ApartmentInterface'))))
def key(p):
    return 'SM_R22_'+p.split('/')[-1].removeprefix('SM_')[:53]+'_'+hashlib.sha1(p.encode()).hexdigest()[:6]
