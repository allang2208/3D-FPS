#include "ColdSteelWeaponIcons.h"
#include "../Weapons/TacticalDeviceVariants.h"
#include "../Weapons/PolymerMagazine.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelHUDWidget.h"
#include "ColdSteelEquipmentIconSource.h"
#include "TransitLoadingSubsystem.h"
#include "FPSPerformanceMetrics.h"
#include "ProfilingDebugging/CpuProfilerTrace.h"
#include "ProfilingDebugging/MiscTrace.h"
#include "ColdSteelMeleePreview.h"
#include "../Weapons/MeleeRuneVisual.h"
#include "../Weapons/ModularSwordVisual.h"
#include "../Weapons/Shield/ModularShieldVisual.h"
#include "../Weapons/Staff/StaffCatalog.h"
#include "../Weapons/Staff/StaffAssembly.h"
#include "../Weapons/Bow/BowAssembly.h"
#include "ColdSteelPickupStudio.h"
#include "../Production/ProductionHarvestAssets.h"
#include "../Characters/FPSPlayerBodyTypes.h"
#include "../FPSGAMECharacter.h"
#include "../FPSGAMEPlayerController.h"
#include "../Weapons/GunsmithSystem.h"
#include "../Weapons/M24Attachments.h"
#include "../Weapons/AKMRedRidge.h"
#include "../Weapons/A762EMRail.h"
#include "../Weapons/A762Amethyst.h"
#include "../Weapons/M4FrostArcane.h"
#include "../Weapons/M4EnergyAccelerator.h"
#include "../Weapons/RearGripStandardSRGI1.h"
#include "../Weapons/HK416SilentHunter.h"
#include "../Weapons/QBZ191Obsidian.h"
#include "../Weapons/HK416HeavyHydraulic.h"
#include "../Weapons/M16DawnVerdict.h"
#include "../Weapons/ASH12Eclipse.h"
#include "../Weapons/IntegratedMuzzleRules.h"
#include "../Weapons/M16AstralOrrery.h"
#include "../Weapons/M16AstralOrreryComponent.h"
#include "../Weapons/AKMBodyExterior.h"
#include "../Weapons/RSH12MuzzleAssets.h"
#include "../Weapons/Super90WeaponAssets.h"
#include "../Weapons/OverUnder725Assets.h"
#include "../Weapons/M24WeaponAssets.h"
#include "../Weapons/M249WeaponAssets.h"
#include "../Weapons/Super90SpeedloaderAssets.h"
#include "../Weapons/WeaponPresentationMaterials.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Engine/Texture2D.h"
#include "Engine/TextureCube.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "TextureResource.h"
#include "RenderingThread.h"
#include "RHIGlobals.h"
#include "Materials/Material.h"
#include "MaterialShared.h"
#include "Misc/App.h"
#include "Misc/DateTime.h"
#include "StockFitCapture.inl"
#include "Materials/MaterialRenderProxy.h"
#include "SceneInterface.h"
#if WITH_EDITOR
#include "AssetCompilingManager.h"
#include "ImageUtils.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"
#endif

bool UColdSteelWeaponIcons::Supports(const FColdSteelItem& I) const {return ColdSteelInventory::IsBow(I)||ColdSteelInventory::IsStaff(I)||ColdSteelMeleePreview::Supports(I)||ProductionHarvestAssets::IsIconSubject(I.Definition)||ColdSteelEquipmentIconMesh(I).IsValid()||(I.Definition==TEXT("ue_m4a1")||I.Definition==TEXT("ue_hk416"))||I.Definition==TEXT("ue_akm")||I.Definition==TEXT("ue_a762")||I.Definition==TEXT("ue_lmg201")||I.Definition==TEXT("ue_super90")||I.Definition==TEXT("ue_725")||I.Definition==TEXT("ue_m870")||I.Definition==TEXT("ue_svd")||I.Definition==TEXT("ue_svch")||I.Definition==TEXT("ue_m24")||I.Definition==TEXT("ue_saiga12k")||I.Definition==TEXT("ue_pkm_lowpoly")||I.Definition==TEXT("ue_m249")||I.Definition==TEXT("ue_qbz191")||I.Definition==TEXT("ue_ash12")||I.Definition==TEXT("ue_m16a2")||((I.Definition==TEXT("ue_m1911")||I.Definition==TEXT("ue_g18")||I.Definition==TEXT("ue_pit_viper2011"))||(I.Definition==TEXT("ue_dan_wesson715")||I.Definition==TEXT("ue_rsh12")));}
static FString RequestedCatalogVariantIcon(const FString& Definition,const TMap<FString,FString>& Installed)
{
    if(Definition==OverUnder725::Id && Installed.FindRef(OverUnder725::BarrelSlot)==OverUnder725::ShortBarrel)
        return TEXT("ue_725_short_barrel");
    if(Definition==M249WeaponAssets::Definition&&!M249WeaponAssets::HasFactoryBipod(Installed.FindRef(TEXT("bipod"))))
        return TEXT("ue_m249_no_bipod");
    if(Definition==A762Amethyst::Weapon)
    {
        const FString Body=Installed.FindRef(A762Amethyst::Slot);
        if(Body==A762Amethyst::Id||Body==A762EMRail::Id)
            return Definition+TEXT("_")+Body;
    }
    if(Definition==M4FrostArcane::Weapon)
    {
        const FString Body=Installed.FindRef(M4FrostArcane::Slot);
        if(Body==M4FrostArcane::Id || Body==M4EnergyAccelerator::Id)
            return Definition+TEXT("_")+Body;
    }
    if(Definition==HK416SilentHunter::Weapon)
    {
        const FString Body=Installed.FindRef(HK416SilentHunter::Slot);
        if(Body==HK416SilentHunter::Id || Body==HK416HeavyHydraulic::Id)
            return Definition+TEXT("_")+Body;
    }
    if(Definition==QBZ191Obsidian::Weapon&&Installed.FindRef(TEXT("body"))==QBZ191Argent::Id)
        return Definition+TEXT("_")+QBZ191Argent::Id;
    if(Definition==QBZ191Obsidian::Weapon&&Installed.FindRef(TEXT("body"))==QBZ191Obsidian::Id)
        return Definition+TEXT("_")+QBZ191Obsidian::Id;
    if(ASH12Eclipse::IsRose(Definition,Installed))return Definition+TEXT("_")+ASH12Eclipse::RoseId;
    if(ASH12Eclipse::IsSelected(Definition,Installed))return Definition+TEXT("_")+ASH12Eclipse::Id;
    if(Definition==M16DawnVerdict::Weapon)
    {
        const FString Body=Installed.FindRef(M16DawnVerdict::Slot);
        if(Body==M16DawnVerdict::Id || Body==M16AstralOrrery::Id)
            return Definition+TEXT("_")+Body;
    }
    if(Definition==AKMRedRidge::Weapon)
    {
        const FString Body=Installed.FindRef(AKMRedRidge::Slot);
        if(Body==AKMRedRidge::Id||Body==AKMBlackFalcon::Id)
            return Definition+TEXT("_")+Body;
    }
    if(ColdSteelMeleePreview::HasBladeCatalogIcons(Definition))
        if(const FString* Blade=Installed.Find(TEXT("blade_1"));Blade&&!Blade->IsEmpty()&&*Blade!=TEXT("false")&&*Blade!=TEXT("factory"))
            return Definition+TEXT("_")+*Blade;
    return {};
}
FString UColdSteelWeaponIcons::CatalogVariantIcon(const FString& Definition,const TMap<FString,FString>& Installed)
{
    // Some refits have a part card but no whole-weapon photograph. Return no
    // override in that case, so all callers retain their normal catalog fallback.
    // This never changes the live capture recipe or the installed parts.
    const FString Variant=RequestedCatalogVariantIcon(Definition,Installed);
    if(Variant.IsEmpty() || FPaths::GetCleanFilename(Variant)!=Variant) return {};
    const auto Exists=[&Variant]()
    {
        return FPaths::FileExists(FPaths::ProjectContentDir()/TEXT("ColdSteelData/Icons")/(Variant+TEXT(".png")));
    };
#if !WITH_EDITOR
    if(IsInGameThread())
    {
        static TMap<FString,bool> Availability;
        if(const bool* Present=Availability.Find(Variant)) return *Present?Variant:FString();
        const bool bPresent=Exists();
        if(Availability.Num()<256) Availability.Add(Variant,bPresent);
        return bPresent?Variant:FString();
    }
#endif
    return Exists()?Variant:FString();
}

TMap<FString,FString> UColdSteelWeaponIcons::CatalogExportParts(const FColdSteelItem& I)
{
    FGunsmithParts Result=I.Definition==M24WeaponAssets::Definition?M24WeaponAssets::FactoryParts():FGunsmithParts();
#if WITH_EDITOR
    TSharedPtr<FJsonObject> Data;
    if(!I.Data.IsEmpty()&&FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(I.Data),Data)&&Data)
    {
        const TSharedPtr<FJsonObject>* PartsObj=nullptr;
        if(Data->TryGetObjectField(TEXT("gunsmith_parts"),PartsObj)&&PartsObj&&PartsObj->IsValid())
        {
            for(const auto& Pair:(*PartsObj)->Values)
            {
                if(!Pair.Value.IsValid())continue;
                FString Value;bool BoolVal=false;
                if(Pair.Value->TryGetString(Value)&&!Value.IsEmpty()&&Value!=TEXT("false"))Result.Add(FString(Pair.Key),Value);
                else if(Pair.Value->TryGetBool(BoolVal)&&BoolVal)Result.Add(FString(Pair.Key),TEXT("true"));
            }
        }
    }
    if(I.Definition==TEXT("ue_m4a1"))
    {
        const FString Secondary=Result.FindRef(TacticalDeviceVariants::SecondarySlot);
        if(TacticalDeviceVariants::UseLegacyM4Secondary(I.Definition,Result.FindRef(TacticalDeviceVariants::PrimarySlot),Secondary))
            Result.Add(TacticalDeviceVariants::PrimarySlot,Secondary);
        Result.Remove(TacticalDeviceVariants::SecondarySlot);
    }
    if(HK416SilentHunter::IsInstalledParts(I.Definition,Result)||HK416HeavyHydraulic::IsInstalledParts(I.Definition,Result)
        ||QBZ191Argent::SingleTactical(I.Definition,Result)||A762Amethyst::SingleTactical(I.Definition,Result)
        ||AKMBlackFalcon::SingleTactical(I.Definition,Result))
    {
        const FString Secondary=Result.FindRef(TacticalDeviceVariants::SecondarySlot);
        if(!TacticalDeviceVariants::IsDevice(Result.FindRef(TacticalDeviceVariants::PrimarySlot))&&TacticalDeviceVariants::IsDevice(Secondary))
            Result.Add(TacticalDeviceVariants::PrimarySlot,Secondary);
        Result.Remove(TacticalDeviceVariants::SecondarySlot);
    }
    IntegratedMuzzleRules::RemoveBlockedMuzzle(I.Definition,Result);
