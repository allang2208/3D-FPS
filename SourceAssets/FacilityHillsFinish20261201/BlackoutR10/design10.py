# Local centimetres. +X goes deeper into the facility. The two grades cancel.
ZONES={
 'medical':('MED','灭菌器前室','负压清洗间','氧气汇流间','敷料消毒库','隔离缓冲闸'),
 'freight':('CFS','上行分拣线','沉降装卸间','钢索卷扬室','托辊检修间','货检封存闸'),
 'treatment':('ASH','冷灰输送间','脱硫鼓风间','烟道换热间','炉渣收容间','脱灰气闸'),
 'staff_living':('DOR','布草洗涤间','洗衣房回廊','员工寄存处','生活热水间','更衣消毒闸'),
 'ecology':('BIO','营养液配制间','回水滤池间','苗床巡检间','反渗透机房','种质隔离闸'),
 'power':('PWR','整流器前室','母线检修间','继电保护室','油冷变压室','过载隔断闸')}
ACCENT=['MI_R8M_ClinicalSteelTeal','MI_R8F_WetFloorOchre','MI_R8I_FurnaceHoodSteel','MI_R8S_PipeEnamel','MI_R8P_PipeEnamelTeal','MI_R8P_TurbineSlateEnamel']
PALETTE={'iron':'MI_R8P_DarkCastIron','steel':'MI_R8P_MachinedSteel','trim':'MI_R8M_BrushedStainless',
 'seal':'MI_R8P_RubberCable','red':'MI_R8P_EmergencyRed','cool':'MI_R8F_LampCool',
 'signal':'MI_R8F_SignalAmber','warm':'MI_R8F_LampWarm','plate':'MI_R8F_DiamondPlate',
 'yellow':'MI_R8I_SafetyAmber','ceiling':'MI_R6_ConcreteCeiling','walnut':'MI_R6_SealedWalnut'}
WALL=['MI_R8M_AnatomyConcrete','MI_R8F_FreightWall','MI_R8I_ThermalHallWall','MI_R6S_LivingWallPlaster','MI_R8E_EcoWallDamp','MI_R8P_PowerWallConcrete']
FLOOR=['MI_R8M_AnatomyFloor','MI_R8F_CargoWarehouseFloor','MI_R8I_FlueGasFloor','MI_R8S_WetCeramicFloor','MI_R8E_BioTerrazzoFloor','MI_R8P_PowerTerrazzo']
# Front and rear portions are flat work pads. Use a uniform steel ramp flush with both.
def profile(zone,k):
    dz=[144,-144,0,0,0][k]*(-1 if zone in ('treatment','freight','power') else 1)
    i=list(ZONES).index(zone)
    length=[1900,2020,1210,1420,1510][k]+(i%3)*90
    mid=length//2 + [0,45,-65,60,0][k]
    height=[446,496,412,466,428][k]+(i%2)*42
    height=max(height,dz+365)
    direction=(-1 if (k+i)%2 else 1)
    width=[522,570,476,532,486][k]+(i%3)*30
    lo=mid-360 if dz else mid-175
    hi=mid+360 if dz else mid+175
    return length,height,dz,width,direction,lo,hi
def title(zone,k):return 'B9_'+ZONES[zone][0]+'_'+str(k+1)
