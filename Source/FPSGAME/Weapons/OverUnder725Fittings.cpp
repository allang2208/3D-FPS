#include "OverUnder725Fittings.h"
#include "EOTech552Assets.h"
#include "HolographicOpticAssets.h"
#include "KVScopeAssets.h"
#include "LPVO1to6XAssets.h"
#include "PanoramicRedDotAssets.h"
#include "PrismScope2XAssets.h"
#include "ThermalScopeAssets.h"

namespace OverUnder725
{
// Each rear includes its own trimmed palm. Only non-factory choices need a carrier.
const TCHAR* RearPath(const FString& Stock)
{
    if(Stock==Stockless)return TEXT("/Game/Weapons/OverUnder725/Stocks/SM_725_GripOnly.SM_725_GripOnly");
    if(Stock==TEXT("725_xuanyu"))return TEXT("/Game/Weapons/OverUnder725/Stocks/SM_725_Stock_Xuanyu.SM_725_Stock_Xuanyu");
    if(Stock==TEXT("skeleton"))return TEXT("/Game/Weapons/OverUnder725/Stocks/SM_725_Stock_Frame.SM_725_Stock_Frame");
    if(Stock==TEXT("core_stock"))return TEXT("/Game/Weapons/OverUnder725/Stocks/SM_725_Stock_Core.SM_725_Stock_Core");
    if(Stock==TEXT("qr_performance"))return TEXT("/Game/Weapons/OverUnder725/Stocks/SM_725_Stock_QR.SM_725_Stock_QR");
    if(Stock==TEXT("tactical_telescopic"))return TEXT("/Game/Weapons/OverUnder725/Stocks/SM_725_Stock_VKT.SM_725_Stock_VKT");
    if(Stock==TEXT("legendary_adjustable_tactical_stock"))return TEXT("/Game/Weapons/OverUnder725/Stocks/SM_725_Stock_V5.SM_725_Stock_V5");
    return nullptr;
}
const TCHAR* BarrelMesh(const FString& Part, const FString& Stock)
{
    if(RearPath(Stock))return Part==ShortBarrel ? ShortCarrier : Carrier;
    return Part==ShortBarrel ? ShortMeshPath : MeshPath;
}
bool ApplyBarrel(USkeletalMeshComponent* Host, const FString& Part, const FString& Stock)
{
    if (!Matches(Host)) return false;
    const USkeletalMesh* Current=Host->GetSkeletalMeshAsset();
    const TCHAR* Path=BarrelMesh(Part,Stock);
    if (Current->GetPathName()==Path) return false;
    // All four variants use identical material indices, arm keys, bones and animations.
    // Ownership, pickup and icon preloads request this package before presentation.
    USkeletalMesh* Next=LoadObject<USkeletalMesh>(nullptr,Path);
    if(!Next || Next->GetSkeleton()!=Current->GetSkeleton()) return false;
    Host->SetSkeletalMesh(Next,false);
    return true;
}

static FVector PivotOffset(const FString& Variant)
{
#include "OverUnder725Offsets.inl"
}

FOptic Optic(const FString& Variant)
{
    FOptic Spec;
    const TCHAR* Bridge=TEXT("Bridge");
    if(Variant==TEXT("panoramic_red_dot")) Spec.Body=PanoramicRedDotAssets::MeshPathByKey(TEXT("Picatinny"));
    else if(Variant==TEXT("holographic")) Spec.Body=HolographicOpticAssets::MeshPath(Id);
    else if(Variant==TEXT("prism_scope_2x")) Spec.Body=PrismScope2XAssets::MeshPathByKey(TEXT("Picatinny"));
    else if(Variant==EOTech552Assets::Id)
    {
        Spec.Body=EOTech552Assets::MeshPath(Id);
        Bridge=TEXT("EOTH");
    }
    else if(Variant==KVScopeAssets::Id)
    {
        Spec.Body=KVScopeAssets::MeshPath(Id);
        Bridge=TEXT("KV");
    }
    else if(Variant==LPVO1to6XAssets::Id)
    {
        Spec.Body=LPVO1to6XAssets::MeshPath(Id);
        Spec.Control=LPVO1to6XAssets::RingPath();
        Spec.ControlSocket=TEXT("ZoomRing");
    }
    else if(Variant==ThermalScopeAssets::Id)
    {
        Spec.Body=ThermalScopeAssets::MeshPath(Id);
        Spec.Control=ThermalScopeAssets::SelectorPath(Id);
        Spec.ControlSocket=TEXT("ZoomPivot");
    }
    else return Spec;
    Spec.Base=PartPath(Bridge);
    Spec.LocalCM=PivotOffset(Variant);
    return Spec;
}
}