#endif
    return Result;
}
FString UColdSteelWeaponIcons::Key(const FColdSteelItem& I) const
{
    if(ColdSteelStaff::IsStaff(I)){const FGunsmithParts Factory;return I.Definition+TEXT("|")+ColdSteelStaff::Resolve(I,bCatalogExport?&Factory:nullptr).Data;}
    if(ColdSteelInventory::IsBow(I))
    {
        return ColdSteelBowAssembly::Key(bCatalogExport?I:GetGameInstance()->GetSubsystem<UGunsmithSystem>()->ResolveBowVisual(I));
    }
    if(ColdSteelModularSword::Supports(I))return I.Definition+TEXT("|")+ColdSteelModularSword::Key(I,nullptr,!bCatalogExport);
    if(ColdSteelMeleePreview::Supports(I))return I.Definition+TEXT("|")+ColdSteelMeleePreview::MeshPath(I)+TEXT("|")+(bCatalogExport?FString():ColdSteelMeleeRune::Selected(I));
    // 生产材料没有配件也没有装配变体：拾取网格与材质只由定义决定，键就是定义本身。
    if(ProductionHarvestAssets::IsIconSubject(I.Definition))return I.Definition;
    // 刚性装备挂件的图标就是佩戴网格本身；模块化盾牌按装配方案区分图标缓存键。
    if(ColdSteelModularShield::Supports(I))return bCatalogExport?I.Definition:(I.Definition+TEXT("|")+ColdSteelModularShield::Key(I,nullptr,false));
    if(ColdSteelEquipmentIconMesh(I).IsValid())return I.Definition;
    const auto Parts=bCatalogExport?CatalogExportParts(I):GetGameInstance()->GetSubsystem<UGunsmithSystem>()->Installed(I);TArray<FString> Names;Parts.GetKeys(Names);Names.Sort();
    FString Result=I.Definition;
    // Version assembled rifle & pistol recipes independently of still-image fallbacks.
    // Keep ammo (`|polymer=`) LAST for all polymer-mag weapons so firing rounds is never
    // mistaken for a new gunsmith fitting change by ColdSteelInventoryWidget::LoadIcons().
    const bool bLive191=!bCatalogExport && I.Definition==QBZ191Obsidian::Weapon;
    const bool bLiveM4=!bCatalogExport && I.Definition==M4FrostArcane::Weapon;
    const bool bLive416=!bCatalogExport && I.Definition==HK416SilentHunter::Weapon;
    const bool bLiveLongGunStudio=!bCatalogExport && (
        I.Definition==TEXT("ue_akm") || I.Definition==TEXT("ue_a762") || I.Definition==TEXT("ue_m16a2") || I.Definition==TEXT("ue_ash12") ||
        I.Definition==TEXT("ue_lmg201") || I.Definition==TEXT("ue_pkm_lowpoly") ||
        I.Definition==TEXT("ue_saiga12k") || I.Definition==TEXT("ue_super90") || I.Definition==TEXT("ue_m870") ||
        I.Definition==TEXT("ue_svd") || I.Definition==TEXT("ue_svch") || I.Definition==TEXT("ue_m24"));
    if(bLive191)Result+=TEXT("|qbz191_studio=3");
    if(!bCatalogExport && I.Definition==TEXT("ue_ash12"))Result+=TEXT("|ash12_direct=3");
    if(I.Definition==TEXT("ue_m16a2"))Result+=TEXT("|m16_direct=3");
    if(Parts.FindRef(TEXT("underbarrel"))==TEXT("angled_foregrip"))Result+=TEXT("|resonance=2");
    if((bLive191||bLiveM4||bLive416||(!bCatalogExport&&I.Definition==A762Amethyst::Weapon)||(!bCatalogExport&&I.Definition==AKMRedRidge::Weapon))&&
        (Parts.Contains(TacticalDeviceVariants::PrimarySlot)||Parts.Contains(TacticalDeviceVariants::SecondarySlot)))
        Result+=TEXT("|rail_lock=3");
    if(!bCatalogExport && I.Definition==A762Amethyst::Weapon)Result+=TEXT("|a762_mounts=1");
    if(!bCatalogExport && I.Definition==AKMRedRidge::Weapon)Result+=TEXT("|akm_r3=1");
    if(bLiveM4)Result+=TEXT("|m4a1_studio=2");
    if(bLive416)Result+=TEXT("|hk416_studio=2");
    if(bLiveLongGunStudio)Result+=TEXT("|longgun_studio=2");
    if(!bCatalogExport && Parts.FindRef(TEXT("stock"))==TEXT("skeleton"))
        Result+=TEXT("|frame_skin=3");
    if(I.Definition==OverUnder725::Id && Parts.FindRef(OverUnder725::BarrelSlot)==OverUnder725::ShortBarrel)
        Result+=TEXT("|short725=2");
    if(I.Definition==M870WeaponAssets::Definition)Result+=TEXT("|gun_only=2");
    if(I.Definition==TEXT("ue_rsh12"))Result+=TEXT("|barrel_frame=2|mechanism=1");
    if(I.Definition==TEXT("ue_m249"))Result+=TEXT("|icon_studio=6");
    if(I.Definition==AKMRedRidge::Weapon && Parts.FindRef(AKMRedRidge::Slot)==AKMRedRidge::Id)
        Result+=TEXT("|red_ridge_mounts=32");
    if(I.Definition==AKMRedRidge::Weapon && Parts.FindRef(AKMRedRidge::Slot)==AKMBlackFalcon::Id)
        Result+=TEXT("|black_falcon=2");
    if(I.Definition==A762EMRail::Weapon && Parts.FindRef(A762EMRail::Slot)==A762EMRail::Id)
        Result+=TEXT("|em_rail=1");
    if(I.Definition==A762Amethyst::Weapon && Parts.FindRef(A762Amethyst::Slot)==A762Amethyst::Id)
        Result+=TEXT("|amethyst=1");
    if(I.Definition==M4FrostArcane::Weapon && Parts.FindRef(M4FrostArcane::Slot)==M4FrostArcane::Id)
        Result+=TEXT("|frost_arcane=2");
    if(I.Definition==M4EnergyAccelerator::Weapon && Parts.FindRef(M4EnergyAccelerator::Slot)==M4EnergyAccelerator::Id)
        Result+=TEXT("|energy_accel=2");
    if(I.Definition==HK416SilentHunter::Weapon && Parts.FindRef(HK416SilentHunter::Slot)==HK416SilentHunter::Id)
        Result+=TEXT("|silent_hunter=3");
    if(I.Definition==HK416HeavyHydraulic::Weapon && Parts.FindRef(HK416HeavyHydraulic::Slot)==HK416HeavyHydraulic::Id)
        Result+=TEXT("|heavy_hydraulic=3");
    if(ASH12Eclipse::IsRose(I.Definition,Parts))Result+=TEXT("|ash12_roseline=4");
    if(ASH12Eclipse::IsSelected(I.Definition,Parts))Result+=TEXT("|ash12_eclipse=4");
    if(I.Definition==M16DawnVerdict::Weapon && Parts.FindRef(M16DawnVerdict::Slot)==M16DawnVerdict::Id)
        Result+=TEXT("|dawn_verdict=1");
    if(I.Definition==M16AstralOrrery::Weapon && Parts.FindRef(M16AstralOrrery::Slot)==M16AstralOrrery::Id)
        Result+=TEXT("|astral_orrery=1");
    for(const auto& N:Names)Result+=TEXT("|")+N+TEXT("=")+Parts[N];
    if(!bCatalogExport && PolymerMagazine::IsOption(Parts.FindRef(TEXT("magazine"))))
        Result+=FString::Printf(TEXT("|polymer=%d"),FMath::Max(0,int32(I.Magazine)));
    return Result;
}
FString UColdSteelWeaponIcons::Request(const FColdSteelItem& I,bool bJustModified)
{
    if(!Supports(I))return {};
    UFPSPerformanceMetricsSubsystem::CountIconAction(GetGameInstance(),EFPSIconAction::Request);
    // Resolve once. A queued job, its cache key and all its meshes must describe the same installation.
    const bool bBow=ColdSteelInventory::IsBow(I);
    TOptional<FColdSteelItem> ResolvedBow;
    if(bBow&&!bCatalogExport)ResolvedBow=GetGameInstance()->GetSubsystem<UGunsmithSystem>()->ResolveBowVisual(I);
    const FColdSteelItem& Subject=ResolvedBow.IsSet()?ResolvedBow.GetValue():I;
    const FString K=bBow?ColdSteelBowAssembly::Key(Subject):Key(I);
    const double Now=FPlatformTime::Seconds();
    // Auto-detect fitting changes per InstanceId (ignoring live polymer ammo count) so local or
    // networked gunsmith refits always promote to high-priority recapture even when Inventory was closed.
    if(!bCatalogExport && !I.InstanceId.IsEmpty())
    {
        const int32 AmmoIdx=K.Find(TEXT("|polymer="));
        const FString Fitting=AmmoIdx==INDEX_NONE?K:K.Left(AmmoIdx);
        if(const FString* Prev=LastFittingByInstance.Find(I.InstanceId); Prev && *Prev!=Fitting)
            bJustModified=true;
        LastFittingByInstance.Add(I.InstanceId,Fitting);
    }
    if(auto* E=Cache.Find(K)){E->Use=++Serial;UFPSPerformanceMetricsSubsystem::CountIconAction(GetGameInstance(),EFPSIconAction::CacheHit);return K;}
    // The shop uses the recipe key to select its catalog PNG even when a live capture cannot run.
    if (!FApp::CanEverRender() || GUsingNullRHI)
        return K;
    if(bJustModified)
    {
#if WITH_EDITOR
        WaitingForMaterialCompile.Remove(K);
#endif
        Failed.Remove(K);
        FailedRetryAfterSeconds.Remove(K);
        // Evict superseded queued recipes for the same weapon instance so rapid gunsmith edits
        // render the latest configuration immediately without waiting behind obsolete renders.
        if(!I.InstanceId.IsEmpty())
        {
            for(int32 Index=Queue.Num()-1;Index>=1;--Index)
            {
                if(Queue[Index].Item.InstanceId==I.InstanceId && Queue[Index].Key!=K)
                {
                    Pending.Remove(Queue[Index].Key);
                    Queue.RemoveAt(Index);
                }
            }
            if(!Queue.IsEmpty() && Queue[0].Item.InstanceId==I.InstanceId && Queue[0].Key!=K && Stage!=3)
            {
                ResetPreparation();
                Pending.Remove(Queue[0].Key);
                Queue.RemoveAt(0);
                Stage=0;Warmup=0;AttemptStartSeconds=0.0;StageActiveSeconds=0.0;LastPrepareStep=-1;LastAttachmentStep=-1;
                CaptureMaterialStatus.Reset();
                WaitReason=NAME_None;WaitResource.Reset();WaitBaseMaterial.Reset();WaitStartSeconds=0.0;
                ReadinessPolls=CaptureSubmissions=0;bBoundsCacheHit=false;
            }
        }
        // Preempt any non-modified background/warehouse job immediately so newly refitted guns start next tick.
        if(!Queue.IsEmpty() && Queue[0].Key!=K && !Queue[0].bJustModified && Stage!=3)
            PreemptCurrentJob(Now);
        for(FJob& Job:Queue)
        {
            if(Job.Key==K)
            {
                Job.Item=Subject;
                Job.LastRequestedSeconds=Now;
                if(!Job.bJustModified)Job.RetryAfterSeconds=0.;
                Job.bJustModified=true;
            }
            else if(!I.InstanceId.IsEmpty() && Job.Item.InstanceId==I.InstanceId)Job.bJustModified=false;
        }
    }
    if(Pending.Contains(K))
    {
        // Always refresh live item metadata (especially Place: bag 0 -> equipped 1) and recency.
        for(FJob& Job:Queue)
        {
            if(Job.Key==K)
            {
                Job.Item=Subject;
                Job.LastRequestedSeconds=Now;
                if(bJustModified || Subject.Place==1)Job.RetryAfterSeconds=0.0;
                if(bJustModified)Job.bJustModified=true;
                break;
            }
        }
        if(Subject.Place==1 && !Queue.IsEmpty() && Queue[0].Key!=K && !Queue[0].bJustModified && Queue[0].Item.Place!=1 && Stage!=3)
            PreemptCurrentJob(Now);
        UFPSPerformanceMetricsSubsystem::CountIconAction(GetGameInstance(),EFPSIconAction::PendingHit);
        return K;
    }
    if(Failed.Contains(K))
    {
        if(const double* RetryAt=FailedRetryAfterSeconds.Find(K); RetryAt && Now>=*RetryAt)
        {
            Failed.Remove(K);
            FailedRetryAfterSeconds.Remove(K);
        }
        else
        {
            UFPSPerformanceMetricsSubsystem::CountIconAction(GetGameInstance(),EFPSIconAction::FailedHit);return K;
        }
    }
    if(Subject.Place==1 && !Queue.IsEmpty() && !Queue[0].bJustModified && Queue[0].Item.Place!=1 && Stage!=3)
        PreemptCurrentJob(Now);
    Pending.Add(K);Queue.Add({Subject,K,Now,Now,0,0.0,bJustModified});
    UFPSPerformanceMetricsSubsystem::CountIconAction(GetGameInstance(),EFPSIconAction::Queued);
    return K;
}
FFPSIconTaskState UColdSteelWeaponIcons::GetPerformanceState() const
{
    FFPSIconTaskState State;
    State.bAvailable=true;State.ObservedSeconds=FPlatformTime::Seconds();
    State.Queued=Queue.Num();State.Cached=Cache.Num();State.FailedRecipes=Failed.Num();State.Stage=Stage;
    State.RecentFailures=RecentFailures;State.FailureCapacity=MaxFailureDetails;
    State.WaitReason=WaitReason;State.WaitResource=WaitResource;
    State.WaitAgeSeconds=WaitStartSeconds>0.0?FMath::Max(0.0,State.ObservedSeconds-WaitStartSeconds):0.0;
    State.ReadinessPolls=ReadinessPolls;State.CaptureSubmissions=CaptureSubmissions;State.bBoundsCacheHit=bBoundsCacheHit;
    State.bMaterialCheckPending=CaptureMaterialStatus.IsValid()&&CaptureMaterialStatus->Load()==-2;
    ReadbackPerformanceState(State);
    double Earliest=MAX_dbl;
    for(const auto& Job:Queue){
        State.CoolingDownRecipes+=Job.RetryAfterSeconds>State.ObservedSeconds?1:0;
        Earliest=FMath::Min(Earliest,Job.RetryAfterSeconds);
    }
    if(!Queue.IsEmpty())State.NextEligibleSeconds=FMath::Max(0.0,Earliest-State.ObservedSeconds);
    State.bFailureDetailsLimited=Failed.Num()>RecentFailures.Num();
    if(!Queue.IsEmpty()){
        State.Key=Queue[0].Key;
        State.DeferredAttempts=Queue[0].DeferredAttempts;
        State.RequestAgeSeconds=FMath::Max(0.0,State.ObservedSeconds-Queue[0].RequestedSeconds);
        State.AttemptAgeSeconds=AttemptStartSeconds>0.0?FMath::Max(0.0,State.ObservedSeconds-AttemptStartSeconds):0.0;
    }
    return State;
}
const FSlateBrush* UColdSteelWeaponIcons::Find(const FColdSteelItem& I) const
{
    return FindRecipe(Key(I));
}
const FSlateBrush* UColdSteelWeaponIcons::FindRecipe(const FString& Recipe) const
{
    if(auto* E=Cache.Find(Recipe)){E->Use=++Serial;return &E->Brush;}return nullptr;
}
void UColdSteelWeaponIcons::Deinitialize()
{
#if WITH_EDITOR
    UMaterial::OnMaterialCompilationFinished().RemoveAll(this);
    WaitingForMaterialCompile.Empty();
#endif
    ReleaseIdleStudioResources();
    Queue.Empty();Pending.Empty();OnReady.Clear();Studio.Reset();
    Cache.Empty();PreparedBoundsCache.Empty();Textures.Empty();Failed.Empty();FailedRetryAfterSeconds.Empty();LastFittingByInstance.Empty();RecentFailures.Empty();Super::Deinitialize();
}

