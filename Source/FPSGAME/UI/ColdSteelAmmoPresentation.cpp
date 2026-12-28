#include "ColdSteelAmmoPresentation.h"
#include "ColdSteelStatusModel.h"
#include "../Weapons/OverUnder725Assets.h"
#include "Engine/Texture2D.h"
#include "ImageUtils.h"
#include "Misc/Paths.h"
#include "Styling/SlateBrush.h"

void UColdSteelStatusModel::PrepareAmmoIcon(const FString& Id)
{
    if(const auto* Cached=AmmoIconBrushes.Find(Id))
        if(!Cached->IsValid())AmmoIconBrushes.Remove(Id);
    AmmoIcon(Id);
}
const FSlateBrush* UColdSteelStatusModel::AmmoIcon(const FString& Id)
{
    if(const auto* Cached=AmmoIconBrushes.Find(Id))return Cached->Get();
    const auto* Type=AmmoType(Id);if(!Type||Type->Icon.IsEmpty())return nullptr;
    auto* Texture=FImageUtils::ImportFileAsTexture2D(FPaths::ProjectContentDir()/TEXT("ColdSteelData")/Type->Icon);
    if(!Texture){AmmoIconBrushes.Add(Id,nullptr);return nullptr;}
    AmmoIconTextures.Add(Id,Texture);
    // Brushes live at stable addresses even when later ammo icons grow the map.
    auto Brush=MakeShared<FSlateBrush>();Brush->SetResourceObject(Texture);
    Brush->ImageSize=FVector2D(Texture->GetSizeX(),Texture->GetSizeY());Brush->DrawAs=ESlateBrushDrawType::Image;
    AmmoIconBrushes.Add(Id,Brush);return &Brush.Get();
}
FString UColdSteelStatusModel::AmmoEffectSummary(const FString& Id) const
{
    return ColdSteelAmmo::EffectSummary(AmmoType(Id), FString());
}

FString ColdSteelAmmo::CountText(const FColdSteelAmmoType& Type, const FString& Weapon)
{
    if(OverUnder725::UsesPellets(Type.Id) && Weapon.IsEmpty())
        return FString::Printf(TEXT("每发 %d 颗（725 为 %d 颗）"),Type.ProjectileCount,OverUnder725::PelletCount);
    const int32 Count=OverUnder725::ResolveProjectileCount(Weapon,Type.Id,Type.ProjectileCount);
    return FString::Printf(TEXT("每发 %d 颗"),Count);
}

FString ColdSteelAmmo::EffectSummary(const FColdSteelAmmoType* Type, const FString& Weapon)
{
    if(!Type)return FString();
    const float Bonus=(Type->DamageMultiplier-1.f)*100;
    const FString Damage=FMath::IsNearlyZero(Bonus)?TEXT("无增伤"):FString::Printf(TEXT("伤害 %+.0f%%"),Bonus);
    FString Summary=Damage+(Type->PhysicalArmorPenetration>0?
        FString::Printf(TEXT(" · 无视 %.0f%% 物理护甲"),Type->PhysicalArmorPenetration*100):TEXT(" · 无护甲穿透"));
    if(Type->Group==TEXT("ammo_12g"))
        Summary=CountText(*Type,Weapon)+FString::Printf(TEXT(" · 整发伤害 %.0f%% · 射程 ×%g"),Type->DamageMultiplier*100,Type->RangeMultiplier)
            +(Type->PhysicalArmorPenetration>0?FString::Printf(TEXT(" · 无视 %.0f%% 物理护甲"),Type->PhysicalArmorPenetration*100):TEXT(" · 无护甲穿透"));
    if(Type->TargetPenetration>0)Summary+=FString::Printf(TEXT(" · 目标穿透 +%d"),Type->TargetPenetration);
    if(Type->PoisonStacks>0)Summary+=FString::Printf(TEXT(" · 命中叠加 %d 层中毒"),Type->PoisonStacks);
    if(Type->BleedStacks>0)Summary+=FString::Printf(TEXT(" · 命中叠加 %d 层流血"),Type->BleedStacks);
    return Summary;
}
