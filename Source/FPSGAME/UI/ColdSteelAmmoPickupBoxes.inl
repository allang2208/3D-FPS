// Measured from saved UE pickup geometry. Recreate via Tools/Items/AmmoStorageCloseout_20270101/bake_pickup_boxes.py.
// Dedicated servers use the same UBoxComponent as clients without loading render assets.
static bool AmmoPickupServerBox(const FString& Id,FVector& Out)
{
    static const TMap<FString,FVector> Boxes={
        {TEXT("ammo_127"),FVector(6.35000038,2.67210042,6.61626021)},
        {TEXT("ammo_127_ap"),FVector(6.35000038,2.67210042,6.61626021)},
        {TEXT("ammo_127_ps"),FVector(6.35000038,2.67210042,6.61626021)},
        {TEXT("ammo_12g"),FVector(5.95000029,3.32503855,6.17380925)},
        {TEXT("ammo_12g_flechette"),FVector(5.95000029,3.32503855,6.17380925)},
        {TEXT("ammo_12g_slug"),FVector(5.95000029,3.32503855,6.17380925)},
        {TEXT("ammo_357"),FVector(6,2.74083066,4.5249602)},
        {TEXT("ammo_357_ap"),FVector(6,2.74083066,4.5249602)},
        {TEXT("ammo_357_jhp"),FVector(6,2.74083066,4.5249602)},
        {TEXT("ammo_45acp"),FVector(5.4000001,2.87829125,4.10819118)},
        {TEXT("ammo_45acp_ap"),FVector(5.4000001,2.87829125,4.10819118)},
        {TEXT("ammo_45acp_p"),FVector(5.4000001,2.87829125,4.10819118)},
        {TEXT("ammo_50ae"),FVector(6.30000019,3.15321279,4.80311508)},
        {TEXT("ammo_50ae_ap"),FVector(6.30000019,3.15321279,4.80311508)},
        {TEXT("ammo_50ae_p"),FVector(6.30000019,3.15321279,4.80311508)},
        {TEXT("ammo_556"),FVector(5.35000038,1.77860588,4.75008498)},
        {TEXT("ammo_556_m855a1"),FVector(5.35000038,1.77860588,4.75008498)},
        {TEXT("ammo_556_m995"),FVector(5.35000038,1.77860588,4.75008498)},
        {TEXT("ammo_58"),FVector(5.70000029,1.91606653,4.94975244)},
        {TEXT("ammo_58_dbp10"),FVector(5.70000029,1.91606653,4.94975244)},
        {TEXT("ammo_58_dbp191"),FVector(5.70000029,1.91606653,4.94975244)},
        {TEXT("ammo_762"),FVector(6.4000001,2.05352724,4.95636905)},
        {TEXT("ammo_762_ap"),FVector(6.4000001,2.05352724,4.95636905)},
        {TEXT("ammo_762_ps"),FVector(6.4000001,2.05352724,4.95636905)},
        {TEXT("ammo_9"),FVector(5.4000001,2.46590906,3.70815912)},
        {TEXT("ammo_9_ap"),FVector(5.4000001,2.46590906,3.70815912)},
        {TEXT("ammo_9_p"),FVector(5.4000001,2.46590906,3.70815912)},
        {TEXT("ammo_m24_762x51"),FVector(6.75000048,2.12225765,5.83459819)},
        {TEXT("ammo_m24_762x51_ap"),FVector(6.75000048,2.12225765,5.83459819)},
        {TEXT("ammo_m24_762x51_ps"),FVector(6.75000048,2.12225765,5.83459819)},
        {TEXT("ammo_pkm_762x54r"),FVector(7.65000057,2.39717889,6.30663409)},
        {TEXT("ammo_pkm_762x54r_ap"),FVector(7.65000057,2.39717889,6.30663409)},
        {TEXT("ammo_pkm_762x54r_ps"),FVector(7.65000057,2.39717889,6.30663409)},
        {TEXT("arrow_broadhead"),FVector(38,1.07165065,1.23743552)},
        {TEXT("arrow_poison"),FVector(38,1.32390523,1.23743552)},
        {TEXT("arrow_serrated"),FVector(38,1.79788488,1.23743552)},
        {TEXT("arrow_wood"),FVector(38,1.14999709,1.23743552)},
        {TEXT("astral_orrery_core"),FVector(4.69574881,4.51046467,3.98755717)},
        {TEXT("g18_pulse_marker"),FVector(1.046,1.046,2.85000002)},
        {TEXT("search_resin_adhesive"),FVector(6,4,1)},
    };
    if(const FVector* Box=Boxes.Find(Id)){Out=*Box;return true;}
    return false;
}