void UColdSteelWeaponIcons::ReleaseIdleStudioResources()
{
    TRACE_CPUPROFILER_EVENT_SCOPE(FPS_Icon_ReleaseIdleResources);
    CancelReadback();ResetPreparation();CaptureMaterialStatus.Reset();
    if(Capture)
    {
        Capture->ShowOnlyComponents.Reset();Capture->TextureTarget=nullptr;
        if(Studio)Studio->RemoveComponent(Capture);
        Capture->DestroyComponent();Capture=nullptr;
    }
    // This target has no streamed platform data: ReleaseResource queues its RHI
    // release without waiting for the GPU. Completed icon textures stay cached.
    if(Target)
    {
        TRACE_BOOKMARK(TEXT("Icon.TargetRelease %s %dx%d"),*Target->GetPathName(),Target->SizeX,Target->SizeY);
        Target->ReleaseResource();Target=nullptr;
    }
    CaptureMeshes.Empty();CaptureMaterials.Empty();CaptureTextures.Empty();
    if(Rig)
    {
        TInlineComponentArray<UActorComponent*> Parts(Rig);
        for(auto* Part:Parts)if(Studio)Studio->RemoveComponent(Part);
        Rig->Destroy();Rig=nullptr;
    }
    if(MeleeMesh){ColdSteelStaffAssembly::Clear(MeleeMesh);ColdSteelModularSword::Clear(MeleeMesh);if(Studio)Studio->RemoveComponent(MeleeMesh);MeleeMesh->DestroyComponent();MeleeMesh=nullptr;}
    if(MaterialMesh){ColdSteelModularShield::Clear(MaterialMesh);if(Studio)Studio->RemoveComponent(MaterialMesh);MaterialMesh->DestroyComponent();MaterialMesh=nullptr;}
    if(BowMesh){ColdSteelBowAssembly::Clear(BowMesh);if(Studio)Studio->RemoveComponent(BowMesh);BowMesh->DestroyComponent();BowMesh=nullptr;}
    RigDefinition.Reset();StudioIdleSince=0.0;
    // Retain the UObject shell, release its VSM/Lumen/skin-cache renderer.
    if(Studio)Studio->SuspendRendering();
    UE_LOG(LogTemp,Display,TEXT("WeaponIcon: released idle capture and subjects; cached_icons=%d"),Cache.Num());
}
bool UColdSteelWeaponIcons::Prepare(const FColdSteelItem& I)
{
    TRACE_CPUPROFILER_EVENT_SCOPE(FPS_Icon_Prepare);
    FFPSPerformanceScope PrepareScope(bCatalogExport?nullptr:GetGameInstance(),TEXT("Icon.Prepare"));
    if(PrepareStep==0){
    if(!Studio){
        FFPSPerformanceScope StudioScope(bCatalogExport?nullptr:GetGameInstance(),TEXT("Icon.CreateStudio"));
        Studio=FColdSteelPreviewScene::TryCreate(FPreviewScene::ConstructionValues().SetEditor(false).SetCreatePhysicsScene(false).SetTransactional(false).SetForceMipsResident(false).SetLightBrightness(7.5f).SetSkyBrightness(2.f),FailureReason);
        if(!Studio)
        {
            FailureStage=TEXT("Icon.CreateStudio");
            UE_LOG(LogTemp,Warning,TEXT("WeaponIcon: %s"),*FailureReason);
            return false; // FinishJob retains the existing catalog-image fallback and notifies the panel.
        }
        if(auto* Env=LoadObject<UTextureCube>(nullptr,TEXT("/Game/UI/GunsmithWorkbench/T_StudioEnvironment.T_StudioEnvironment")))
        {
            if(bCatalogExport)
            {
                Env->SetForceMipLevelsToBeResident(12.f);
#if WITH_EDITOR
                Env->WaitForStreaming();
#endif
            }
            Studio->SetSkyCubemap(Env);
        }
        Studio->DirectionalLight->SetWorldRotation(FRotator(-35,-35,0));
        Studio->DirectionalLight->SetForwardShadingPriority(1);
        auto* Fill=NewObject<UDirectionalLightComponent>(GetTransientPackage(),NAME_None,RF_Transient);Fill->SetIntensity(3.f);Fill->SetCastShadows(false);Fill->SetLightColor(FLinearColor(.82f,.91f,1.f));Studio->AddComponent(Fill,FTransform(FRotator(-15,150,0)));
        Studio->UpdateCaptureContents();
        Studio->GetWorld()->SendAllEndOfFrameUpdates();
        USkyLightComponent::UpdateSkyCaptureContents(Studio->GetWorld());
    }
    if(!Capture){
        TRACE_CPUPROFILER_EVENT_SCOPE(FPS_Icon_CreateRenderTarget);
        Target=NewObject<UTextureRenderTarget2D>(this);Target->RenderTargetFormat=RTF_RGBA16f;Target->ClearColor=FLinearColor(0,0,0,1);Target->InitAutoFormat(768,320);Target->UpdateResourceImmediate(true);
        TRACE_BOOKMARK(TEXT("Icon.TargetCreate %s %dx%d"),*Target->GetPathName(),Target->SizeX,Target->SizeY);
        Capture=NewObject<USceneCaptureComponent2D>(GetTransientPackage(),NAME_None,RF_Transient);Capture->TextureTarget=Target;Capture->CaptureSource=SCS_SceneColorHDR;Capture->ProjectionType=ECameraProjectionMode::Orthographic;Capture->PrimitiveRenderMode=ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
        Capture->bCaptureEveryFrame=false;Capture->bCaptureOnMovement=false;Capture->ShowFlags.SetAtmosphere(false);Capture->ShowFlags.SetFog(false);Capture->ShowFlags.SetVolumetricFog(false);Capture->ShowFlags.SetMotionBlur(false);Capture->ShowFlags.SetBloom(false);
        Capture->PostProcessSettings.bOverride_AutoExposureMethod=true;Capture->PostProcessSettings.AutoExposureMethod=AEM_Manual;Studio->AddComponent(Capture,FTransform::Identity);
    }
    // Dark regional steel (Knight Heavy Plate) needs a brighter studio cubemap
    // for readable small icons. Keep actual materials and restore defaults for the next subject.
    const bool bKnightPlateIcon=I.Definition.StartsWith(TEXT("ue_knight_plate_"))||I.Definition.StartsWith(TEXT("ue_arcane_templar_"))||I.Definition.StartsWith(TEXT("ue_priestess_guard_"))||I.Definition.StartsWith(TEXT("ue_heavy_tactical_"));
    const auto LightParts=bCatalogExport?CatalogExportParts(I):(GetGameInstance()&&GetGameInstance()->GetSubsystem<UGunsmithSystem>()?GetGameInstance()->GetSubsystem<UGunsmithSystem>()->Installed(I):TMap<FString,FString>());
    const bool bFrostM4=I.Definition==M4FrostArcane::Weapon&&LightParts.FindRef(M4FrostArcane::Slot)==M4FrostArcane::Id;
    const bool bEnergyM4=I.Definition==M4EnergyAccelerator::Weapon&&LightParts.FindRef(M4EnergyAccelerator::Slot)==M4EnergyAccelerator::Id;
    // Unify all 16 long guns (rifles, LMGs including upgraded matte M249, shotguns, snipers) onto the approved M4/HK416 studio lighting
    // so live backpack icons and static catalog PNGs match across every weapon family.
    const bool bStandardLongGun=
        I.Definition==M4FrostArcane::Weapon || I.Definition==HK416SilentHunter::Weapon || I.Definition==QBZ191Obsidian::Weapon ||
        I.Definition==TEXT("ue_akm") || I.Definition==TEXT("ue_a762") || I.Definition==TEXT("ue_m16a2") || I.Definition==TEXT("ue_ash12") ||
        I.Definition==TEXT("ue_lmg201") || I.Definition==TEXT("ue_pkm_lowpoly") || I.Definition==TEXT("ue_m249") ||
        I.Definition==TEXT("ue_saiga12k") || I.Definition==TEXT("ue_super90") || I.Definition==TEXT("ue_m870") ||
        I.Definition==TEXT("ue_svd") || I.Definition==TEXT("ue_svch") || I.Definition==TEXT("ue_m24");
    Studio->DirectionalLight->SetWorldRotation(bKnightPlateIcon?FRotator(-20,-15,0):FRotator(-35,-35,0));
    const bool bCompound=I.Definition==TEXT("bow_frontier_compound");
    Studio->DirectionalLight->SetIntensity(bKnightPlateIcon?12.f:(bCompound?8.5f:((bFrostM4||bEnergyM4||bStandardLongGun)?7.5f:6.f)));
    if(Studio->SkyLight)
        Studio->SkyLight->SetIntensity(bKnightPlateIcon?6.5f:(bCompound?2.5f:((bFrostM4||bEnergyM4)?2.4f:(bStandardLongGun?2.0f:1.f))));
    PrepareStep=1;return true;
    }
    if(ColdSteelInventory::IsBow(I)){const bool Ready=PrepareBow(I);PrepareStep=7;return Ready;}
    if(ProductionHarvestAssets::IsIconSubject(I.Definition)){const bool Ready=PrepareMaterial(I);PrepareStep=7;return Ready;}
    if(ColdSteelEquipmentIconMesh(I).IsValid()){const bool Ready=PrepareEquipment(I);PrepareStep=7;return Ready;}
    if(ColdSteelInventory::IsStaff(I)||ColdSteelMeleePreview::Supports(I)){const bool Ready=PrepareMelee(I);PrepareStep=7;return Ready;}
    if(PrepareStep==1){
    if(!Rig){
        FFPSPerformanceScope RigScope(bCatalogExport?nullptr:GetGameInstance(),TEXT("Icon.CreateRig"));
        FActorSpawnParameters Spawn;Spawn.ObjectFlags=RF_Transient;Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
#if WITH_EDITOR
        Spawn.bTemporaryEditorActor=true;
#endif
        Rig=Studio->GetWorld()->SpawnActor<AFPSGAMECharacter>(FVector::ZeroVector,FRotator::ZeroRotator,Spawn);
        if(!Rig)return false;
        // This actor only supplies visuals; the editor preview flag also blocks
        // nested BeginPlay inherited from an actor in the gameplay world.
        Rig->SetActorTickEnabled(false);Rig->SetActorEnableCollision(false);
    }
    PrepareStep=2;return true;
    }
    if(Rig->HasActorBegunPlay())return false;
    if(PrepareStep==2){
    if(RigDefinition!=I.Definition){
        if(RigDefinition==TEXT("ue_m16a2"))
            if(auto* Astral=Rig->FindComponentByClass<UM16AstralOrreryComponent>())Astral->SyncPreviewRings(false);
        TRACE_CPUPROFILER_EVENT_SCOPE(FPS_Icon_InitializeVisuals);
        FFPSPerformanceScope VisualScope(bCatalogExport?nullptr:GetGameInstance(),TEXT("Icon.InitializeVisuals"));
        Rig->ActiveInventoryWeaponDefinition=I.Definition;Rig->bUseM4Infima=(I.Definition==TEXT("ue_m4a1")||I.Definition==TEXT("ue_hk416"));Rig->bUseQBZ191=I.Definition==TEXT("ue_qbz191");Rig->bUseASH12=I.Definition==TEXT("ue_ash12");Rig->bUseM16=I.Definition==TEXT("ue_m16a2");Rig->bUseM1911=(I.Definition==TEXT("ue_m1911")||I.Definition==TEXT("ue_g18")||I.Definition==TEXT("ue_pit_viper2011"));Rig->bUseDanWesson715=(I.Definition==TEXT("ue_dan_wesson715")||I.Definition==TEXT("ue_rsh12"));Rig->InitializeWeaponVisuals(true);RigDefinition=I.Definition;
        // Canvas follows the authored footprint: a fixed table keyed on definition names silently
        // shrinks any weapon whose slot aspect differs (QBZ-191 and ASH-12 rendered ~25% narrow).
        const FIntPoint Grid=ColdSteelInventory::BaseFootprint(I);IconCanvasWidth=FMath::Max(256,FMath::RoundToInt(320.f*float(Grid.X)/FMath::Max(1,Grid.Y)));
    }
    PrepareStep=3;return true;
    }
    auto* Mesh=Rig->AKMViewmodel.Get();if(!Mesh||!Mesh->GetSkeletalMeshAsset())return false;
    const auto* Asset=Mesh->GetSkeletalMeshAsset();const auto* Render=Asset->GetResourceForRendering();if(!Render||Render->LODRenderData.IsEmpty())return false;
    if(PrepareStep==6){
        if(!bCatalogExport)GetGameInstance()->GetSubsystem<UColdSteelPickupStudio>()->Warm(I,&WorkingBounds.Pickup);
        PrepareStep=7;return true;
    }
    FFPSPerformanceScope AssemblyScope(bCatalogExport?nullptr:GetGameInstance(),TEXT("Icon.AssemblyAndBounds"));
    if(PrepareStep==3){
    if(AttachmentStep==0){
    // Do not propagate visibility to children: a reused Rig keeps hidden attachment components from prior recipes.
    Mesh->SetRelativeTransform(FTransform::Identity);Mesh->SetVisibility(true,false);
    if(!Rig->SampleRSH12Presentation(Rig->IdleAnimation)){Mesh->PlayAnimation(Rig->IdleAnimation,false);Mesh->SetPosition(0.f,false);}Mesh->TickAnimation(0.f,false);Mesh->RefreshBoneTransforms();Mesh->UpdateComponentToWorld();
    }
    const auto Parts=bCatalogExport?CatalogExportParts(I):GetGameInstance()->GetSubsystem<UGunsmithSystem>()->Installed(I);
    // One fitting per tick; the game-thread component APIs are not thread safe.
    if(AttachmentStep<11){
        const bool bAkm=I.Definition==AKMRedRidge::Weapon;
        const bool bA762=I.Definition==A762EMRail::Weapon;
        const bool bM4=I.Definition==M4FrostArcane::Weapon;
        const bool bHK416=I.Definition==HK416SilentHunter::Weapon;
        const bool bM16=I.Definition==M16DawnVerdict::Weapon;
        const bool bASH=I.Definition==ASH12Eclipse::Weapon;
        const bool bHasBodyMod=Rig->bUseQBZ191||bAkm||bA762||bM4||bHK416||bM16||bASH;
        const TCHAR* Slots[]={bHasBodyMod?TEXT("body"):TEXT("underbarrel"),TEXT("optic"),TEXT("magazine"),TEXT("muzzle"),TEXT("stock"),TEXT("reargrip"),TEXT("tactical"),TEXT("bipod"),TEXT("reload_device"),bHasBodyMod?TEXT("underbarrel"):TEXT("bolt"),TEXT("sights")};
        FFPSPerformanceScope FitScope(bCatalogExport?nullptr:GetGameInstance(),TEXT("Icon.AttachmentSlice"),Slots[AttachmentStep]);
        switch(AttachmentStep++){
        case 0:
            if(bAkm)
            {
                const USkeletalMesh* PrevMesh=Mesh->GetSkeletalMeshAsset();
                AKMBodyExterior::Apply(Mesh,Parts.FindRef(AKMRedRidge::Slot));
                Rig->InitializeFoldingSights();
                if(Mesh->GetSkeletalMeshAsset()!=PrevMesh)
                {
                    Rig->OpticVariant.Reset();Rig->MuzzleVariant.Reset();
                    if(!Rig->SampleRSH12Presentation(Rig->IdleAnimation)){Mesh->PlayAnimation(Rig->IdleAnimation,false);Mesh->SetPosition(0.f,false);}
                    Mesh->TickAnimation(0.f,false);Mesh->RefreshBoneTransforms();Mesh->UpdateComponentToWorld();
                }
            }
            else if(bA762)
            {
                const USkeletalMesh* PrevMesh=Mesh->GetSkeletalMeshAsset();
                A762EMRail::Apply(Mesh,Parts.FindRef(A762EMRail::Slot));
                if(Mesh->GetSkeletalMeshAsset()!=PrevMesh)
                {
                    Rig->OpticVariant.Reset();Rig->MuzzleVariant.Reset();
                    if(!Rig->SampleRSH12Presentation(Rig->IdleAnimation)){Mesh->PlayAnimation(Rig->IdleAnimation,false);Mesh->SetPosition(0.f,false);}
                    Mesh->TickAnimation(0.f,false);Mesh->RefreshBoneTransforms();Mesh->UpdateComponentToWorld();
                }
            }
            else if(bM4)
            {
                const USkeletalMesh* PrevMesh=Mesh->GetSkeletalMeshAsset();
                M4FrostArcane::Apply(Mesh,Parts.FindRef(M4FrostArcane::Slot));
                if(Mesh->GetSkeletalMeshAsset()!=PrevMesh)
                {
                    Rig->OpticVariant.Reset();Rig->MuzzleVariant.Reset();
                    RearGripStandardSRGI1::ClearAdapter(Mesh);
                    M4EnergyAccelerator::ConfigureRearGripExtension(Rig,Mesh,Rig->RearGripAttachment,FString(),false);
                    Rig->InitializeFoldingSights();
                    if(!Rig->SampleRSH12Presentation(Rig->IdleAnimation)){Mesh->PlayAnimation(Rig->IdleAnimation,false);Mesh->SetPosition(0.f,false);}
                    Mesh->TickAnimation(0.f,false);Mesh->RefreshBoneTransforms();Mesh->UpdateComponentToWorld();
                }
            }
            else if(Rig->bUseQBZ191)
            {
                if(QBZ191Obsidian::Apply(Mesh,Parts))
                {
                    Rig->OpticVariant.Reset();Rig->MuzzleVariant.Reset();
                    Rig->InitializeFoldingSights();
                    Mesh->PlayAnimation(Rig->IdleAnimation,false);Mesh->SetPosition(0.f,false);
                    Mesh->TickAnimation(0.f,false);Mesh->RefreshBoneTransforms();Mesh->UpdateComponentToWorld();
                }
            }
            else if(bHK416)
            {
                const USkeletalMesh* PrevMesh=Mesh->GetSkeletalMeshAsset();
                HK416SilentHunter::Apply(Mesh,Parts.FindRef(HK416SilentHunter::Slot));
                if(Mesh->GetSkeletalMeshAsset()!=PrevMesh)
                {
                    Rig->OpticVariant.Reset();Rig->MuzzleVariant.Reset();
                    if(!Rig->SampleRSH12Presentation(Rig->IdleAnimation)){Mesh->PlayAnimation(Rig->IdleAnimation,false);Mesh->SetPosition(0.f,false);}
                    Mesh->TickAnimation(0.f,false);Mesh->RefreshBoneTransforms();Mesh->UpdateComponentToWorld();
                }
            }
            else if(bASH)
            {
                const auto* Prev=Mesh->GetSkeletalMeshAsset();
                ASH12Eclipse::Apply(Mesh,Parts);
                if(Prev!=Mesh->GetSkeletalMeshAsset())
                {
                    Rig->OpticVariant.Reset();Rig->MuzzleVariant.Reset();
                    Rig->InitializeFoldingSights();
                    Mesh->PlayAnimation(Rig->IdleAnimation,false);
                    Mesh->SetPosition(0.f,false);
                }
                Mesh->TickAnimation(0.f,false);Mesh->RefreshBoneTransforms();Mesh->UpdateComponentToWorld();
            }
            else if(bM16)
            {
                const USkeletalMesh* PrevMesh=Mesh->GetSkeletalMeshAsset();
                M16DawnVerdict::Apply(Mesh,Parts.FindRef(M16DawnVerdict::Slot));
                if(auto* Astral=Rig->FindComponentByClass<UM16AstralOrreryComponent>())
                    Astral->SyncPreviewRings(M16AstralOrrery::InstalledOn(Mesh));
                if(Mesh->GetSkeletalMeshAsset()!=PrevMesh)
                {
                    Rig->OpticVariant.Reset();Rig->MuzzleVariant.Reset();
                    Rig->InitializeFoldingSights();
                    if(!Rig->SampleRSH12Presentation(Rig->IdleAnimation)){Mesh->PlayAnimation(Rig->IdleAnimation,false);Mesh->SetPosition(0.f,false);}
                    Mesh->TickAnimation(0.f,false);Mesh->RefreshBoneTransforms();Mesh->UpdateComponentToWorld();
                }
            }
            else Rig->SetGunsmithHandstop(Parts.FindRef(I.Definition==M24WeaponAssets::Definition?TEXT("body"):TEXT("underbarrel")));
            break;
        case 1:Rig->SetGunsmithOpticVariant(Parts.FindRef(TEXT("optic")));break;
        case 2:
            Rig->SetGunsmithMagazineAttachment(Parts.FindRef(TEXT("magazine")));
            PolymerMagazine::Show(Rig->LargeDrum,bCatalogExport?PolymerMagazine::MaxVisible:static_cast<int32>(I.Magazine));
            break;
        case 3:Rig->SetGunsmithMuzzle(Parts.FindRef(TEXT("muzzle")));break;
        case 4:Rig->SetGunsmithStock(Parts.FindRef(TEXT("stock")));break;
        case 5:Rig->SetGunsmithRearGrip(Parts.FindRef(TEXT("reargrip")),bCatalogExport?nullptr:GetGameInstance()->GetSubsystem<UGunsmithSystem>()->Weapon(I.Definition),Parts.FindRef(TEXT("grip_body")));break;
        case 6:Rig->SetGunsmithTactical(Parts.FindRef(TEXT("tactical")),Parts.FindRef(TEXT("tactical_secondary")));break;
        case 7:Rig->SetGunsmithBipod(Parts.FindRef(TEXT("bipod")));break;
        case 8:Rig->SetSuper90Speedloader((I.Definition==Super90WeaponAssets::Definition||I.Definition==M870WeaponAssets::Definition)
            &&Parts.FindRef(TEXT("reload_device"))==Super90SpeedloaderAssets::Id);break;
        case 9:
            if(I.Definition==M24WeaponAssets::Definition)M24Attachments::SetBoltMaterial(Mesh,Parts.FindRef(TEXT("bolt")));
            else if(bHasBodyMod)Rig->SetGunsmithHandstop(Parts.FindRef(TEXT("underbarrel")));
            break;
        default:Rig->UpdateFoldingSights(1.f);break;
        }
        return true;
    }
    for(int32 L=0;L<Render->LODRenderData.Num();++L)for(int32 S=0;S<Render->LODRenderData[L].RenderSections.Num();++S){
        const int32 M=Render->LODRenderData[L].RenderSections[S].MaterialIndex;const FString Name=Asset->GetMaterials()[M].MaterialSlotName.ToString().ToLower();
        // Named weapon handles are not hands; keep names such as HandLeft eligible.
        const bool HandMaterial=Name.Contains(TEXT("hand"))&&!Name.Contains(TEXT("handguard"))&&!Name.Contains(TEXT("charginghandle"))&&!Name.Contains(TEXT("carryhandle"))&&!Name.EndsWith(TEXT("_handle"));
        if(Super90WeaponAssets::IsLooseShellMaterial(Asset->GetMaterials()[M].MaterialSlotName)||HandMaterial||WeaponPresentationMaterials::IsArmSection(Asset->GetMaterials()[M]))Mesh->ShowMaterialSection(M,S,false,L);
    }
    const FVector Pivot=Mesh->GetSocketLocation(TEXT("WPN_SOCKET_Magazine"));
    FVector Barrel=(Mesh->GetSocketLocation(TEXT("WPN_FrontSight"))-Mesh->GetSocketLocation(TEXT("WPN_RearSight"))).GetSafeNormal();
    FVector Up=Mesh->GetSocketLocation(TEXT("WPN_RearSight"))-Pivot;
    if(I.Definition==TEXT("ue_rsh12")){
        // RSH sight anchors frame ADS; the fitted muzzle basis follows the actual
        // barrel and receiver rails. Use that physical frame for horizontal art.
        const FTransform Root=Mesh->GetSocketTransform(TEXT("WPN_root"));
        const FQuat BarrelFrame=RSH12MuzzleAssets::Mount().GetRotation();
        Barrel=Root.TransformVectorNoScale(BarrelFrame.GetAxisX()).GetSafeNormal();
        Up=Root.TransformVectorNoScale(BarrelFrame.GetAxisZ()).GetSafeNormal();
    }
    if(!Barrel.IsNearlyZero()){
        const FQuat Align=FRotationMatrix::MakeFromXZ(-FVector::RightVector,FVector::UpVector).ToQuat()*FRotationMatrix::MakeFromXZ(Barrel,Up).ToQuat().Inverse();
        FTransform Pose=Mesh->GetComponentTransform();Pose.SetLocation(FVector(500,0,0)+Align.RotateVector(Pose.GetLocation()-Pivot));Pose.SetRotation(Align*Pose.GetRotation());Mesh->SetWorldTransform(Pose);
    }
    Mesh->RefreshBoneTransforms();Mesh->UpdateChildTransforms();Capture->ShowOnlyComponents.Reset();Capture->ShowOnlyComponent(Mesh);
    PrepareStep=4;return true;
    }
    const auto& LOD=Render->LODRenderData[0];
    TArray<USceneComponent*> Children;Mesh->GetChildrenComponents(true,Children);
    for(auto* Child:Children)if(auto* Part=Cast<UStaticMeshComponent>(Child);Part&&Part->IsVisible()&&Part->GetStaticMesh()){Part->UpdateComponentToWorld();Capture->ShowOnlyComponent(Part);}
    const FString BoundsKey=Key(I);
    if(PrepareStep==4){
        if(!bBoundsStarted){
            if(const auto* Cached=PreparedBoundsCache.Find(BoundsKey)){
                WorkingBounds=*Cached;bBoundsCacheHit=true;PrepareStep=5;return true;
            }
            bBoundsStarted=true;bBoundsCacheHit=false;
            const auto SocketLocal=[Mesh](const TCHAR* Name){return Mesh->GetSocketTransform(FName(Name),RTS_Component).GetLocation();};
            const FVector LocalBarrel=(SocketLocal(TEXT("WPN_FrontSight"))-SocketLocal(TEXT("WPN_RearSight"))).GetSafeNormal();
            const FVector LocalUp=SocketLocal(TEXT("WPN_RearSight"))-SocketLocal(TEXT("WPN_SOCKET_Magazine"));
            BoundsPickupPose=FTransform(LocalBarrel.IsNearlyZero()?FQuat::Identity:FRotationMatrix::MakeFromXZ(LocalBarrel,LocalUp).ToQuat().Inverse());
            BoundsIconPose=Mesh->GetComponentTransform();
            Mesh->GetCurrentRefToLocalMatrices(BoundsBoneMatrices,0);
#if WITH_EDITOR
            if(bCatalogExport)
                SkeletonFitArt::Record(Mesh,Rig->StockAttachment.Get(),Children,I.Definition,CatalogExportParts(I).FindRef(TEXT("body")),BoundsBoneMatrices);
#endif
        }
        FFPSPerformanceScope BoundsScope(bCatalogExport?nullptr:GetGameInstance(),TEXT("Icon.SkinnedBounds"));
        const double Deadline=FPlatformTime::Seconds()+.0015;
        if(auto* Weights=Mesh->GetSkinWeightBuffer(0)){
            while(BoundsSection<LOD.RenderSections.Num()){
                const auto& Section=LOD.RenderSections[BoundsSection];
                if(!Mesh->IsMaterialSectionShown(Section.MaterialIndex,0) || (Asset->GetMaterials().IsValidIndex(Section.MaterialIndex) && Super90WeaponAssets::IsLooseShellMaterial(Asset->GetMaterials()[Section.MaterialIndex].MaterialSlotName))){++BoundsSection;BoundsVertex=0;continue;}
                const uint32 End=FMath::Min(BoundsVertex+512,Section.NumVertices);
                for(;BoundsVertex<End;++BoundsVertex){
                    const FVector Vertex(USkinnedMeshComponent::GetSkinnedVertexPosition(Mesh,Section.BaseVertexIndex+BoundsVertex,LOD,*Weights,BoundsBoneMatrices));
                    WorkingBounds.Icon+=BoundsIconPose.TransformPosition(Vertex);
                    WorkingBounds.Pickup+=BoundsPickupPose.TransformPosition(Vertex);
                }
                if(BoundsVertex==Section.NumVertices){++BoundsSection;BoundsVertex=0;}
                if(BoundsSection<LOD.RenderSections.Num()&&FPlatformTime::Seconds()>=Deadline)return true;
            }
        }
        for(auto* Child:Children)if(auto* Part=Cast<UStaticMeshComponent>(Child);Part&&Part->IsVisible()&&Part->GetStaticMesh()){
            WorkingBounds.Icon+=Part->GetStaticMesh()->GetBoundingBox().TransformBy(Part->GetComponentTransform());
            const FTransform LocalPart=Part->GetComponentTransform().GetRelativeTransform(BoundsIconPose);
            WorkingBounds.Pickup+=Part->GetStaticMesh()->GetBoundingBox().TransformBy(LocalPart*BoundsPickupPose);
        }
        if(!WorkingBounds.Icon.IsValid||!WorkingBounds.Pickup.IsValid)return false;
        if(PreparedBoundsCache.Num()>=64)PreparedBoundsCache.Empty();
        PreparedBoundsCache.Add(BoundsKey,WorkingBounds);
        BoundsBoneMatrices.Reset();PrepareStep=5;return true;
    }
    const FBox Bounds=WorkingBounds.Icon;
    if(!Bounds.IsValid)return false;
    // A mesh without a physics asset can retain rest-pose arms bounds far from the posed gun.
    // Enclose the measured pose for frustum culling; framing still uses the visible geometry above.
    Mesh->SetBoundsScale(1.f);Mesh->InvalidateCachedBounds();Mesh->UpdateBounds();
    const FVector Required=(Bounds.GetCenter()-Mesh->Bounds.Origin).GetAbs()+Bounds.GetExtent();
    const FVector Extent=Mesh->Bounds.BoxExtent;
    const float CullingScale=FMath::Max3(float(Required.X/FMath::Max(Extent.X,.01)),float(Required.Y/FMath::Max(Extent.Y,.01)),float(Required.Z/FMath::Max(Extent.Z,.01)));
    Mesh->SetBoundsScale(FMath::Max(1.f,CullingScale*1.02f));Mesh->InvalidateCachedBounds();Mesh->UpdateBounds();
    const int32 Width=IconCanvasWidth;
    if(Target->SizeX!=Width||Target->SizeY!=320)Target->ResizeTarget(Width,320);
    const FVector Size=Bounds.GetSize(),Center=Bounds.GetCenter();const float Aspect=float(Width)/320.f;
    // .91f is the melee rule (ColdSteelMeleeIcon.cpp): the dominant axis fills 91% of the frame,
    // and the silhouette centre, not a magic offset, sits at the frame centre.
    // Keep the same magnification as the matching full-length 725. Short_R1/Source/variant.json
    // records the muzzle displacement in UE cm. Leave the actual bounds intact for pickups.
    const bool bShort725=I.Definition==OverUnder725::Id && BoundsKey.Contains(TEXT("|short725="));
    constexpr float Short725MuzzleShiftCm=16.271245f;
    const float FramedLength=float(Size.Y)+(bShort725?Short725MuzzleShiftCm:0.f);
    Capture->SetWorldLocation(FVector(Bounds.Min.X-200,Center.Y,Center.Z));
    Capture->SetWorldRotation(FRotator::ZeroRotator);
    Capture->OrthoWidth=FMath::Max(FramedLength,float(Size.Z)*Aspect)/.91f;
    Capture->bAutoCalculateOrthoPlanes=false;Capture->bUseCustomProjectionMatrix=true;Capture->CustomProjectionMatrix=FReversedZOrthoMatrix(Capture->OrthoWidth*.5f,Capture->OrthoWidth*.5f/Aspect,1.f/2000.f,-.1f);
    CaptureMeshes.Reset();CaptureMaterials.Reset();CaptureTextures.Reset();CaptureMeshes.Add(Mesh);
    // Only visible gun sections and mounted parts participate; hidden arms must not delay an icon.
    for(const auto& Section:LOD.RenderSections)if(Mesh->IsMaterialSectionShown(Section.MaterialIndex,0))
        if(auto* Material=Mesh->GetMaterial(Section.MaterialIndex))CaptureMaterials.AddUnique(Material);
    for(auto* Child:Children)if(auto* Part=Cast<UStaticMeshComponent>(Child);Part&&Part->IsVisible()&&Part->GetStaticMesh()){
        CaptureMeshes.Add(Part);for(auto* Material:Part->GetMaterials())if(Material)CaptureMaterials.AddUnique(Material);
    }
    for(UMaterialInterface* Material:CaptureMaterials){
        TArray<UTexture*> Used;Material->GetUsedTextures(Used);
        for(auto* Texture:Used)if(Texture)CaptureTextures.AddUnique(Texture);
    }
    RequestCaptureTextureMips();
    Studio->GetWorld()->SendAllEndOfFrameUpdates();
    AssemblyScope.Finish();
    PrepareStep=6;
    UE_LOG(LogTemp,Display,TEXT("WeaponIcon: prepare key=%s mesh=%s parts=%d bounds=%s"),*Key(I),*Asset->GetPathName(),Capture->ShowOnlyComponents.Num(),*Size.ToString());
    return true;
}
namespace
{
int32 IconTextureMipCount(UTexture2D* Texture, int32 CaptureSize)
{
    const int32 MaxPixels=FMath::Min(1024u,FMath::RoundUpToPowerOfTwo(uint32(FMath::Max(256,CaptureSize))));
    int32 Mips=Texture->GetNumMips();
    int32 Dimension=FMath::Max(Texture->GetSizeX(),Texture->GetSizeY());
    while(Dimension>MaxPixels && Mips>1){Dimension=FMath::Max(1,Dimension/2);--Mips;}
    return FMath::Min(Mips,Texture->GetNumMipsAllowed(false));
}
}

