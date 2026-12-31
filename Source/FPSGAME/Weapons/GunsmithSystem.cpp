#include "GunsmithSystem.h"
#include "DesertEagleFerro.h"
#include "../Combat/BasicScrollEffects.h"
#include "GunsmithOptionText.h"
#include "M16WeaponAssets.h"
#include "HK416SilentHunter.h"
#include "HK416HeavyHydraulic.h"
#include "M4EnergyAccelerator.h"
#include "Bow/BowPartReceipt.h"
#include "WoodenTorchItem.h"
#include "LMGStabilityGrip.h"
#include "FullAutoTrigger.h"
#include "M24Attachments.h"
#include "M24ReloadTiming.h"
#include "TacticalDeviceVariants.h"
#include "A762Amethyst.h"
#include "AKMRedRidge.h"
#include "AKMBodyExterior.h"
#include "ASH12Eclipse.h"
#include "IntegratedMuzzleRules.h"
#include "QBZ191Obsidian.h"
#include "G18WeaponAssets.h"
#include "PitViper2011WeaponAssets.h"
#include "Staff/StaffCatalog.h"
#include "FrostSwordRunes.h"
#include "PistolDualWieldComponent.h"
#include "PistolGripSurface.h"
#include "M4DrumReloadTiming.h"
#include "M4A1MW19Assets.h"
#include "M1911WeaponAssets.h"
#include "DanWesson715WeaponAssets.h"
#include "RSH12WeaponAssets.h"
#include "RSH12OpticAssets.h"
#include "Super90WeaponAssets.h"
#include "Super90MW22Assets.h"
#include "Super90SpeedloaderAssets.h"
#include "ThermalScopeAssets.h"
#include "EOTech552Assets.h"
#include "LPVO1to6XAssets.h"
#include "Animation/AnimSequence.h"
#include "NightjarAssets.h"
#include "DesertEagleAssets.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/ColdSteelWeaponIcons.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../UI/ColdSteelItemReadCache.h"
#include "../Production/ProductionToolEnhance.h"
#include "../FPSGAMECharacter.h"
#include "Engine/GameInstance.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"

