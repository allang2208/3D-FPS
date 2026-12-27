"""Interior finish sections. Local author coordinates in metres, before actor scale."""
import math,re
def role(key,slot):
    n=re.sub(r'_\d{3}$','',re.sub('^(AP|KP|RS|RH)_','',slot))
    if 'Collision'==n:return 'Collision'
    if 'CoffeeTable' in key and n=='Wood':return 'Basalt'
    if 'Floor_Living' in key:return 'Basalt'
    if re.search('MediaConsole|Wardrobe|Nightstand|VanityBay|BedArchive',key) and n in ['Armor','Teal']:return 'Walnut'
    if 'KP_BaseFront' in key and n=='Enamel':return 'Walnut'
    if 'KP_UpperFront' in key and n=='Enamel':return 'Graphite'
    if 'TVBackdrop' in key and n=='Graphite':return 'Plaster'
    if 'TVBackdrop' in key and n=='Steel':return 'Brass'
    if 'KR_Counter' in key and n=='Steel':return 'Brass'
    if 'Door_' in key and n=='Steel':return 'Brass'
    if 'AP13_WindowHead' in key and n=='Pearl':return 'Graphite'
    if 'AP14_Sofa' in key and n=='Seam':return 'Piping'
    if 'Gym_Floor' in key and n=='Rubber':return 'Granule'
    if 'LivingRug' in key and n=='Fabric':return 'Rug'
    if 'BedRefined' in key and n=='CharcoalWeave':return 'Quilt'
    if 'Ceiling' in n:return 'Ceiling'
    for finish,names in [
        ('Walnut','Oak Wood Walnut'),('Basalt','Stone Floor'),('Porcelain','Ceramic Porcelain BathTile BathWall'),
        ('Graphite','Graphite Dark Armor Teal PaintedSteel Paint MachineCoat'),('Titanium','Steel BareSteel Stainless EdgeSteel ServiceHardware'),
        ('Brass','Brass Copper'),('Plaster','Wall Concrete'),('Wool','Fabric CharcoalWeave Acoustic Leather'),
        ('Piping','Seam'),('Linen','Linen FogLinen Hem Terry'),('Rug','Carpet Rug'),('Rubber','Rubber KettleRubber'),
        ('Felt','CabinetLining Inside CabinetInside'),('Resin','Plastic FreshPlastic'),('Joint','Grout')]:
        if n in names.split():return finish
    return 'Original'
def accents(key,lo,hi,add):
    X,Y,Z=lo;U,V,W=hi
    # Shelf louvers. The TV console doors have 30 mm jamb clearance.
    if 'AP12_Fixture_' in key:
        # Recessed louver strips registered to the existing narrow bottom bezel.
        for sy in (-1,1):
            for dx in (-1,1):
                for j in range(5):
                    add(((U+X)/2+dx*((U-X)/2-.19-.057*j),(Y+V)/2+sy*((V-Y)/2-.093),Z+.0023),(.023,.03,.0049),0,.0006)
    elif 'MediaConsoleCellFront' in key:
        for i in range(5):add((.264,-.0203,W-.046-.009*i),(.444,.006,.0042),1,.001)
    elif 'KP_BaseFront' in key or 'KP_UpperFront' in key:
        # Recess metal fillet to clear the right-hand opening grip.
        for x in [.034,.044,.054]:
            add((x,-.003,(Z+W)/2),(.003,.003,W-Z-.095),1,.0007)
    elif re.search('WardrobeCellFront|GymLockerFront|EntryCabinetCellFront|ServiceWallFront|CyberArchiveFront|BedArchiveFront',key) and abs(X)<.002:
        count=5 if 'Locker' in key else 3
        for i in range(count):
            add((.048+.011*i,-.019,(Z+W)/2),(.005,.004,W-Z-.122),1,.0008)
    elif 'AP13_WindowHead' in key:
        for j in range(6):
            for i in range(5):
                add((7.71+1.098+2.196*j,.761,5.218+i*.0202),(2.178,.011,.009),0,.0018)
            if j:add((7.71+2.196*j,.763,5.260),(.013,.014,.118),3,.001)
    elif re.search(r'Door_.+_Frame',key):
        # Flush four-channel rail and rubber sweep without changing the frame pivot.
        for x in [-.053,-.034,.034,.053]:
            add((x,0,.004),(.007,2*max(.2,V-.066),.007),0,.0011)
    elif 'AP13_TVBackdrop' in key:
        for y in [1.03,2.05,3.07,4.08,5.09,6.11,7.13]:
            add((21.091,y,2.9),(.006,.011,4.145),1,.001)
    elif 'Staff_CoffeeTable' in key:
        for sign in [-1,1]:
            add((.58*sign,0,.401),(.035,.516,.011),1,.003)
            add((0,.24*sign,.394),(1.154,.024,.022),1,.003)
    elif 'AP13_Soundbar' in key:
        for i in range(8):add((20.885,4.08,.68+.014*i),(.005,2.712,.0032),0,.0006)
    elif 'AP7_ComputerChassis' in key:
        for x in [-.095,.095]:
            for i in range(8):
                add((x,-.2356,.082+.012*i),(.068,.005,.005),2,.0009)
    elif 'AP13_PowerControl' in key:
        for side in (-1,1):
            for j in range(3):
                add((side*(.1-.009*j),.041,-.018),(.0035,.003,.038),1,.00065)
    elif 'BP_BenchFoldedLinen' in key:
        for y in (Y+.008,V-.008):
            add(((X+U)/2,y,W-.008),(U-X-.048,.006,.004),1,.0012)
    elif 'LivingRug' in key:
        for x in [X+.012,U-.012]:add((x,(V+Y)/2,.026),(.011,V-Y-.019,.005),1,.0013)
        for y in [Y+.012,V-.012]:add(((X+U)/2,y,.026),(U-X-.041,.011,.005),1,.0013)
    elif 'AP7_TreadmillBelt' in key:
        # UV-driven belt stays continuous, edge piping is part of the belt section.
        for x in [X+.008,U-.008]:add((x,(Y+V)/2,W-.001),(.007,V-Y-.016,.003),0,.00045)
    elif 'AP_Ceiling_' in key or 'AP_Gym_Ceiling' in key:
        # Shallow coffer joints inside the original extents.
        for j in range(1,max(1,round((U-X)/1.52))):
            x=X+(U-X)*j/round((U-X)/1.52)
            add((x,(Y+V)/2,Z-.001),(.008,V-Y-.14,.004),0,.0008)