void UColdSteelWeaponIcons::RequestCaptureTextureMips()
{
    for(UTexture* Texture:CaptureTextures){
        if(bCatalogExport)
        {
            Texture->SetForceMipLevelsToBeResident(12.f);
#if WITH_EDITOR
            Texture->WaitForStreaming();
#endif
        }
        else IsCaptureTextureReady(Texture);
    }
}

bool UColdSteelWeaponIcons::IsCaptureTextureReady(UTexture* Texture)
{
    if(bCatalogExport)return Texture->IsFullyStreamedIn();
    if(auto* Texture2D=Cast<UTexture2D>(Texture)){
        // The runtime preview only needs mips appropriate to its render target. Do not pin
        // full 4K/8K weapon maps or take away the game scene's texture budget.
        if(Texture2D->VirtualTextureStreaming)return Texture2D->GetResource()!=nullptr;
        int32 CaptureSize=FMath::Max(Target->SizeX,Target->SizeY);
        const bool UseBagResolution=!Queue.IsEmpty()&&Queue[0].DeferredAttempts>=1;
        // Under streaming pressure, the bag cell only spans about a quarter of the capture width.
        if(UseBagResolution)CaptureSize=FMath::DivideAndRoundUp(CaptureSize,4);
        const int32 Wanted=IconTextureMipCount(Texture2D,CaptureSize);
        if(Wanted<=0 || !Texture2D->GetResource())return false;
        const bool PendingStream=Texture2D->HasPendingInitOrStreaming();
        if(Texture2D->GetNumResidentMips()>=Wanted){
            if(!PendingStream)return true;
            const auto& State=Texture2D->GetStreamableResourceState();
            if(UseBagResolution&&!State.bHasPendingInitHint&&State.NumRequestedLODs>=Wanted)return true;
        }
        if(!PendingStream)Texture2D->StreamIn(Wanted,false);
        return false;
    }
    return Texture->IsFullyStreamedIn();
}