namespace {
double Num(const TSharedPtr<FJsonObject>& O,const TCHAR* K,double Default=0){double V=Default;O->TryGetNumberField(K,V);return V;}
TArray<FString> Strings(const TSharedPtr<FJsonObject>& O,const TCHAR* K){TArray<FString> R;for(const auto& V:O->GetArrayField(K))R.Add(V->AsString());return R;}
FString Part(const FGunsmithParts& P,const FString& S){const FString* V=P.Find(S);return V?*V:TEXT("false");}
// These rules are shared by the remote order, the preview and legacy item migration.
bool SingleByReceiver(const FString& D,const FString& Body)
{
    return (D==HK416SilentHunter::Weapon&&(Body==HK416SilentHunter::Id||Body==HK416HeavyHydraulic::Id))
        ||(D==QBZ191Obsidian::Weapon&&Body==QBZ191Argent::Id)
        ||(D==A762Amethyst::Weapon&&Body==A762Amethyst::Id)
        ||(D==AKMRedRidge::Weapon&&Body!=AKMBlackFalcon::Id);
}
bool SingleByReceiver(const FString& D,const FGunsmithParts& Parts)
{
    return SingleByReceiver(D,Parts.FindRef(TEXT("body")));
}
bool RetiredSecondary(const FString& D)
{
    return D==M4EnergyAccelerator::Weapon||D==M16WeaponAssets::Definition||D==Super90WeaponAssets::Definition;
}
bool RequiresM24AdvancedAction(const FString& Slot,const FString& Id)
{
    if(Id.IsEmpty()||Id==TEXT("false"))return false;
    if(Slot==TEXT("stock"))return Id!=M24Attachments::CheekRest;
    return Slot==TEXT("reargrip")||Slot==TacticalDeviceVariants::PrimarySlot;
}
bool HasRetiredHandmadeBowBody(const FColdSteelItem& Item)
{
    if(!ColdSteelInventory::IsBow(Item))return false;
    const auto Data=ColdSteelItemData::Read(Item.Data);const TSharedPtr<FJsonObject>* Parts=nullptr;FString Riser;
    return Data&&Data->TryGetObjectField(TEXT("gunsmith_parts"),Parts)&&(*Parts)->TryGetStringField(TEXT("riser"),Riser)&&Riser==TEXT("woodcrafted_heavy");
}
}
bool UGunsmithSystem::HasUnsupportedForegrip(const FColdSteelItem& Item) const
{
    if(Item.Definition!=RSH12WeaponAssets::Definition)return false;
    const auto* Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    const auto* Main=Model?Model->Equipped():nullptr;
    const auto* Off=Main?Model->Equipped(Main->Cell==6?8:11):nullptr;
    if(!Main||!Off||Model->ActiveProductionTool()||!ColdSteelInventory::IsDualPistol(*Off))return false;
    const bool Dual=ColdSteelInventory::IsDualPistol(*Main)||ColdSteelInventory::UsesStaffMelee(*Main);
    return Dual&&(Item.InstanceId==Main->InstanceId||Item.InstanceId==Off->InstanceId);
}
FGunsmithStats UGunsmithSystem::CalculateItem(const FColdSteelItem& Item,const FGunsmithParts& Parts) const
{
    // Assembly quality now enters ProcessedDamage alongside forging; it no longer changes handling.
    auto Stats=Calculate(Item.Definition,Parts,HasUnsupportedForegrip(Item));
    if(DesertEagleFerro::IsInstalledParts(Item.Definition,Parts) && DesertEagleFerro::SingleSelected(Item))
        DesertEagleFerro::ApplySingleStats(Stats);
    if(Weapon(Item.Definition)||IsBow(Item.Definition))
        Stats.Range*=ColdSteelBasicScrolls::RangeMultiplier(Item);
    return Stats;
}
void UGunsmithSystem::Initialize(FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);Collection.InitializeDependency<UColdSteelStatusModel>();
    FString Text;
    if(!FFileHelper::LoadFileToString(Text,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData/gunsmith.json")))||!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Catalog)){UE_LOG(LogTemp,Error,TEXT("Gunsmith catalog unavailable"));return;}
    SlotKeys=Strings(Catalog,TEXT("slots"));CategoryNames=Strings(Catalog,TEXT("categories"));DefaultNames=Strings(Catalog,TEXT("defaults"));
    RSHSlotKeys=SlotKeys;RSHCategoryNames=CategoryNames;RSHDefaultNames=DefaultNames;
    RSHSlotKeys.Add(TEXT("grip_body"));RSHCategoryNames.Add(TEXT("握把本体"));RSHDefaultNames.Add(TEXT("原厂握把"));
    for(const auto& V:Catalog->GetArrayField(TEXT("weapons"))){
        const auto O=V->AsObject();FGunsmithWeapon W;W.Source=O;
        W.Id=O->GetStringField(TEXT("id"));W.Model=O->GetStringField(TEXT("model"));W.Name=O->GetStringField(TEXT("name"));W.Allowed=Strings(O,TEXT("allowed"));
        // Explicit opt-in only: firearms never stagger monsters unless the catalog
        // entry says so ("hit_stagger": true).
        O->TryGetBoolField(TEXT("hit_stagger"),W.bHitStagger);
        // 2026-10-19 用户规则：枪械默认不造成韧性伤害（精英以上的韧性条也不削），
        // 只有目录显式写 "toughness_damage": true 的枪才削韧。
        O->TryGetBoolField(TEXT("toughness_damage"),W.bToughnessDamage);
        // 霰弹枪（2026-10-19 用户规则）：只在有效射程内削韧，超出射程的命中不累积韧性。
        O->TryGetBoolField(TEXT("toughness_range_limited"),W.bToughnessRangeLimited);
        // Common numeric parts apply to every catalog weapon, including future entries.
        const TSharedPtr<FJsonObject>* Common=nullptr;
        bool InheritCommonOptions=true;
        O->TryGetBoolField(TEXT("inherit_common_options"),InheritCommonOptions);
        const bool bM249RightSeat=W.Id==TEXT("ue_m249");
        const bool b725Clamp=W.Id==TEXT("ue_725");
        if((InheritCommonOptions||W.Id==TEXT("ue_m24")||bM249RightSeat||b725Clamp)&&Catalog->TryGetObjectField(TEXT("common_options"),Common))
        {
            auto Options=O->GetObjectField(TEXT("options"));
            for(const auto& Slot:(*Common)->Values)
            {
                // M24 opts into common tactical devices through its advanced chassis.
                if((!InheritCommonOptions||bM249RightSeat)&&Slot.Key!=TacticalDeviceVariants::PrimarySlot)continue;
                W.Allowed.AddUnique(FString(*Slot.Key));
                TArray<TSharedPtr<FJsonValue>> Merged;
                const TArray<TSharedPtr<FJsonValue>>* Existing=nullptr;
                if(Options->TryGetArrayField(Slot.Key,Existing))Merged=*Existing;
                for(const auto& Entry:Slot.Value->AsArray())
                {
                    const FString Id=Entry->AsObject()->GetStringField(TEXT("id"));
                    if(b725Clamp && (Slot.Key!=TacticalDeviceVariants::PrimarySlot || Id!=SecondaryShield::Id))continue;
                    if(bM249RightSeat&&Id!=TacticalDeviceVariants::BlessedLaser&&Id!=SecondaryShield::Id)continue;
                    if(Id==SecondaryShield::Id&&!SecondaryShield::Supports(W.Id))continue;
                    if(Slot.Key==TEXT("optic")&&Id==ThermalScopeAssets::Id&&!ThermalScopeAssets::SupportsWeapon(W.Id))continue;
                    if(Slot.Key==TEXT("optic")&&Id==EOTech552Assets::Id&&!EOTech552Assets::SupportsWeapon(W.Id))continue;
                    if(Slot.Key==TEXT("optic")&&Id==LPVO1to6XAssets::Id&&!LPVO1to6XAssets::SupportsWeapon(W.Id))continue;
                    if(!Merged.ContainsByPredicate([&](const auto& V){return V->AsObject()->GetStringField(TEXT("id"))==Id;}))Merged.Add(Entry);
                }
                Options->SetArrayField(Slot.Key,Merged);
            }
        }
        // Class-exclusive shared parts use one authoritative option definition.
        // M249 deliberately opts out of the unrestricted common catalog.
        const TSharedPtr<FJsonObject>* LMGParts=nullptr;
        if(LMGStabilityGrip::Supports(W.Id)&&Catalog->TryGetObjectField(TEXT("lmg_options"),LMGParts))
        {
            auto Options=O->GetObjectField(TEXT("options"));
            for(const auto& Slot:(*LMGParts)->Values)
            {
                W.Allowed.AddUnique(FString(*Slot.Key));
                const TArray<TSharedPtr<FJsonValue>>* Existing=nullptr;
                TArray<TSharedPtr<FJsonValue>> Merged;
                if(Options->TryGetArrayField(Slot.Key,Existing))Merged=*Existing;
                for(const auto& Entry:Slot.Value->AsArray())
                {
                    const FString Id=Entry->AsObject()->GetStringField(TEXT("id"));
                    if(Slot.Key==TEXT("optic")&&Id==ThermalScopeAssets::Id&&!ThermalScopeAssets::SupportsWeapon(W.Id))continue;
                    if(Slot.Key==TEXT("optic")&&Id==EOTech552Assets::Id&&!EOTech552Assets::SupportsWeapon(W.Id))continue;
                    if(Slot.Key==TEXT("optic")&&Id==LPVO1to6XAssets::Id&&!LPVO1to6XAssets::SupportsWeapon(W.Id))continue;
                    if(!Merged.ContainsByPredicate([&](const auto& V){return V->AsObject()->GetStringField(TEXT("id"))==Id;}))Merged.Add(Entry);
                }
                Options->SetArrayField(Slot.Key,Merged);
            }
        }
        PistolGripSurface::MergeOptions(Catalog,O,W.Allowed);
        // Both mounts share the same merged catalog, including common legendary
        // devices. The second slot is explicitly enabled only on long guns.
        if(TacticalDeviceVariants::SupportsSecondary(W.Id))
        {
            auto Options=O->GetObjectField(TEXT("options"));
            W.Allowed.AddUnique(TacticalDeviceVariants::SecondarySlot);
            Options->SetArrayField(TacticalDeviceVariants::SecondarySlot,Options->GetArrayField(TacticalDeviceVariants::PrimarySlot));
        }
        const auto B=O->GetObjectField(TEXT("base"));W.Ammo=B->GetStringField(TEXT("ammo_item_id"));
        W.Base.ADS=FMath::Loge(20.)/Num(B,TEXT("ads_smooth"),9.98577424518);W.Base.Capacity=Num(B,TEXT("mag_size"),30);
        W.Base.ADSPercent=Num(B,TEXT("ads_percent")); // Factory-mounted accessory costs; removal offsets this value.
        W.Base.Recoil=Num(B,TEXT("recoil"),100);W.Base.Shake=Num(B,TEXT("camera_shake"),100);W.Base.Interval=Num(B,TEXT("fire_interval"),.13);
        W.Base.StabilityMultiplier=Num(B,TEXT("stability_mult"),1);
        // 稳定型武器的两个专属系数：连点扩散增速/上限、移动与滞空的后坐力放大（1 = 参考枪）。
        W.Base.SpreadGrowth=Num(B,TEXT("spread_growth_mult"),1);W.Base.RecoilLoad=Num(B,TEXT("recoil_load_mult"),1);
        W.Base.HorizontalRecoil=Num(B,TEXT("horizontal_recoil_mult"),1);
        // 空仓换弹系数：只作用于 resolved 时长，Base.EmptyReload 仍是动画原长，
        // 由角色端按 ClipLength/时长 换算播放速率，实现"加速而不是裁剪"。
        W.Base.EmptyReloadMult=Num(B,TEXT("empty_reload_mult"),1);
        W.Base.BurstCount=FMath::Max(1,int32(Num(B,TEXT("burst_count"),1)));
        W.Base.BurstDelay=FMath::Max(0.,Num(B,TEXT("burst_delay")));
        W.Base.Reload=Num(B,TEXT("reload_time"),1.5);W.Base.EmptyReload=Num(B,TEXT("empty_reload_time"));if(W.Base.EmptyReload<=0)W.Base.EmptyReload=W.Base.Reload;
        // M1911 uses its imported action lengths as the base for both stats and
        // playback. Attachment reload multipliers still scale the whole action.
        if(W.Id==DanWesson715WeaponAssets::Definition)
        {
            W.Base.Reload=DanWesson715WeaponAssets::SingleDuration(W.Base.Capacity-1);
            W.Base.EmptyReload=DanWesson715WeaponAssets::SingleDuration(W.Base.Capacity, true);
            if(auto* Clip=LoadObject<UAnimSequence>(nullptr,*DanWesson715WeaponAssets::SingleAnimationPath(1,W.Base.Capacity-1)))W.Base.Reload=Clip->GetPlayLength();
            if(auto* Clip=LoadObject<UAnimSequence>(nullptr,*DanWesson715WeaponAssets::SingleAnimationPath(0,W.Base.Capacity)))W.Base.EmptyReload=Clip->GetPlayLength();
        }
        if (W.Id == NightjarAssets::Definition)
        {
            if (const auto* Clip=LoadObject<UAnimSequence>(nullptr,*NightjarAssets::AnimationPath(TEXT("reload"))))
                W.Base.Reload=Clip->GetPlayLength();
            if (const auto* Clip=LoadObject<UAnimSequence>(nullptr,*NightjarAssets::AnimationPath(TEXT("reload_empty"))))
                W.Base.EmptyReload=Clip->GetPlayLength();
        }
        if (W.Id == DesertEagleAssets::Definition)
        {
            if (const auto* Clip = LoadObject<UAnimSequence>(nullptr, *DesertEagleAssets::AnimationPath(TEXT("reload"))))
                W.Base.Reload = Clip->GetPlayLength();
            if (const auto* Clip = LoadObject<UAnimSequence>(nullptr, *DesertEagleAssets::AnimationPath(TEXT("reload_empty"))))
                W.Base.EmptyReload = Clip->GetPlayLength();
        }
        if(W.Id==TEXT("ue_m1911") || W.Id==G18WeaponAssets::Definition || W.Id==PitViper2011WeaponAssets::Definition)
        {
            if(auto* Clip=LoadObject<UAnimSequence>(nullptr,*(W.Id==PitViper2011WeaponAssets::Definition ? PitViper2011WeaponAssets::AnimationPath(TEXT("reload")) : W.Id==G18WeaponAssets::Definition ? G18WeaponAssets::AnimationPath(TEXT("reload")) : M1911WeaponAssets::AnimationPath(TEXT("reload")))))W.Base.Reload=Clip->GetPlayLength();
            if(auto* Clip=LoadObject<UAnimSequence>(nullptr,*(W.Id==PitViper2011WeaponAssets::Definition ? PitViper2011WeaponAssets::AnimationPath(TEXT("reload_empty")) : W.Id==G18WeaponAssets::Definition ? G18WeaponAssets::AnimationPath(TEXT("reload_empty")) : M1911WeaponAssets::AnimationPath(TEXT("reload_empty")))))W.Base.EmptyReload=Clip->GetPlayLength();
        }
        // 腰射散布系数：参考静止锥是 0.0175 rad/轴（GetHipSpread 的 ×2 括号内），
        // 本枪系数与配件 hip_spread_mult 连乘后驱动真实锥角与准星内缘；1 = 参考枪，0 = 无腰射散布。
        W.Base.Spread=Num(B,TEXT("spread_mult"),1);
        W.Base.Damage=Num(B,TEXT("damage"),25);W.Base.Speed=Num(B,TEXT("bullet_speed"),90);W.Base.Range=Num(B,TEXT("effective_range"),40);
        for(const auto& S:O->GetObjectField(TEXT("options"))->Values){TArray<FGunsmithOption> Options;
            for(const auto& Entry:S.Value->AsArray()){const auto P=Entry->AsObject();FGunsmithOption A;A.Id=P->GetStringField(TEXT("id"));
                if(A.Id==SecondaryShield::Id&&!SecondaryShield::Supports(W.Id))continue;
                if(S.Key==TEXT("optic")&&A.Id==ThermalScopeAssets::Id&&!ThermalScopeAssets::SupportsWeapon(W.Id))continue;
                if(S.Key==TEXT("optic")&&A.Id==EOTech552Assets::Id&&!EOTech552Assets::SupportsWeapon(W.Id))continue;
                if(S.Key==TEXT("optic")&&A.Id==LPVO1to6XAssets::Id&&!LPVO1to6XAssets::SupportsWeapon(W.Id))continue;
                A.Name=P->GetStringField(TEXT("name"));A.Description=P->GetStringField(TEXT("description"));
                for(const auto& E:P->GetArrayField(TEXT("effects")))A.Effects.Emplace(E->AsObject()->GetStringField(TEXT("text")),Num(E->AsObject(),TEXT("benefit")));
                P->TryGetStringField(TEXT("appearance"),A.Appearance);
                A.ReadSpecialEffects(P);
                ColdSteelGunsmithText::NormalizeOption(A,ColdSteelGunsmithText::EOptionDomain::Firearm);
                const auto T=P->GetObjectField(TEXT("stats"));A.ADS=Num(T,TEXT("ads_percent"));A.Recoil=Num(T,TEXT("recoil_mult"),1);A.Shake=Num(T,TEXT("shake_mult"),1);A.Stability=Num(T,TEXT("stability_mult"),1);
                A.EquipSpeedBonus=Num(T,TEXT("equip_speed_bonus"));
                A.FirearmShotDamageMultiplier=Num(T,TEXT("shot_damage_mult"),1.);
                A.FirearmMagicFromPhysical=FMath::Max(0.,Num(T,TEXT("magic_from_physical")));
                A.FirearmPhysicalDamageMultiplier=Num(T,TEXT("physical_damage_mult"),1.);
                A.FirearmArmorPenetration=FMath::Clamp(Num(T,TEXT("physical_armor_penetration")),0.,1.);
                T->TryGetBoolField(TEXT("semi_auto_only"),A.bSemiAutoOnly);
                A.FirearmCriticalDamageBonus=Num(T,TEXT("crit_damage_bonus"));
                A.CriticalStunSeconds=Num(T,TEXT("critical_stun_seconds"));
                double IntervalSeconds=0.;
                A.Interval=T->TryGetNumberField(TEXT("fire_interval_seconds"),IntervalSeconds) && IntervalSeconds>0. && W.Base.Interval>0.
                    ?IntervalSeconds/W.Base.Interval:Num(T,TEXT("fire_interval_mult"),1);
                A.ADSSeconds=Num(T,TEXT("ads_seconds"));A.Speed=Num(T,TEXT("bullet_speed_mult"),1);A.Spread=Num(T,TEXT("hip_spread_mult"),1);A.Range=Num(T,TEXT("range_mult"),1);A.Reload=Num(T,TEXT("reload_mult"),1);A.EmptyReload=Num(T,TEXT("empty_reload_mult"),A.Reload);A.Magazine=Num(T,TEXT("mag_delta"));Options.Add(A);
            }W.Options.Add(FString(*S.Key),Options);
        }Weapons.Add(W.Id,W);
    }
    LoadMeleeCatalog();
    LoadWarhammerCatalog();
    LoadToolCatalog();
    LoadShieldCatalog();
    LoadBowCatalog();
    LoadStaffCatalog();
}
void UGunsmithSystem::Deinitialize(){Close();Super::Deinitialize();}
const FGunsmithWeapon* UGunsmithSystem::Weapon(const FString& D)const{return Weapons.Find(D);}
FString UGunsmithSystem::CategoryLabel(const FString& Definition,const FString& Slot) const
{
    if(Definition==TEXT("ue_m24")&&Slot==TEXT("stock"))return TEXT("枪托");
    if(Slot==TacticalDeviceVariants::PrimarySlot&&Definition==DefinitionId&&
        SingleByReceiver(Definition,Preview))
        return TEXT("战术挂件");
    if(Slot==TacticalDeviceVariants::PrimarySlot&&TacticalDeviceVariants::SupportsSecondary(Definition))return TEXT("战术挂件Ⅰ");
    if(Slot==TEXT("reargrip") && PistolGripSurface::Supports(Weapon(Definition)))return TEXT("握把防滑纹");
    const int32 Index=Slots(Definition).IndexOfByKey(Slot);
    const auto& Names=Categories(Definition);
    return Names.IsValidIndex(Index)?Names[Index]:TEXT("配件");
}
const FGunsmithOption* UGunsmithSystem::Option(const FString& D,const FString& S,const FString& Id)const{const auto* W=ModifiableWeapon(D);if(!W||!W->Allowed.Contains(S))return nullptr;const auto* A=W->Options.Find(S);return A?A->FindByPredicate([&](const auto& V){return V.Id==Id;}):nullptr;}
FGunsmithParts UGunsmithSystem::Normalize(const FString& D,const FGunsmithParts& Input)const
{
    FGunsmithParts Result;
    for(const auto& P:Input)
    {
        FString Slot=P.Key;
        // Single mounts keep the original primary or promote a secondary-only save.
        if(RetiredSecondary(D)
            && Slot==TacticalDeviceVariants::SecondarySlot)
        {
            const FString Primary=Input.FindRef(TacticalDeviceVariants::PrimarySlot);
            if(Primary!=TEXT("false") && Option(D,TacticalDeviceVariants::PrimarySlot,Primary))continue;
            Slot=TacticalDeviceVariants::PrimarySlot;
        }
        // Earlier PKM instances stored the optional bipod in the grip slot.
        // Only an explicitly installed old bipod migrates; empty/new loadouts
        // stay empty, and an explicit new-slot choice always wins.
        if(D==TEXT("ue_pkm_lowpoly") && Slot==TEXT("underbarrel") && P.Value==TEXT("pkm_bipod"))
        {
            if(Input.Contains(TEXT("bipod")))continue;
            Slot=TEXT("bipod");
        }
        FString Id=(Slot==TEXT("blade_2")||(ColdSteelFrostRunes::IsWarhammer(D)&&Slot==TEXT("rune")))?
            ColdSteelFrostRunes::Upgrade(D,P.Value):P.Value;
        // M24's named iron sight and its no-optic option use the same assembly.
        if(D==TEXT("ue_m24")&&Slot==TEXT("optic")&&Id==TEXT("m24_palma_iron"))Id=TEXT("none");
        if(D==RSH12WeaponAssets::Definition && Slot==TEXT("optic"))Id=RSH12OpticAssets::Upgrade(Id);
        if(Slot==TEXT("stock")&&Id==TEXT("true"))Id=TEXT("compact");
        if(D==QBZ191Obsidian::Weapon && Slot==TEXT("stock"))Id=QBZ191Obsidian::ResolveStock(Id);
        if(IsBow(D)&&Slot==TEXT("riser")&&Id==TEXT("woodcrafted_heavy"))Id=TEXT("heavy_limb");
        if(Id!=TEXT("false")&&Option(D,Slot,Id))Result.Add(Slot,Id);
    }
    if(D==ColdSteelFrostRunes::Zhanmadao)
        if(const TCHAR* Rune=ColdSteelFrostRunes::LegacyBladeRune(D,Input.FindRef(TEXT("blade_1"))))
            Result.Add(TEXT("blade_2"),Rune);
    // Remove locked upgrades before filling the vacated slots with their catalog defaults.
    if(D==TEXT("ue_m24")&&!M24Attachments::AdvancedInterfacesUnlocked(Result))
    {
        for(auto It=Result.CreateIterator();It;++It)
            if(RequiresM24AdvancedAction(It.Key(),It.Value()))It.RemoveCurrent();
    }
    if(D==ASH12Eclipse::Weapon)
    {
        const FString Body=Result.FindRef(ASH12Eclipse::Slot);
        const FString Cell=Result.FindRef(TEXT("magazine"));
        if(ASH12Eclipse::IsLegend(Body))
        {
            // Preserve the capacity of older RoseLine saves with the generic extension.
            const TCHAR* DefaultCell=Body==ASH12Eclipse::Id?ASH12Eclipse::Magazine:
                Cell==TEXT("ext_mag")?ASH12Eclipse::RoseLong:ASH12Eclipse::RoseMagazine;
            if(!ASH12Eclipse::AllowsMagazine(Body,Cell) && Option(D,TEXT("magazine"),DefaultCell))
                Result.Add(TEXT("magazine"),DefaultCell);
            if(!ASH12Eclipse::IsPad(Result.FindRef(TEXT("stock"))) && Option(D,TEXT("stock"),ASH12Eclipse::MatchingPad(Body)))
                Result.Add(TEXT("stock"),ASH12Eclipse::MatchingPad(Body));
        }
        else if(!ASH12Eclipse::AllowsMagazine(Body,Cell))Result.Remove(TEXT("magazine"));
    }
    // Named factory parts are real options with stats.
    const auto* W=ModifiableWeapon(D);
    const TSharedPtr<FJsonObject>* Factory=nullptr;
    if(W && W->Source && W->Source->TryGetObjectField(TEXT("default_parts"),Factory))
        for(const auto& P:(*Factory)->Values)
        {
            const FString Slot(*P.Key);
            FString Id;
            if(!Result.Contains(Slot) && P.Value->TryGetString(Id) && Option(D,Slot,Id))
                Result.Add(Slot,Id);
        }
    // Single-station bodies keep an existing primary or inherit a lone secondary.
    // One generator per item even for legacy saves and directly supplied part maps.
    if(Result.FindRef(TacticalDeviceVariants::PrimarySlot)==SecondaryShield::Id
        &&Result.FindRef(TacticalDeviceVariants::SecondarySlot)==SecondaryShield::Id)
        Result.Remove(TacticalDeviceVariants::SecondarySlot);
    if(SingleByReceiver(D,Result))
    {
        const FString Secondary=Result.FindRef(TacticalDeviceVariants::SecondarySlot);
        if(!Result.Contains(TacticalDeviceVariants::PrimarySlot)&&TacticalDeviceVariants::IsDevice(Secondary))
            Result.Add(TacticalDeviceVariants::PrimarySlot,Secondary);
        Result.Remove(TacticalDeviceVariants::SecondarySlot);
    }
    // Apply after defaults so an old save or a factory fallback cannot restore a blocked slot.
    IntegratedMuzzleRules::RemoveBlockedMuzzle(D,Result);
    return Result;
}
FGunsmithParts UGunsmithSystem::Installed(const FColdSteelItem& I)const
{
    if(IsStaff(I.Definition))return Normalize(I.Definition,ColdSteelStaff::Installed(I));
    FGunsmithParts P;const auto O=ColdSteelItemData::Read(I.Data);const TSharedPtr<FJsonObject>* Parts=nullptr;
    if(O&&O->TryGetObjectField(TEXT("gunsmith_parts"),Parts))for(const auto& Pair:(*Parts)->Values){FString Value;if(Pair.Value->Type==EJson::Boolean)Value=Pair.Value->AsBool()?TEXT("true"):TEXT("false");else if(Pair.Value->Type==EJson::String)Value=Pair.Value->AsString();P.Add(FString(*Pair.Key),Value);}
    return Normalize(I.Definition,P);
}
double UGunsmithSystem::PelletSpreadMultiplier(const FString& D,const FGunsmithParts& P) const
{
    const auto* W=Weapon(D);
    const auto* Id=P.Find(TEXT("muzzle"));
    if(!W||W->Ammo!=TEXT("ammo_12g")||!Id||!Option(D,TEXT("muzzle"),*Id))return 1.;
    // Read the already-loaded catalog. No file access, profile reconstruction,
    // or new reflected layout is needed for this optional muzzle attribute.
    const auto Options=W->Source->GetObjectField(TEXT("options"));
    const TArray<TSharedPtr<FJsonValue>>* Entries=nullptr;
    if(Options->TryGetArrayField(TEXT("muzzle"),Entries))
        for(const auto& Entry:*Entries)
        {
            const auto O=Entry->AsObject();
            if(O->GetStringField(TEXT("id"))==*Id)
                return FMath::Max(0.,Num(O->GetObjectField(TEXT("stats")),TEXT("pellet_spread_mult"),1.));
        }
    return 1.;
}
FGunsmithStats UGunsmithSystem::Calculate(const FString& D,const FGunsmithParts& P,bool bUnsupportedForegrip,const FString* ExcludeForComparison)const
{
    const auto* W=ModifiableWeapon(D);if(!W)return {};auto R=W->Base;
    if(IsStaff(D)){R.ActiveParts=Normalize(D,P).Num();return R;}
    if(IsBow(D))
    {
        for(const auto& Pair:Normalize(D,P))
        {
            const auto& M=Option(D,Pair.Key,Pair.Value)->Bow;
            R.Bow.Damage*=M.Damage;R.Bow.Speed*=M.Speed;R.Bow.Stamina*=M.Stamina;
            R.Bow.ShotDamage*=M.ShotDamage;R.Bow.PhysicalDamage*=M.PhysicalDamage;R.Bow.Range*=M.Range;R.Bow.CriticalDamageBonus+=M.CriticalDamageBonus;
            // Legacy draw_mult is a duration factor: /0.8 means +25% speed.
            R.Bow.DrawSpeedBonus+=M.DrawSpeedBonus+1./FMath::Max(.05,M.Draw)-1.;
            R.Bow.RhythmWindowBonus+=M.RhythmWindowBonus;
            R.Bow.Nock*=M.Nock;R.Bow.ChargeStamina*=M.ChargeStamina;R.Bow.Sway*=M.Sway;R.Bow.Spread*=M.Spread;R.Bow.ADS*=M.ADS;
            R.Bow.PiercingDamage*=M.PiercingDamage;
            R.Bow.MagicDamage*=M.MagicDamage;
            R.Bow.ManaCost*=M.ManaCost;
            ++R.ActiveParts;
        }
        R.Bow.Draw=1./FMath::Max(.05,1.+R.Bow.DrawSpeedBonus);
        R.Damage*=R.Bow.Damage;R.Interval*=R.Bow.Draw;R.Speed*=R.Bow.Speed;R.ADS*=R.Bow.ADS;
        R.Damage*=R.Bow.ShotDamage*R.Bow.PhysicalDamage;R.Range*=R.Bow.Range;
        return R;
    }
    if(IsMelee(D))
    {
        for(const auto& Pair:Normalize(D,P))
        {
            const auto& M=Option(D,Pair.Key,Pair.Value)->Melee;
            R.Melee.Damage*=M.Damage;R.Melee.PhysicalDamage*=M.PhysicalDamage;R.Melee.AttackSpeed*=M.AttackSpeed;R.Melee.Range*=M.Range;
            R.Melee.NormalAttackStamina*=M.NormalAttackStamina;
            R.Melee.PhysicalDefenseMultiplier*=M.PhysicalDefenseMultiplier;
            R.Melee.Stamina*=M.Stamina;R.Melee.BlockStamina*=M.BlockStamina;R.Melee.HitReaction*=M.HitReaction;R.Melee.BlockReduction*=M.BlockReduction;
            R.Melee.KillStaminaMaxRatio=FMath::Clamp(R.Melee.KillStaminaMaxRatio+M.KillStaminaMaxRatio,0.,1.);
            R.Melee.ToughnessDamage*=M.ToughnessDamage;
            R.Melee.PhysicalArmorPenetration=FMath::Clamp(R.Melee.PhysicalArmorPenetration+M.PhysicalArmorPenetration,0.,1.);
            R.Melee.ComboSecond*=M.ComboSecond;R.Melee.ComboThird*=M.ComboThird;
            R.Melee.ComboThirdToughness*=M.ComboThirdToughness;
            R.Melee.SkillCooldown*=M.SkillCooldown;
            R.Melee.MartialCooldown*=M.MartialCooldown;
            R.Melee.MartialDamage*=M.MartialDamage;R.Melee.MartialRange*=M.MartialRange;
            R.Melee.MagicCooldown*=M.MagicCooldown;R.Melee.MagicDamage*=M.MagicDamage;R.Melee.MagicAttack*=M.MagicAttack;
            R.Melee.RuneBladeCountAdd+=M.RuneBladeCountAdd;
            R.Melee.RuneBladeDamageMultiplier=FMath::Max(R.Melee.RuneBladeDamageMultiplier,M.RuneBladeDamageMultiplier);
            R.Melee.RuneBladeMagicDamage*=M.RuneBladeMagicDamage;
            R.Melee.RuneBladeCountOverride=FMath::Max(R.Melee.RuneBladeCountOverride,M.RuneBladeCountOverride);
            R.Melee.RuneBladeBlastRadius=FMath::Max(R.Melee.RuneBladeBlastRadius,M.RuneBladeBlastRadius);
            R.Melee.RuneBladeCooldown*=M.RuneBladeCooldown;
            R.Melee.MagicCost*=M.MagicCost;
            R.Melee.HeavyDamage*=M.HeavyDamage;R.Melee.Knockback*=M.Knockback;
            R.Melee.AllAttackKnockback*=M.AllAttackKnockback;
            R.Melee.AllAttackDamage*=M.AllAttackDamage;
            R.Melee.CriticalChanceAdd+=M.CriticalChanceAdd;
            R.Melee.MeleeCriticalChanceAdd+=M.MeleeCriticalChanceAdd;
            R.Melee.MeleeCriticalDamageBonus+=M.MeleeCriticalDamageBonus;
            R.Melee.ZhenmoSeconds+=M.ZhenmoSeconds;
            R.Melee.ZhenmoRadiusCM+=M.ZhenmoRadiusCM;
            R.Melee.ZhenmoDamageTakenBonus+=M.ZhenmoDamageTakenBonus;
            R.Melee.ZhenmoSlow+=M.ZhenmoSlow;
            R.Melee.JingangBonus+=M.JingangBonus;
            R.Melee.JingangHighThreshold+=M.JingangHighThreshold;
            R.Melee.JingangLowThreshold+=M.JingangLowThreshold;
            R.Melee.JingangLeechSeconds+=M.JingangLeechSeconds;
            R.Melee.JingangLeechRatio+=M.JingangLeechRatio;
            R.Melee.PanChiSeconds=FMath::Max(R.Melee.PanChiSeconds,M.PanChiSeconds);
            R.Melee.PanChiMaxStacks=FMath::Max(R.Melee.PanChiMaxStacks,M.PanChiMaxStacks);
            R.Melee.PanChiToughnessPerStack=FMath::Max(R.Melee.PanChiToughnessPerStack,M.PanChiToughnessPerStack);
            R.Melee.PanChiCooldown=FMath::Max(R.Melee.PanChiCooldown,M.PanChiCooldown);
            R.Melee.PanChiRadiusCM=FMath::Max(R.Melee.PanChiRadiusCM,M.PanChiRadiusCM);
            R.Melee.PanChiAngleDegrees=FMath::Max(R.Melee.PanChiAngleDegrees,M.PanChiAngleDegrees);
            R.Melee.PanChiPullCM=FMath::Max(R.Melee.PanChiPullCM,M.PanChiPullCM);

            R.Melee.HeavyDamageAdd+=M.HeavyDamageAdd;
            R.Melee.WhirlwindDamageAdd+=M.WhirlwindDamageAdd;
            R.Melee.HeavyChargeSpeedBonus+=M.HeavyChargeSpeedBonus;
            R.Melee.OathHeavyPhysical*=M.OathHeavyPhysical;
            R.Melee.OathChargeStamina*=M.OathChargeStamina;
            R.Melee.PhysicalAttackAdd+=M.PhysicalAttackAdd;
            R.Melee.PhysicalAttackMultiplier*=M.PhysicalAttackMultiplier;
            R.Melee.HeavyReleaseStamina*=M.HeavyReleaseStamina;
            R.Melee.HeavyToughness*=M.HeavyToughness;
            R.Melee.CooldownReduceSecondsPerHit+=M.CooldownReduceSecondsPerHit;
            R.Melee.QuickCombatDamageAdd+=M.QuickCombatDamageAdd;
            R.Melee.QuickCombatKnockback*=M.QuickCombatKnockback;
            R.Melee.QuickCombatRange*=M.QuickCombatRange;
            R.Melee.QuickCombatToughness*=M.QuickCombatToughness;
            R.Melee.QuickCombatBleedChance=FMath::Max(R.Melee.QuickCombatBleedChance,M.QuickCombatBleedChance);
            R.Melee.MeleeHitBleedStacks+=M.MeleeHitBleedStacks;
            R.Melee.QuickCombatRuneVulnerability=FMath::Max(R.Melee.QuickCombatRuneVulnerability,M.QuickCombatRuneVulnerability);
            R.Melee.QuickCombatRuneVulnerabilitySeconds=FMath::Max(R.Melee.QuickCombatRuneVulnerabilitySeconds,M.QuickCombatRuneVulnerabilitySeconds);
            R.Melee.QuickCombatTigerRoarToughnessBonus=FMath::Max(R.Melee.QuickCombatTigerRoarToughnessBonus,M.QuickCombatTigerRoarToughnessBonus);
            R.Melee.QuickCombatTigerRoarSeconds=FMath::Max(R.Melee.QuickCombatTigerRoarSeconds,M.QuickCombatTigerRoarSeconds);
            R.Melee.QuickCombatPhysicalVulnerabilityBonus=FMath::Max(R.Melee.QuickCombatPhysicalVulnerabilityBonus,M.QuickCombatPhysicalVulnerabilityBonus);
            R.Melee.QuickCombatPhysicalVulnerabilitySeconds=FMath::Max(R.Melee.QuickCombatPhysicalVulnerabilitySeconds,M.QuickCombatPhysicalVulnerabilitySeconds);
            R.Melee.bQuickCombatAOE|=M.bQuickCombatAOE;
            R.Melee.bQuickCombatUsesWeaponDamage|=M.bQuickCombatUsesWeaponDamage;
            R.Melee.RuneIntelligence+=M.RuneIntelligence;R.Melee.RuneWisdom+=M.RuneWisdom;
            R.Melee.InnateErosionMultiplier*=M.InnateErosionMultiplier;
            R.Melee.TimeSandEchoRatio=FMath::Max(R.Melee.TimeSandEchoRatio,M.TimeSandEchoRatio);
            R.Melee.TimeSandEchoDelay=FMath::Max(R.Melee.TimeSandEchoDelay,M.TimeSandEchoDelay);
            R.Melee.HitHealthReturnRatio+=M.HitHealthReturnRatio;
            R.Melee.HitManaReturnRatio+=M.HitManaReturnRatio;
            R.Melee.RuneVulnerability=FMath::Max(R.Melee.RuneVulnerability,M.RuneVulnerability);
            R.Melee.RuneVulnerabilitySeconds=FMath::Max(R.Melee.RuneVulnerabilitySeconds,M.RuneVulnerabilitySeconds);
            R.Melee.ParryWindow*=M.ParryWindow;R.Melee.RiposteSpeed*=M.RiposteSpeed;R.Melee.RiposteStamina*=M.RiposteStamina;
            R.Melee.RiposteSeconds=FMath::Max(R.Melee.RiposteSeconds,M.RiposteSeconds);
            R.Melee.ClovenSeconds=FMath::Max(R.Melee.ClovenSeconds,M.ClovenSeconds);
            R.Melee.ClovenPhysical*=M.ClovenPhysical;R.Melee.ClovenToughness*=M.ClovenToughness;
            R.Melee.DamageTaken*=M.DamageTaken;R.Melee.DodgeStamina*=M.DodgeStamina;R.Melee.SprintStamina*=M.SprintStamina;
            R.Melee.DragonSeconds=FMath::Max(R.Melee.DragonSeconds,M.DragonSeconds);
            R.Melee.DragonCooldown=FMath::Max(R.Melee.DragonCooldown,M.DragonCooldown);
            R.Melee.DragonDamage*=M.DragonDamage;R.Melee.DragonToughness+=M.DragonToughness;
            R.Melee.PhoenixSeconds=FMath::Max(R.Melee.PhoenixSeconds,M.PhoenixSeconds);
            R.Melee.PhoenixCooldown=FMath::Max(R.Melee.PhoenixCooldown,M.PhoenixCooldown);
            R.Melee.PhoenixSpeed*=M.PhoenixSpeed;
            R.Melee.PhoenixHealRatio=FMath::Max(R.Melee.PhoenixHealRatio,M.PhoenixHealRatio);
            R.Melee.PhoenixHealHits=FMath::Max(R.Melee.PhoenixHealHits,M.PhoenixHealHits);
            ++R.ActiveParts;
        }
        R.Damage*=R.Melee.Damage*R.Melee.PhysicalDamage*R.Melee.AllAttackDamage;R.Interval/=R.Melee.AttackSpeed;R.Range*=R.Melee.Range;
        return R;
    }
    if(IsTool(D))
    {
        // 采集工具：倍率相乘、绝对值相加；采集与自卫共用这一份结果，UI 不二次换算。
        for(const auto& Pair:Normalize(D,P))
        {
            const auto& T=Option(D,Pair.Key,Pair.Value)->Tool;
            R.Tool.Damage*=T.Damage;R.Tool.AttackSpeed*=T.AttackSpeed;R.Tool.Stamina*=T.Stamina;
            R.Tool.CombatReach*=T.CombatReach;R.Tool.ToughnessDamage*=T.ToughnessDamage;
            R.Tool.HarvestYield*=T.HarvestYield;R.Tool.HarvestReach*=T.HarvestReach;
            R.Tool.HarvestRadiusAddCM+=T.HarvestRadiusAddCM;
            R.Tool.BonusHarvestChance+=T.BonusHarvestChance;
            R.Tool.CriticalChanceAdd+=T.CriticalChanceAdd;
            R.Tool.HarvestHitsAdd+=T.HarvestHitsAdd;
            ++R.ActiveParts;
        }
        R.Tool.BonusHarvestChance=FMath::Clamp(R.Tool.BonusHarvestChance,0.,1.);
        R.Tool.CriticalChanceAdd=FMath::Max(0.,R.Tool.CriticalChanceAdd);
        R.Damage*=R.Tool.Damage;
        R.Interval/=FMath::Clamp(R.Tool.AttackSpeed,.25,4.);
        R.Range*=R.Tool.CombatReach;
        return R;
    }
    if(IsShield(D))
    {
        for(const auto& Pair:Normalize(D,P))
        {
            const auto& S=Option(D,Pair.Key,Pair.Value)->Shield;
            R.Shield.PhysicalDefense*=S.PhysicalDefense;
            R.Shield.PhysicalDefenseAdd+=S.PhysicalDefenseAdd;
            R.Shield.MagicDefense*=S.MagicDefense;
            R.Shield.MagicDefenseAdd+=S.MagicDefenseAdd;
            R.Shield.GuardStamina*=S.GuardStamina;
            R.Shield.ParryWindow*=S.ParryWindow;
            R.Shield.ParryStun*=S.ParryStun;
            R.Shield.BlockReductionAdd+=S.BlockReductionAdd;
            R.Shield.SkillDamage*=S.SkillDamage;
            R.Shield.NonThrowSkillDamage*=S.NonThrowSkillDamage;
            R.Shield.BashKnockback*=S.BashKnockback;
            R.Shield.SkillCooldown*=S.SkillCooldown;
            R.Shield.SlamDamage*=S.SlamDamage;
            R.Shield.SlamBleedChance=FMath::Clamp(R.Shield.SlamBleedChance+S.SlamBleedChance,0.,1.);
            R.Shield.SlamBleedStacks+=S.SlamBleedStacks;
            if(S.SlamBleedSeconds>0.)
                R.Shield.SlamBleedSeconds=R.Shield.SlamBleedSeconds<=0.?S.SlamBleedSeconds:FMath::Max(R.Shield.SlamBleedSeconds,S.SlamBleedSeconds);
            R.Shield.ThrowDamage*=S.ThrowDamage;
            R.Shield.ThrowBleedChance=FMath::Clamp(R.Shield.ThrowBleedChance+S.ThrowBleedChance,0.,1.);
            R.Shield.ThrowBleedStacks+=S.ThrowBleedStacks;
            if(S.ThrowBleedSeconds>0.)
                R.Shield.ThrowBleedSeconds=R.Shield.ThrowBleedSeconds<=0.?S.ThrowBleedSeconds:FMath::Max(R.Shield.ThrowBleedSeconds,S.ThrowBleedSeconds);
            R.Shield.BashBleedChance=FMath::Clamp(R.Shield.BashBleedChance+S.BashBleedChance,0.,1.);
            R.Shield.BashBleedStacks+=S.BashBleedStacks;
            if(S.BashBleedSeconds>0.)
                R.Shield.BashBleedSeconds=R.Shield.BashBleedSeconds<=0.?S.BashBleedSeconds:FMath::Max(R.Shield.BashBleedSeconds,S.BashBleedSeconds);
            R.Shield.GuardMeleeReflectRatio=FMath::Clamp(R.Shield.GuardMeleeReflectRatio+S.GuardMeleeReflectRatio,0.,1.);
            R.Shield.ActionStamina*=S.ActionStamina;
            R.Shield.MartialCooldown*=S.MartialCooldown;
            R.Shield.RangedDamageReduction=FMath::Clamp(R.Shield.RangedDamageReduction+S.RangedDamageReduction,0.,0.75);
            R.Shield.PhysicalDamageReduction=FMath::Clamp(R.Shield.PhysicalDamageReduction+S.PhysicalDamageReduction,0.,0.75);
            R.Shield.MagicDamageReduction=FMath::Clamp(R.Shield.MagicDamageReduction+S.MagicDamageReduction,0.,0.75);
            R.Shield.GuardRangedStamina*=S.GuardRangedStamina;
            R.Shield.GuardMagicStamina*=S.GuardMagicStamina;
            R.Shield.GuardMoveSpeed*=S.GuardMoveSpeed;
            R.Shield.GuardRaiseSpeed*=S.GuardRaiseSpeed;
            R.Shield.ShieldThrowCooldown*=S.ShieldThrowCooldown;
            R.Shield.FirearmRecoil*=S.FirearmRecoil;
            R.Shield.FirearmStabilityBonus+=S.FirearmStabilityBonus;
            R.Shield.FirearmReloadSpeed*=S.FirearmReloadSpeed;
            R.Shield.bNotchedRim=R.Shield.bNotchedRim||S.bNotchedRim;
            ++R.ActiveParts;
        }
        return R;
    }
    if((D==DanWesson715WeaponAssets::Definition||D==RSH12WeaponAssets::Definition)
        &&Part(Normalize(D,P),DanWesson715WeaponAssets::ReloadDeviceSlot)==
            (D==RSH12WeaponAssets::Definition?RSH12WeaponAssets::Speedloader:DanWesson715WeaponAssets::Speedloader))
    {R.Reload=DanWesson715WeaponAssets::EmptyReload;R.EmptyReload=DanWesson715WeaponAssets::EmptyReload;}
    if((D==Super90WeaponAssets::Definition||D==M870WeaponAssets::Definition)
        &&Part(Normalize(D,P),TEXT("reload_device"))==Super90SpeedloaderAssets::Id)
    {
        // Catalog seconds describe the complete loader operation in this mode.
        // Keep the existing base speed increase and all later skill multipliers.
        const bool bM870=D==M870WeaponAssets::Definition;
        const float SingleRef=bM870?M870MW19Assets::SingleReload:Super90MW22Assets::SingleReload;
        const float FullRef=bM870?M870MW19Assets::FullReload:Super90MW22Assets::FullReload;
        R.Reload*=Super90SpeedloaderAssets::NormalPacedReferenceFor(bM870)/SingleRef;
        R.EmptyReload*=Super90SpeedloaderAssets::EmptyPacedReferenceFor(bM870)/FullRef;
    }
    auto NormalizedParts=Normalize(D,P);
    // A signature stock or magazine is automatically inserted by Normalize.
    // Compare after resolution so the item being described is actually absent.
    if(ExcludeForComparison && D==ASH12Eclipse::Weapon)NormalizedParts.Remove(*ExcludeForComparison);
    const FString ActiveLaser=TacticalDeviceVariants::ActiveLaserSlot(
        NormalizedParts.FindRef(TacticalDeviceVariants::PrimarySlot),NormalizedParts.FindRef(TacticalDeviceVariants::SecondarySlot));
    for(const auto& Pair:NormalizedParts)
    {
        if(D==TEXT("ue_m24")&&Pair.Value==TEXT("none"))continue;
        auto A=*Option(D,Pair.Key,Pair.Value);
        if(D==M24WeaponAssets::Definition&&(Pair.Key==TEXT("stock")||Pair.Key==TEXT("bolt")))
            R.M24BoltDurationScale*=FMath::Max(.01,A.Interval);
        // Installed geometry still counts, but only the strongest laser supplies
        // its entire modifier set. Removing it automatically activates the other.
        if(TacticalDeviceVariants::IsSlot(Pair.Key)&&TacticalDeviceVariants::IsLaser(Pair.Value)&&Pair.Key!=ActiveLaser)
        {++R.ActiveParts;continue;}
        if(bUnsupportedForegrip&&D==RSH12WeaponAssets::Definition&&Pair.Key==TEXT("underbarrel"))
        {
            // One-handed RSH keeps the weight/handling cost but receives no
            // support-hand benefit. Other slots and weapons are unchanged.
            A.ADS=FMath::Max(0.,A.ADS);A.ADSSeconds=FMath::Max(0.,A.ADSSeconds);
            A.Recoil=FMath::Max(1.,A.Recoil);A.Shake=FMath::Max(1.,A.Shake);
            A.Stability=FMath::Min(1.,A.Stability);A.Spread=FMath::Max(1.,A.Spread);
            A.Interval=FMath::Max(1.,A.Interval);A.Reload=FMath::Max(1.,A.Reload);A.EmptyReload=FMath::Max(1.,A.EmptyReload);
            A.Speed=FMath::Min(1.,A.Speed);A.Range=FMath::Min(1.,A.Range);A.Magazine=FMath::Min(0,A.Magazine);
            A.EquipSpeedBonus=FMath::Min(0.,A.EquipSpeedBonus);
        }
        R.EquipSpeedBonus+=A.EquipSpeedBonus;
        R.FirearmShotDamageMultiplier*=A.FirearmShotDamageMultiplier;
        R.FirearmMagicFromPhysical+=A.FirearmMagicFromPhysical;
        R.FirearmPhysicalDamageMultiplier*=A.FirearmPhysicalDamageMultiplier;
        R.FirearmArmorPenetration=FMath::Clamp(R.FirearmArmorPenetration+A.FirearmArmorPenetration,0.,1.);
        R.bSemiAutoOnly|=A.bSemiAutoOnly;
        R.FirearmCriticalDamageBonus+=A.FirearmCriticalDamageBonus;
        R.CriticalStunSeconds=FMath::Max(R.CriticalStunSeconds,A.CriticalStunSeconds);
        R.ADSPercent+=A.ADS;R.ADSSeconds+=A.ADSSeconds;R.RecoilMultiplier*=A.Recoil;R.ShakeMultiplier*=A.Shake;R.StabilityMultiplier*=A.Stability;R.Capacity+=A.Magazine;R.Interval*=A.Interval;R.Reload*=A.Reload;R.EmptyReload*=A.EmptyReload;R.Speed*=A.Speed;R.Range*=A.Range;R.Spread*=A.Spread;++R.ActiveParts;
    }
    if(D==TEXT("ue_m4a1")&&!M4A1MW19Assets::SupportsDefinition(D)&&Part(Normalize(D,P),TEXT("magazine"))==TEXT("large_drum"))
    {R.Reload*=M4DrumReloadTiming::NormalDurationScale;R.EmptyReload*=M4DrumReloadTiming::EmptyDurationScale;}
    // 空仓换弹系数只改实际时长，不动 W->Base.EmptyReload（动画原长）；
    // 角色端按 ClipLength/实际时长 求播放速率，动作与音效一起加速。
    R.EmptyReload*=FWeaponHandling::NonNegative(R.EmptyReloadMult);
    R.Reload=FMath::Max(.01, double(FWeaponHandling::NonNegative(R.Reload,1.f)));
    R.EmptyReload=FMath::Max(.01, double(FWeaponHandling::NonNegative(R.EmptyReload,1.f)));
    if(D==M24WeaponAssets::Definition)
        R.EmptyReload*=M24ReloadTiming::EmptyPacedFrames(M24ReloadTiming::EmptySourceFrames,float(R.M24BoltDurationScale))
            /(M24ReloadTiming::EmptySourceFrames+M24ReloadTiming::ExtraMagazineFrames);
    R.BurstDelay*=R.Interval/FMath::Max(.001,W->Base.Interval);
    R.ADS=FMath::Max(.001,double(FWeaponHandling::NonNegative(R.ADS*(1+R.ADSPercent)+R.ADSSeconds,.24f)));
    R.Spread=FWeaponHandling::NonNegative(R.Spread);
    R.Handling=FWeaponHandling::FromIndices(R.Recoil*R.RecoilMultiplier,R.Shake*R.ShakeMultiplier,R.StabilityMultiplier);
    R.Handling.SpreadGrowthScale=FWeaponHandling::NonNegative(R.SpreadGrowth);
    R.Handling.RecoilLoadScale=FWeaponHandling::NonNegative(R.RecoilLoad);
    R.Handling.HorizontalRecoilScale=FWeaponHandling::NonNegative(R.HorizontalRecoil);
    R.Recoil=R.Handling.RecoilIndex;R.Shake=R.Handling.ShakeIndex;return R;
}
bool UGunsmithSystem::Begin(const FString& Id)
{
    auto* Profile=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();const auto* I=Profile->FindItem(Id);
    if(!I||I->Place>1||!ModifiableWeapon(I->Definition))return false;
    InstanceId=Id;DefinitionId=I->Definition;Original=Installed(*I);Preview=Original;bOpen=true;DraftEnhanceLevelValue=0;
    Status=TEXT("选择配件预览，应用后保存");OnChanged.Broadcast();return true;
}
FString UGunsmithSystem::OptionLockReason(const FString& Slot,const FString& Id) const
{
    if(Slot==TEXT("muzzle") && Id!=TEXT("false"))
        if(const TCHAR* Reason=IntegratedMuzzleRules::LockReason(DefinitionId,Preview))return Reason;
    if(DefinitionId==ASH12Eclipse::Weapon)
    {
        const FString Body=Preview.FindRef(ASH12Eclipse::Slot);
        if(Slot==TEXT("stock") && ASH12Eclipse::IsLegend(Body) && !ASH12Eclipse::IsPad(Id))
            return TEXT("传说枪身保留专属后托，可切换托腮板");
        if(Slot==TEXT("magazine") && !ASH12Eclipse::AllowsMagazine(Body,Id))
            return ASH12Eclipse::IsLegend(Body)?TEXT("仅可安装当前枪身的专属弹匣"):TEXT("请先安装对应传说枪身");
    }
    if(Id==SecondaryShield::Id&&TacticalDeviceVariants::IsSlot(Slot))
    {
        const TCHAR* Other=Slot==TacticalDeviceVariants::PrimarySlot?TacticalDeviceVariants::SecondarySlot:TacticalDeviceVariants::PrimarySlot;
        if(Preview.FindRef(Other)==Id)return TEXT("每把枪只能安装一台次级护盾发生装置");
        if(DefinitionId==TEXT("ue_m24")&&!M24Attachments::AdvancedInterfacesUnlocked(Preview))
            return TEXT("需先安装先进枪机系统");
    }
    if(Slot==TacticalDeviceVariants::SecondarySlot&&Id!=TEXT("false")&&SingleByReceiver(DefinitionId,Preview))
        return TEXT("当前枪身仅支持一件战术挂件");
    if(DefinitionId==TEXT("ue_m24")&&RequiresM24AdvancedAction(Slot,Id)
        &&!M24Attachments::AdvancedInterfacesUnlocked(Preview))return TEXT("需先安装先进枪机系统");
    return FString();
}
bool UGunsmithSystem::Select(const FString& Slot,const FString& Id)
{
    if(!bOpen||!Option(DefinitionId,Slot,Id))return false;
    const FString Locked=OptionLockReason(Slot,Id);
    if(!Locked.IsEmpty()){Status=Locked;OnChanged.Broadcast();return false;}
    if(Part(Preview,Slot)==Id)return true;
    TArray<FString> RemovedParts;
    if(DefinitionId==TEXT("ue_m24")&&Slot==TEXT("body")&&Id==TEXT("false"))
    {
        for(const FString& Key:Slots(DefinitionId))
        {
            const FString* Value=Preview.Find(Key);
            if(Value&&RequiresM24AdvancedAction(Key,*Value))
                if(const auto* Removed=Option(DefinitionId,Key,*Value))RemovedParts.Add(Removed->Name);
        }
    }
    const bool LeavesModernChassis=DefinitionId==AKMRedRidge::Weapon&&Slot==AKMRedRidge::Slot
        &&Id!=AKMBlackFalcon::Id&&AKMBlackFalcon::TacticalUnlocked(Preview);
    const bool EntersEclipse=DefinitionId==ASH12Eclipse::Weapon && Slot==ASH12Eclipse::Slot && Id==ASH12Eclipse::Id;
    const bool LeavesEclipse=Slot==ASH12Eclipse::Slot && Id!=ASH12Eclipse::Id && ASH12Eclipse::IsSelected(DefinitionId,Preview);
    if(DefinitionId==ASH12Eclipse::Weapon && Slot==ASH12Eclipse::Slot && Id!=Preview.FindRef(Slot))
    {
        const FString LastBody=Preview.FindRef(Slot);
        const FString OldCell=Preview.FindRef(TEXT("magazine"));
        if(!ASH12Eclipse::AllowsMagazine(Id,OldCell))
        {
            if(!OldCell.IsEmpty())
                if(const auto* Removed=Option(DefinitionId,TEXT("magazine"),OldCell))
                    RemovedParts.Add(CategoryLabel(DefinitionId,TEXT("magazine"))+TEXT("·")+Removed->Name);
            Preview.Remove(TEXT("magazine"));
        }
        const FString LastPad=Preview.FindRef(TEXT("stock"));
        if(LastPad==ASH12Eclipse::MatchingPad(LastBody))Preview.Remove(TEXT("stock"));
        if(Id==Part(Original,Slot))
        {
            if(Original.Contains(TEXT("magazine")))Preview.Add(TEXT("magazine"),Original.FindRef(TEXT("magazine")));
            if(Original.Contains(TEXT("stock")))Preview.Add(TEXT("stock"),Original.FindRef(TEXT("stock")));
        }
    }
    const bool EntersRose=DefinitionId==ASH12Eclipse::Weapon && Slot==ASH12Eclipse::Slot && Id==ASH12Eclipse::RoseId;
    if(EntersRose)
    {
        if(const FString* MuzzleVal=Preview.Find(TEXT("muzzle")); MuzzleVal && *MuzzleVal!=TEXT("false"))
            if(const auto* Removed=Option(DefinitionId,TEXT("muzzle"),*MuzzleVal))
                RemovedParts.Add(CategoryLabel(DefinitionId,TEXT("muzzle"))+TEXT("·")+Removed->Name);
    }
    const bool bQBZBody=DefinitionId==QBZ191Obsidian::Weapon && Slot==TEXT("body");
    const bool EntersObsidian=bQBZBody&&Id==QBZ191Obsidian::Id;
    const bool EntersArgent=bQBZBody&&Id==QBZ191Argent::Id;
    const bool EntersAmethyst=DefinitionId==A762Amethyst::Weapon&&Slot==A762Amethyst::Slot&&Id==A762Amethyst::Id;
    const bool bDropsSecondary=(EntersArgent||EntersAmethyst||(Slot==TEXT("body")&&SingleByReceiver(DefinitionId,Id)))&&Preview.Contains(TacticalDeviceVariants::PrimarySlot)
        &&Preview.Contains(TacticalDeviceVariants::SecondarySlot);
    if(bQBZBody)
    {
        const FString Leaving=Preview.FindRef(Slot);
        if(Leaving!=Id && Original.FindRef(Slot)!=Leaving)
        {
            // Roll back only the outgoing preview's complimentary pieces in previously vacant slots.
            TMap<FString,FString> Added;
            if(Leaving==QBZ191Obsidian::Id)QBZ191Obsidian::Complete(Added);
            if(Leaving==QBZ191Argent::Id)QBZ191Argent::Complete(Added);
            for(const auto& Pair:Added)
                if(!Original.Contains(Pair.Key)&&Preview.FindRef(Pair.Key)==Pair.Value)Preview.Remove(Pair.Key);
        }
        if(EntersObsidian)QBZ191Obsidian::Complete(Preview);
        if(EntersArgent)QBZ191Argent::Complete(Preview);
    }
    if(Id==TEXT("false"))Preview.Remove(Slot);else Preview.Add(Slot,Id);
    if(DefinitionId==ASH12Eclipse::Weapon||DefinitionId==TEXT("ue_m24")||DefinitionId==AKMRedRidge::Weapon
        ||DefinitionId==M4EnergyAccelerator::Weapon||DefinitionId==HK416SilentHunter::Weapon
        ||DefinitionId==QBZ191Obsidian::Weapon||DefinitionId==A762Amethyst::Weapon)
        Preview=Normalize(DefinitionId,Preview);
    const TCHAR* BodyChange=EntersRose?TEXT("已切换至蔷薇线 · ROSELINE"):
        EntersEclipse?TEXT("已切换至蚀日 · ECLIPSE-X（同步装配蚀日弹匣）"):
        LeavesEclipse?TEXT("已换下蚀日 · ECLIPSE-X"):
        LeavesModernChassis?TEXT("已换下魔晶护盾系统"):TEXT("已换回原厂枪身");
    Status=bDropsSecondary?TEXT("已保留主槽，卸下副槽挂件。应用后保存。"):
        RemovedParts.IsEmpty()?TEXT("预览已更新，应用后保存")
        :FString::Printf(TEXT("%s，并卸下%s。应用后保存"),BodyChange,*FString::Join(RemovedParts,TEXT("、")));
    OnChanged.Broadcast();return true;
}
int32 UGunsmithSystem::CurrentEnhanceLevel()const
{
    if(!IsTool(DefinitionId))return 0;
    const auto* P=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();const auto* I=P?P->FindItem(InstanceId):nullptr;
    return I?ColdSteelToolEnhance::Level(*I):0;
}
bool UGunsmithSystem::CanEnhanceNow(int32& OutNextLevel)const
{
    OutNextLevel=0;
    const auto* P=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();const auto* I=P?P->FindItem(InstanceId):nullptr;
    if(!IsTool(DefinitionId)||!I)return false;
    return ColdSteelToolEnhance::CanEnhance(*I,OutNextLevel);
}
bool UGunsmithSystem::SetDraftEnhanceLevel(int32 Level)
{
    // 逐级 +1、不可降级、不可跳级：只有「当前等级+1」这一个值能被接受，其余一律拒绝并保持草稿不变。
    int32 Next=0;
    if(Level<=0||!CanEnhanceNow(Next)||Level!=Next)return false;
    if(DraftEnhanceLevelValue==Level)return true;
    DraftEnhanceLevelValue=Level;
    Status=TEXT("预览已更新，应用后保存");OnChanged.Broadcast();return true;
}
int32 UGunsmithSystem::Pending()const
{
    int32 Count=0;for(const auto& S:Slots(DefinitionId))if(Part(Original,S)!=Part(Preview,S))++Count;
    // 强化草稿与改造件分开计数：草稿只可能是「当前+1」这一个合法值，非 0 即一项待应用。
    if(DraftEnhanceLevelValue>0)++Count;
    return Count;
}
bool UGunsmithSystem::CanApply(FString& Reason)const
{
    if(!bOpen||!Pending()){Reason=TEXT("当前配置已应用");return false;}
    auto* P=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();const auto* I=P->FindItem(InstanceId);
    if(!I||I->Place>1||I->Definition!=DefinitionId){Reason=TEXT("武器已不在背包或装备栏中");return false;}
    if(!Installed(*I).OrderIndependentCompareEqual(Original)){Reason=TEXT("武器改装已发生变化，请重新选择");return false;}
    if(A762Amethyst::SingleTactical(DefinitionId,Preview)&&Preview.Contains(TacticalDeviceVariants::SecondarySlot))
    {
        Reason=TEXT("魔力紫水晶仅支持一个战术挂件");
        return false;
    }
    if(AKMBlackFalcon::SingleTactical(DefinitionId,Preview)&&Preview.Contains(TacticalDeviceVariants::SecondarySlot))
    {
        Reason=TEXT("当前 AKM 枪身仅支持一个战术挂件");
        return false;
    }
    if(DefinitionId==ASH12Eclipse::Weapon && !Normalize(DefinitionId,Preview).OrderIndependentCompareEqual(Preview))
    {
        Reason=TEXT("请使用匹配枪身的弹匣和托腮板，蔷薇线不支持枪口改造");
        return false;
    }
    if(const auto* Pawn=Cast<AFPSGAMECharacter>(UGameplayStatics::GetPlayerPawn(this,0)))
    {
        const bool ActiveOffhand=Pawn->HasOffhandPistol() && Pawn->DualPistols->Hand(1).Item.InstanceId==I->InstanceId;
        if(I->Place==1 && (I->Cell==P->Snapshot().ActiveWeaponSlot || ActiveOffhand)
            && (Pawn->IsReloading() || Pawn->GetWeaponState()==EAKMWeaponState::Equipping))
        {Reason=TEXT("请等待换弹或装备动作结束");return false;}
    }
    if(IsBow(DefinitionId))
    {
        bool MaterialChange=HasRetiredHandmadeBowBody(*I);
        for(const auto& Slot:Slots(DefinitionId))if(Part(Original,Slot)!=Part(Preview,Slot))
        {
            const auto* Old=Option(DefinitionId,Slot,Part(Original,Slot));const auto* New=Option(DefinitionId,Slot,Part(Preview,Slot));
            MaterialChange|=(Old&&!Old->RequiredItem.IsEmpty())||(New&&!New->RequiredItem.IsEmpty());
        }
        if(MaterialChange){auto State=P->Snapshot();if(!PreparePartMaterials(State,Reason))return false;}
    }
    return true;
}
bool UGunsmithSystem::PreparePartMaterials(FColdSteelProfile& State,FString& Reason) const
{
    auto* Profile=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();TMap<FString,int64> Delta;
    // A retired handmade body behaves as the standard heavy body. Return its
    // two paid limbs on the next successful Apply, atomically with the new parts.
    if(const auto* Item=State.Items.FindByPredicate([&](const auto& I){return I.InstanceId==InstanceId;});Item&&HasRetiredHandmadeBowBody(*Item))
        Delta.FindOrAdd(TEXT("woodworked_bow_limb"))+=2;
    for(const auto& Slot:Slots(DefinitionId))if(Part(Original,Slot)!=Part(Preview,Slot))
    {
        const auto* Old=Option(DefinitionId,Slot,Part(Original,Slot));const auto* New=Option(DefinitionId,Slot,Part(Preview,Slot));
        if(Old&&!Old->RequiredItem.IsEmpty())Delta.FindOrAdd(Old->RequiredItem)+=Old->RequiredCount;
        if(New&&!New->RequiredItem.IsEmpty())Delta.FindOrAdd(New->RequiredItem)-=New->RequiredCount;
    }
    for(const auto& Change:Delta)if(Change.Value<0)
    {
        int64 Left=-Change.Value;
        for(int32 Place:{0,5,4})for(int32 Index=State.Items.Num()-1;Index>=0&&Left>0;--Index)
        {
            auto& Item=State.Items[Index];if(Item.Place!=Place||Item.Definition!=Change.Key||(Place==4&&!Item.Container.IsEmpty()))continue;
            const int64 Count=FMath::Min(Left,Item.Count);Item.Count-=Count;Left-=Count;if(Item.Count<=0)State.Items.RemoveAt(Index);
        }
        if(Left>0){Reason=FString::Printf(TEXT("还需 %lld 件%s（背包 + 主仓库）"),Left,*ColdSteelInventory::Text(Profile->CreateItem(Change.Key),TEXT("name")));return false;}
    }
    for(const auto& Change:Delta)if(Change.Value>0)
    {
        const auto Returned=Profile->CreateItem(Change.Key,Change.Value);
        if(Returned.Data.IsEmpty()||!ColdSteelInventory::Insert(State.Items,Returned)){Reason=TEXT("背包放不下换回的弓臂，请先整理背包");return false;}
    }
    return true;
}
FString UGunsmithSystem::ApplyFeedback()const
{
    FString Reason;
    if(Pending()>0&&!CanApply(Reason))return Reason;
    return Status;
}
bool UGunsmithSystem::UsesFreePartReceipts(const FString& Definition)
{
    return Definition==TEXT("ue_forged_steel_greatsword")||Definition==TEXT("ue_thunder_god_hammer")
        ||Definition==TEXT("ue_kukri")||Definition==TEXT("ue_tactical_hatchet")||Definition==TEXT("ue_crystal_dagger")||Definition==TEXT("ue_wooden_buckler")
        ||LMGStabilityGrip::Supports(Definition);
}

bool UGunsmithSystem::Apply()
{
    if(!CanApply(Status))return false;
    auto* Profile=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();Profile->SyncRuntime();auto State=Profile->Snapshot();
    if(IsBow(DefinitionId)&&!PreparePartMaterials(State,Status))return false;
    const int32 Index=State.Items.IndexOfByPredicate([&](const auto& I){return I.InstanceId==InstanceId;});if(Index<0)return false;
    auto& I=State.Items[Index];TSharedPtr<FJsonObject> Data;if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(I.Data),Data))return false;
    if(I.Definition==DesertEagleFerro::Weapon && Part(Installed(I),DesertEagleFerro::Slot)!=Part(Preview,DesertEagleFerro::Slot))
        Data->RemoveField(DesertEagleFerro::ModeKey);
    if(Part(Installed(I),TEXT("trigger"))!=Part(Preview,TEXT("trigger")))
    {
        if(FullAutoTrigger::Installed(I.Definition,Preview))Data->SetStringField(FullAutoTrigger::ModeKey,TEXT("auto"));
        else Data->RemoveField(FullAutoTrigger::ModeKey);
    }
    auto Parts=MakeShared<FJsonObject>();for(const auto& P:Preview){if(P.Value==TEXT("true"))Parts->SetBoolField(P.Key,true);else Parts->SetStringField(P.Key,P.Value);}
    Data->SetObjectField(TEXT("gunsmith_parts"),Parts);Data->SetNumberField(TEXT("gunsmith_version"),1);
    // 强化等级与 gunsmith_parts 同一次提交：都写进这一份 State 的 Item.Data，随后走同一个 CommitState。
    // 缺省 1 级不写回（不批量迁移旧存档），也不放进 gunsmith_parts、不进定义刷新白名单。
    if(DraftEnhanceLevelValue>0)Data->SetNumberField(TEXT("tool_enhance_level"),DraftEnhanceLevelValue);
    I.Data.Reset();FJsonSerializer::Serialize(Data.ToSharedRef(),TJsonWriterFactory<TCHAR,TCondensedJsonPrintPolicy<TCHAR>>::Create(&I.Data));
    const int32 Overflow=IsStaff(DefinitionId)||IsBow(DefinitionId)||IsMelee(DefinitionId)||IsTool(DefinitionId)||IsShield(DefinitionId)?0:FMath::Max(0,I.Magazine-Calculate(DefinitionId,Preview).Capacity);
    if(Overflow){const int32 Virtual=FMath::Min(Overflow,I.VirtualMagazineAmmo);I.Magazine-=Overflow;I.VirtualMagazineAmmo-=Virtual;if(!Profile->AddAmmoToState(State,Profile->AmmoDefinitionFor(I),Overflow-Virtual)){Status=TEXT("弹药无法退回弹药袋，改造未应用");return false;}}
    // Staff customization follows the same free apply/save transaction as firearms.
    if(IsStaff(DefinitionId))I=ColdSteelStaff::Resolve(I);
    if(!Profile->CommitState(State)){Status=Profile->ResultMessage();return false;}
    // Any modified item supported by the live icon studio requests an immediate
    // high-priority render on commit so equipment bar, bag, tooltip and workbench sync promptly.
    if(!Original.OrderIndependentCompareEqual(Preview))
        if(const auto* Committed=Profile->FindItem(InstanceId))
            if(auto* Icons=GetGameInstance()->GetSubsystem<UColdSteelWeaponIcons>();Icons&&Icons->Supports(*Committed))
                Icons->Request(*Committed,true);
    TSet<FString> BowSlots;
    if(IsBow(DefinitionId))for(const FString& Slot:Slots(DefinitionId))
        if(BowPartReceipt::CanMerge(*this,DefinitionId,Slot,Part(Original,Slot),Part(Preview,Slot)))BowSlots.Add(Slot);
    if(!BowSlots.IsEmpty()||UsesFreePartReceipts(DefinitionId))
        if(auto* Pawn=Profile->RuntimePawn())
            if(auto* PS=Pawn->GetPlayerState<AColdSteelPlayerState>())PS->NotifyGunsmithApplied(InstanceId,BowSlots);
    Original=Preview;DraftEnhanceLevelValue=0;Status=TEXT("已应用改造并保存");OnChanged.Broadcast();return true;
}
void UGunsmithSystem::Undo(){Preview=Original;DraftEnhanceLevelValue=0;Status=TEXT("已撤销预览");OnChanged.Broadcast();}
void UGunsmithSystem::Close(){bOpen=false;Preview.Reset();Original.Reset();DraftEnhanceLevelValue=0;InstanceId.Reset();DefinitionId.Reset();}