void UColdSteelWeaponIcons::FinishJob(bool bSuccess)
{
    CancelReadback();
    ResetPreparation();
    const FString K=Queue[0].Key;
    UFPSPerformanceMetricsSubsystem::CountIconAction(GetGameInstance(),bSuccess?EFPSIconAction::Completed:EFPSIconAction::Failed);
    if(bSuccess)UFPSPerformanceMetricsSubsystem::RecordMarker(GetGameInstance(),TEXT("Icon.Completed"),K);
    else{
        FFPSIconFailure Failure;Failure.Recipe=K;Failure.Stage=FailureStage;Failure.Resource=FailureResource;
        Failure.Reason=FailureReason.IsEmpty()?TEXT("图标准备失败，尚无更细分原因"):FailureReason;
        Failure.bReasonTruncated=Failure.Reason.Len()>2048;Failure.Reason=Failure.Reason.Left(2048);
        Failure.Seconds=FPlatformTime::Seconds();Failure.FrameId=GFrameCounter;Failure.OccurredAtUtc=FDateTime::UtcNow().ToIso8601();
        if(RecentFailures.Num()==MaxFailureDetails)RecentFailures.RemoveAt(0,1,EAllowShrinking::No);
        RecentFailures.Add(Failure);
        UFPSPerformanceMetricsSubsystem::RecordMarker(GetGameInstance(),TEXT("Icon.Failed"),
            FString::Printf(TEXT("%s stage=%s resource=%s reason=%s%s"),*K,*Failure.Stage.ToString(),*Failure.Resource,*Failure.Reason,Failure.bReasonTruncated?TEXT(" [truncated]"):TEXT("")));
        UE_LOG(LogTemp,Warning,TEXT("WeaponIcon: render failed %s; using catalog image"),*K);Failed.Add(K);
        if(FailureStage==TEXT("Icon.ReadinessBudget")||FailureStage==TEXT("Icon.AwaitCompiledMaterial")||FailureStage==TEXT("Icon.Readback"))
            FailedRetryAfterSeconds.Add(K,FPlatformTime::Seconds()+15.0);
        else
            FailedRetryAfterSeconds.Remove(K);
    }
    Pending.Remove(K);Queue.RemoveAt(0);Stage=0;Warmup=0;AttemptStartSeconds=0.0;StageActiveSeconds=0.0;LastPrepareStep=-1;LastAttachmentStep=-1;CaptureMaterialStatus.Reset();
    WaitReason=NAME_None;WaitResource.Reset();WaitBaseMaterial.Reset();WaitStartSeconds=0.0;
    ReadinessPolls=CaptureSubmissions=0;bBoundsCacheHit=false;
    TRACE_CPUPROFILER_EVENT_SCOPE(FPS_Icon_NotifyReady);
    FFPSPerformanceScope NotifyScope(GetGameInstance(),TEXT("Icon.NotifyReady"),K);
    OnReady.Broadcast(K);
}
void UColdSteelWeaponIcons::SetWaitState(FName Reason, const FString& Resource)
{
    if(WaitReason==Reason&&WaitResource==Resource)return;
    WaitReason=Reason;WaitResource=Resource;
    WaitStartSeconds=Reason.IsNone()?0.0:FPlatformTime::Seconds();
    if(!bCatalogExport&&!Queue.IsEmpty())UFPSPerformanceMetricsSubsystem::RecordMarker(GetGameInstance(),TEXT("Icon.WaitState"),
        FString::Printf(TEXT("%s reason=%s resource=%s"),*Queue[0].Key,*Reason.ToString(),*Resource));
}

bool UColdSteelWeaponIcons::SubmitMaterialReadiness()
{
    FFPSPerformanceScope Scope(bCatalogExport?nullptr:GetGameInstance(),TEXT("Icon.MaterialReadinessSubmit"));
    FailureStage=TEXT("Icon.MaterialReadiness");
    TArray<const FMaterialRenderProxy*> Proxies;
    for(UMaterialInterface* Material:CaptureMaterials){
#if WITH_EDITOR
        if(const auto* Resource=Material->GetMaterialResource(Studio->GetScene()->GetShaderPlatform());Resource&&!Resource->GetCompileErrors().IsEmpty()){
            FailureResource=Material->GetPathName();FailureReason=FString::Join(Resource->GetCompileErrors(),TEXT("; "));
            UE_LOG(LogTemp,Warning,TEXT("WeaponIcon: material compile failed %s: %s"),*FailureResource,*FailureReason);
            return false;
        }
#endif
        Proxies.Add(Material->GetRenderProxy());
    }
    if(Proxies.IsEmpty()){FailureReason=TEXT("没有可用于图标捕获的材质代理");return false;}
    CaptureMaterialStatus=MakeShared<TAtomic<int32>,ESPMode::ThreadSafe>(-2);
    const auto Status=CaptureMaterialStatus;
    const auto Level=Studio->GetScene()->GetFeatureLevel();
    ++ReadinessPolls;
    ENQUEUE_RENDER_COMMAND(WeaponIconMaterialsReady)([Status,Proxies,Level](FRHICommandListImmediate&){
        int32 Result=-1;
        // Touch every proxy in one pass so all unready attachment materials warm/resolve in parallel
        // rather than stalling serially one material per attempt.
        for(int32 Index=0;Index<Proxies.Num();++Index){
            const FMaterialRenderProxy* Fallback=nullptr;
            if(!Proxies[Index]){if(Result==-1)Result=Index;continue;}
            const auto& Material=Proxies[Index]->GetMaterialWithFallback(Level,Fallback);
            if((Fallback||!Material.IsRenderingThreadShaderMapComplete()) && Result==-1){Result=Index;}
        }
        Status->Store(Result);
    });
    return true;
}

#if WITH_EDITOR
void UColdSteelWeaponIcons::MaterialCompiled(UMaterialInterface* Material)
{
    if(!Material||WaitingForMaterialCompile.IsEmpty())return;
    const FSoftObjectPath CompiledPath(Material);
    TSet<FString> Ready;
    for(auto It=WaitingForMaterialCompile.CreateIterator();It;++It)
    {
        auto* Waiting=Cast<UMaterialInterface>(It.Value().ResolveObject());
        if(It.Value()!=CompiledPath&&(!Waiting||Waiting->GetMaterial()!=Material))continue;
        Ready.Add(It.Key());
        Failed.Remove(It.Key());
        FailedRetryAfterSeconds.Remove(It.Key());
        It.RemoveCurrent();
    }
    if(Ready.IsEmpty())return;
    if(const auto* Profile=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>())
        for(const auto& Item:Profile->Items())
            if(Supports(Item)&&Ready.Contains(Key(Item)))Request(Item,Item.Place==1);
}
#endif

int32 UColdSteelWeaponIcons::JobPriorityTier(const FJob& Job, bool bInventoryOpen, bool bWarehouseOpen) const
{
    if(Job.bJustModified)return 0;
    if(Job.Item.Place==1)return 1;
    if(bInventoryOpen && (Job.Item.Place==0 || Job.Item.Place==ColdSteelInventory::ColdSteelCompartment::Place))return 2;
    if(bWarehouseOpen && Job.Item.Place==4)return 2;
    if(!bInventoryOpen && !bWarehouseOpen)return 2;
    return 3;
}

void UColdSteelWeaponIcons::PreemptCurrentJob(double Now)
{
    if(Queue.IsEmpty()||Stage==3)return;
    ResetPreparation();
    FJob Paused=MoveTemp(Queue[0]);
    Paused.RetryAfterSeconds=Now;
    Queue.RemoveAt(0);
    Queue.Add(MoveTemp(Paused));
    Stage=0;Warmup=0;AttemptStartSeconds=0.0;StageActiveSeconds=0.0;LastPrepareStep=-1;LastAttachmentStep=-1;
    CaptureMaterialStatus.Reset();
    WaitReason=NAME_None;WaitResource.Reset();WaitBaseMaterial.Reset();WaitStartSeconds=0.0;
    ReadinessPolls=CaptureSubmissions=0;bBoundsCacheHit=false;
}

void UColdSteelWeaponIcons::DeferCurrentJob(double Now)
{
    // A blocked preview must eventually use its catalog image, not retain a permanent retry queue.
    const int32 MaxDefers=(Queue[0].bJustModified||Queue[0].Item.Place==1)?8:5;
    if(Queue[0].DeferredAttempts>=MaxDefers){
        FailureStage=TEXT("Icon.ReadinessBudget");FailureResource=WaitResource;
#if WITH_EDITOR
        // A cold editor shader cache can outlive the entire icon retry budget.
        // Retry the current item's recipe once its blocking shader finishes compiling.
        if(!bCatalogExport && WaitReason==TEXT("MaterialShader") && (WaitBaseMaterial.IsValid() || !WaitResource.IsEmpty()))
        {
            FailureStage=TEXT("Icon.AwaitCompiledMaterial");
            WaitingForMaterialCompile.Add(Queue[0].Key,WaitBaseMaterial.IsValid()?WaitBaseMaterial:FSoftObjectPath(WaitResource));
            auto& Compiled=UMaterial::OnMaterialCompilationFinished();
            if(!Compiled.IsBoundToObject(this))
                Compiled.AddUObject(this,&UColdSteelWeaponIcons::MaterialCompiled);
        }
#endif
        FailureReason=FString::Printf(TEXT("图标准备超过 %d 次尝试，使用目录图标；最后等待状态：%s"),MaxDefers+1,*WaitReason.ToString());
        FinishJob(false);return;
    }
    UFPSPerformanceMetricsSubsystem::CountIconAction(GetGameInstance(),EFPSIconAction::Deferred);
    UFPSPerformanceMetricsSubsystem::RecordMarker(GetGameInstance(),TEXT("Icon.Deferred"),
        FString::Printf(TEXT("%s reason=%s resource=%s polls=%d captures=%d"),*Queue[0].Key,*WaitReason.ToString(),*WaitResource,ReadinessPolls,CaptureSubmissions));
    ResetPreparation();
    FJob Deferred=MoveTemp(Queue[0]);++Deferred.DeferredAttempts;
    const double Step=(Deferred.bJustModified||Deferred.Item.Place==1)?1.5:2.0;
    Deferred.RetryAfterSeconds=Now+Step*FMath::Min(Deferred.DeferredAttempts,3);
    UE_LOG(LogTemp,Display,TEXT("WeaponIcon: deferred %s reason=%s resource=%s retry_in=%.1fs"),*Deferred.Key,*WaitReason.ToString(),*WaitResource,Deferred.RetryAfterSeconds-Now);
    Queue.RemoveAt(0);Queue.Add(MoveTemp(Deferred));
    Stage=0;Warmup=0;AttemptStartSeconds=0.0;StageActiveSeconds=0.0;LastPrepareStep=-1;LastAttachmentStep=-1;CaptureMaterialStatus.Reset();
    WaitReason=NAME_None;WaitResource.Reset();WaitBaseMaterial.Reset();WaitStartSeconds=0.0;ReadinessPolls=CaptureSubmissions=0;bBoundsCacheHit=false;
}

void UColdSteelWeaponIcons::Tick(float Delta)
{
    const double Now=FPlatformTime::Seconds();
    bool bPanelOpen=true;
    bool bInventoryOpen=false;
    bool bWarehouseOpen=false;
    if(!bCatalogExport)
    {
        const auto* Player=Cast<AFPSGAMEPlayerController>(GetGameInstance()->GetFirstLocalPlayerController());
        bPanelOpen=Player&&Player->IsItemIconPanelOpen();
        if(const auto* HUD=Player?Player->GetColdSteelHUD():nullptr)
        {
            bInventoryOpen=HUD->IsInventoryOpen();
            bWarehouseOpen=HUD->IsWarehouseOpen();
        }
        if(Stage==0)
        {
            // Keep queued Place metadata synced with live inventory so equipping/unequipping
            // immediately updates scheduling tier even without a fresh Request() call.
            if(const auto* Profile=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>())
            {
                for(FJob& Job:Queue)
                    if(!Job.Item.InstanceId.IsEmpty())
                        if(const FColdSteelItem* Live=Profile->FindItem(Job.Item.InstanceId))
                            Job.Item.Place=Live->Place;
            }
            const bool bHasPriorityWork=Queue.ContainsByPredicate([](const FJob& Job){return Job.bJustModified||Job.Item.Place==1;});
            if(!bPanelOpen&&!bHasPriorityWork)
            {
                if(Capture)
                {
                    if(StudioIdleSince==0.0)StudioIdleSince=Now;
                    else if(Now-StudioIdleSince>=3.0)ReleaseIdleStudioResources();
                }
                if(!Queue.IsEmpty())SetWaitState(TEXT("ItemPanelClosed"));
                return;
            }
            StudioIdleSince=0.0;
        }
    }
    if(Queue.IsEmpty())return;
    if(Stage==0){
        // Keep new studio work out of scene preparation and ordinary gameplay.
        // Cached/catalog icons remain available until an item panel needs live
        // thumbnails. Finish an already active job, including its GPU readback.
        if(!bCatalogExport)
        {
            if(const auto* Loading=GetGameInstance()->GetSubsystem<UTransitLoadingSubsystem>();
               Loading&&Loading->IsHoldingGameplayInput())
            {SetWaitState(TEXT("ScenePreparation"));return;}
        }
        int32 Eligible=INDEX_NONE;
        int32 BestTier=INT32_MAX;
        int32 BestDefers=INT32_MAX;
        for(int32 Index=0;Index<Queue.Num();++Index)
        {
            const FJob& Job=Queue[Index];
            if(Job.RetryAfterSeconds>Now)continue;
            const int32 Tier=JobPriorityTier(Job,bInventoryOpen,bWarehouseOpen);
            if(!bPanelOpen && Tier>1)continue;
            if(Tier<BestTier || (Tier==BestTier && Job.DeferredAttempts<BestDefers))
            {
                Eligible=Index;
                BestTier=Tier;
                BestDefers=Job.DeferredAttempts;
            }
        }
        if(Eligible==INDEX_NONE){SetWaitState(TEXT("RetryCooldown"));return;}
        if(Eligible>0){FJob Next=MoveTemp(Queue[Eligible]);Queue.RemoveAt(Eligible);Queue.Insert(MoveTemp(Next),0);}
    }
    TRACE_CPUPROFILER_EVENT_SCOPE(FPS_Icon_Tick);
    FFPSPerformanceScope TickScope(GetGameInstance(),TEXT("Icon.Tick"),Queue[0].Key);
    if(Stage==3){PollReadback();return;}
    if(Stage!=0){
        // Accumulate clamped active frame time so a single editor skeletal-mesh build hitch
        // never aborts a healthy Prepare() mid-flight.
        StageActiveSeconds+=FMath::Min(double(FMath::Max(0.f,Delta)),0.25);
        const double StageLimit=(Stage==4)?25.0:((Stage==5)?15.0:20.0);
        if(StageActiveSeconds>=StageLimit){DeferCurrentJob(Now);return;}
    }
    // Only yield after this tick has confirmed the blocker: a just-ready recipe should finish.
    // Immediately preempt off-screen/lower-tier jobs if a higher-tier job is waiting; otherwise
    // allow enough grace for UE 5.8 shader compilation (avg 2.1s, max 4.2s) to finish on Attempt 1.
    const auto YieldForOtherJob=[this,Now,bPanelOpen,bInventoryOpen,bWarehouseOpen](){
        const int32 CurTier=JobPriorityTier(Queue[0],bInventoryOpen,bWarehouseOpen);
        bool bSameTierReady=false;
        for(int32 Index=1;Index<Queue.Num();++Index)
        {
            if(Queue[Index].RetryAfterSeconds>Now)continue;
            const int32 OtherTier=JobPriorityTier(Queue[Index],bInventoryOpen,bWarehouseOpen);
            if(!bPanelOpen && OtherTier>1)continue;
            if(OtherTier<CurTier)
            {
                PreemptCurrentJob(Now);
                return true;
            }
            if(OtherTier==CurTier)bSameTierReady=true;
        }
        if(!bSameTierReady)return false;
        const double Grace=(CurTier<=1)?10.0:((CurTier==2)?6.0:2.5);
        if(StageActiveSeconds<Grace)return false;
        DeferCurrentJob(Now);return true;
    };
    if(Stage==0){
        ReadinessPolls=CaptureSubmissions=0;bBoundsCacheHit=false;
        FailureReason.Reset();FailureResource.Reset();FailureStage=TEXT("Icon.Prepare");
        AttemptStartSeconds=Now;StageActiveSeconds=0.0;LastPrepareStep=-1;LastAttachmentStep=-1;
        BeginResourceLoad(Queue[0].Item);Stage=4;return;
    }
    else if(Stage==4){
        if(ResourceLoad&&!ResourceLoad->HasLoadCompleted())return;
        for(const auto& Ref:RequiredResources)if(!Ref.ResolveObject()){
            FailureStage=TEXT("Icon.AsyncResources");FailureResource=Ref.ToString();FailureReason=TEXT("异步加载结束但展示资源不可用");FinishJob(false);return;
        }
        Stage=5;AttemptStartSeconds=Now;StageActiveSeconds=0.0;LastPrepareStep=-1;LastAttachmentStep=-1;SetWaitState(TEXT("PreparationSlices"));return;
    }
    else if(Stage==5){
        if(!Prepare(Queue[0].Item)){FinishJob(false);return;}
        if(PrepareStep!=LastPrepareStep || AttachmentStep!=LastAttachmentStep)
        {
            LastPrepareStep=PrepareStep;LastAttachmentStep=AttachmentStep;
            StageActiveSeconds=0.0;
        }
        if(PrepareStep>=7){Warmup=0;AttemptStartSeconds=Now;StageActiveSeconds=0.0;Stage=1;SetWaitState(TEXT("Warmup"));}
        return;
    }
    else if(Stage==1){
        Warmup+=Delta;if(Warmup<.3f)return;
        if(!SubmitMaterialReadiness()){FinishJob(false);return;}
        // One warm capture prepares scene resources. Polling readiness must not render the same scene repeatedly.
        USkyLightComponent::UpdateSkyCaptureContents(Studio->GetWorld());
        TRACE_CPUPROFILER_EVENT_SCOPE(FPS_Icon_CaptureSubmit);
        FFPSPerformanceScope CaptureScope(GetGameInstance(),TEXT("Icon.CaptureSubmit"));
        Capture->CaptureScene();++CaptureSubmissions;Warmup=0;StageActiveSeconds=0.0;Stage=2;SetWaitState(TEXT("RenderReadiness"));return;
    }
    else if(Stage==2){
        Warmup+=Delta;
        const int32 MaterialStatus=CaptureMaterialStatus.IsValid()?CaptureMaterialStatus->Load():-2;
        if(MaterialStatus==-2){
            // Preserve the last known blocker/age while its next asynchronous query is pending.
            if(WaitReason!=FName(TEXT("MaterialShader")))SetWaitState(TEXT("RenderReadiness"));
            return;
        }
        if(MaterialStatus>=0){
            UMaterialInterface* BlockingMat=CaptureMaterials.IsValidIndex(MaterialStatus)?CaptureMaterials[MaterialStatus].Get():nullptr;
            WaitBaseMaterial=(BlockingMat&&BlockingMat->GetMaterial())?FSoftObjectPath(BlockingMat->GetMaterial()):FSoftObjectPath();
            SetWaitState(TEXT("MaterialShader"),BlockingMat?BlockingMat->GetPathName():FString());
            if(YieldForOtherJob())return;
            if(Warmup>=.15f){Warmup=0;if(!SubmitMaterialReadiness())FinishJob(false);}
            return;
        }
        for(UTexture* Texture:CaptureTextures)if(!IsCaptureTextureReady(Texture)){
            SetWaitState(Texture->HasPendingInitOrStreaming()?TEXT("TextureStreaming"):TEXT("TextureNotFullyResident"),Texture->GetPathName());
            if(YieldForOtherJob())return;
            return;
        }
        SetWaitState(NAME_None);
        TRACE_CPUPROFILER_EVENT_SCOPE(FPS_Icon_FinalCaptureSubmit);
        FFPSPerformanceScope CaptureScope(GetGameInstance(),TEXT("Icon.FinalCaptureSubmit"));
        for(UMeshComponent* Part:CaptureMeshes)Part->MarkRenderStateDirty();Studio->GetWorld()->SendAllEndOfFrameUpdates();
        Capture->CaptureScene();++CaptureSubmissions;Stage=3;BeginReadback(Queue[0].Key);return;
    }
    FinishJob(false);
}

#if WITH_EDITOR
bool UColdSteelWeaponIcons::ExportCatalogIcon(const FString& Definition,const FString& Filename,const FString& BladePart,const TMap<FString,FString>* PartOverrides)
{
    // The commandlet supplies an uninitialized GameInstance solely as an UObject outer.
    // No profile subsystems, gameplay world or player equipment are created.
    bCatalogExport=true;
    FColdSteelItem Item;Item.Definition=Definition;Item.Data=TEXT("{}");
    FString CatalogText;TSharedPtr<FJsonObject> Catalog;
    for(const TCHAR* CatalogFile:{TEXT("items.json"),TEXT("staffs.json"),TEXT("bows.json")})
    {
        Catalog.Reset();
        if(!FFileHelper::LoadFileToString(CatalogText,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData")/CatalogFile))||
            !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(CatalogText),Catalog)||!Catalog)continue;
        const TSharedPtr<FJsonObject>* Data=nullptr;
        if(Catalog->TryGetObjectField(Definition,Data))
        {
            if(!BladePart.IsEmpty()||(PartOverrides&&!PartOverrides->IsEmpty()))
            {
                auto Parts=MakeShared<FJsonObject>();
                if(!BladePart.IsEmpty())Parts->SetStringField(TEXT("blade_1"),BladePart);
                if(PartOverrides)
                    for(const auto& Pair:*PartOverrides)
                        if(!Pair.Key.IsEmpty()&&!Pair.Value.IsEmpty()&&Pair.Value!=TEXT("false"))
                            Parts->SetStringField(Pair.Key,Pair.Value);
                (*Data)->SetObjectField(TEXT("gunsmith_parts"),Parts);
            }
            Item.Data.Reset();FJsonSerializer::Serialize((*Data).ToSharedRef(),TJsonWriterFactory<>::Create(&Item.Data));break;
        }
    }
    Request(Item);Tick(0.f);
    FAssetCompilingManager::Get().FinishAllCompilation();
    for(UTexture* Texture:CaptureTextures)Texture->WaitForStreaming();
    FlushRenderingCommands();
    // Offline catalog authoring may wait; runtime Tick never blocks for a GPU fence or worker.
    const double Deadline=FPlatformTime::Seconds()+30.0;
    while(!IsIdle()&&FPlatformTime::Seconds()<Deadline){
        ++GFrameCounter;
        FAssetCompilingManager::Get().ProcessAsyncTasks();
        ENQUEUE_RENDER_COMMAND(WeaponIconBeginFrame)([](FRHICommandListImmediate&){++GFrameNumberRenderThread;});
        Tick(.05f);
        ENQUEUE_RENDER_COMMAND(WeaponIconEndFrame)([](FRHICommandListImmediate& RHICmdList){RHICmdList.EndFrame();});
        FlushRenderingCommands();
        FPlatformProcess::Sleep(.005f);
    }
    const auto* Entry=Textures.Find(Key(Item));if(!Entry)return false;
    auto* Texture=Entry->Get();auto& Mip=Texture->GetPlatformData()->Mips[0];
    TArray64<uint8> Png;
    const auto* Pixels=static_cast<const FColor*>(Mip.BulkData.LockReadOnly());
    FImageUtils::PNGCompressImageArray(Texture->GetSizeX(),Texture->GetSizeY(),TArrayView64<const FColor>(Pixels,int64(Texture->GetSizeX())*Texture->GetSizeY()),Png);
    Mip.BulkData.Unlock();
    const bool bSaved=FFileHelper::SaveArrayToFile(Png,*Filename);
    if(bSaved)UE_LOG(LogTemp,Display,TEXT("WeaponIconCatalog: wrote %s"),*Filename);
    return bSaved;
}
#endif
