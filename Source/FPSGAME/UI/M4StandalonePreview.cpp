#include "M4GunsmithWidget.h"
#include "../Weapons/PolymerMagazine.h"
#include "ColdSteelMeleePreview.h"
#include "../Weapons/Bow/BowAssembly.h"
#include "../FPSGAMECharacter.h"
#include "../Weapons/GunsmithSystem.h"
#include "../Weapons/AKMRedRidge.h"
#include "../Weapons/AKMFireLanceRotorComponent.h"
#include "../Weapons/AKMBodyExterior.h"
#include "../Weapons/A762EMRail.h"
#include "../Weapons/M4FrostArcane.h"
#include "../Weapons/HK416SilentHunter.h"
#include "../Weapons/QBZ191Obsidian.h"
#include "../Weapons/M16DawnVerdict.h"
#include "../Weapons/ASH12Eclipse.h"
#include "../Weapons/M16AstralOrrery.h"
#include "../Weapons/M16AstralOrreryComponent.h"
#include "../Weapons/M24Attachments.h"
#include "../Weapons/M24WeaponAssets.h"
#include "../Weapons/M870WeaponAssets.h"
#include "../Weapons/Super90SpeedloaderAssets.h"
#include "../Weapons/Super90WeaponAssets.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Components/SkeletalMeshComponent.h"
#include "Camera/CameraComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Rendering/SkeletalMeshRenderData.h"

void UM4GunsmithWidget::SetStandaloneItem(const FColdSteelItem& Item)
{
    bStandalone=true;auto* G=GetGameInstance()->GetSubsystem<UGunsmithSystem>();
    if(G->IsBow(Item.Definition)){SetStandaloneBowItem(Item);return;}
    if(G->IsStaff(Item.Definition)){SetStandaloneStaffItem(Item);return;}
    // 采集工具没有 world_mesh，走 tool_mesh 的独立预览，不进剑类或角色枪架路径。
    if(G->IsTool(Item.Definition)){SetStandaloneToolItem(Item);return;}
    if(G->IsShield(Item.Definition)){SetStandaloneShieldItem(Item);return;}
    if(ColdSteelMeleePreview::Supports(Item)){SetStandaloneMeleeItem(Item);return;}
    if(!G->Weapon(Item.Definition)){CloseStandalonePreview();return;}
    if(StandaloneMelee)CloseStandalonePreview();
    const bool bUseDraft=G->IsOpen()&&G->Instance()==Item.InstanceId;
    const auto Parts=bUseDraft?G->Draft():G->Installed(Item);
    TArray<FString> Names;Parts.GetKeys(Names);Names.Sort();
    FString Key=Item.InstanceId+TEXT("|")+Item.Definition;for(const auto& N:Names)Key+=TEXT("|")+N+TEXT("=")+Parts[N];
    if(PolymerMagazine::IsOption(Parts.FindRef(TEXT("magazine"))))Key+=FString::Printf(TEXT("|polymer=%d"),static_cast<int32>(Item.Magazine));
    if(Key==StandaloneKey&&StandaloneRig)return;
    const bool bSameWeapon=StandaloneRig!=nullptr&&StandaloneKey.StartsWith(Item.InstanceId+TEXT("|")+Item.Definition);
    InitializePreview();if(!Studio)return;
    if(!StandaloneRig)
    {
        FActorSpawnParameters Spawn;Spawn.ObjectFlags=RF_Transient;Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
#if WITH_EDITOR
        Spawn.bTemporaryEditorActor=true;
#endif
        StandaloneRig=Studio->GetWorld()->SpawnActor<AFPSGAMECharacter>(FVector::ZeroVector,FRotator::ZeroRotator,Spawn);
    }
    if(!StandaloneRig)return;
    auto* Rig=StandaloneRig.Get();Rig->SetActorTickEnabled(false);Rig->SetActorEnableCollision(false);
    Rig->bInventoryWeaponReady=true;
    Rig->ActiveInventoryWeaponDefinition=Item.Definition;Rig->bUseM4Infima=(Item.Definition==TEXT("ue_m4a1")||Item.Definition==TEXT("ue_hk416"));Rig->bUseQBZ191=Item.Definition==TEXT("ue_qbz191");Rig->bUseASH12=Item.Definition==TEXT("ue_ash12");Rig->bUseM16=Item.Definition==TEXT("ue_m16a2");Rig->bUseM1911=(Item.Definition==TEXT("ue_m1911")||Item.Definition==TEXT("ue_g18")||Item.Definition==TEXT("ue_pit_viper2011")||Item.Definition==TEXT("ue_desert_eagle"));Rig->bUseDanWesson715=(Item.Definition==TEXT("ue_dan_wesson715")||Item.Definition==TEXT("ue_rsh12"));Rig->InitializeWeaponVisuals();
    AKMBodyExterior::Apply(Rig->AKMViewmodel,Parts.FindRef(AKMRedRidge::Slot));
    A762EMRail::Apply(Rig->AKMViewmodel,Parts.FindRef(A762EMRail::Slot));
    M4FrostArcane::Apply(Rig->AKMViewmodel,Parts.FindRef(M4FrostArcane::Slot));
    HK416SilentHunter::Apply(Rig->AKMViewmodel,Parts.FindRef(HK416SilentHunter::Slot));
    if(Item.Definition==QBZ191Obsidian::Weapon && QBZ191Obsidian::Apply(Rig->AKMViewmodel,Parts))Rig->InitializeFoldingSights();
    if(Item.Definition==ASH12Eclipse::Weapon)ASH12Eclipse::Apply(Rig->AKMViewmodel,Parts);
    M16DawnVerdict::Apply(Rig->AKMViewmodel,Parts.FindRef(M16DawnVerdict::Slot));
    Rig->InitializeFoldingSights();
    if(auto* Astral=Rig->FindComponentByClass<UM16AstralOrreryComponent>())
        Astral->SyncPreviewRings(M16AstralOrrery::InstalledOn(Rig->AKMViewmodel));
    Rig->SetGunsmithHandstop(Parts.FindRef(Item.Definition==TEXT("ue_m24")?TEXT("body"):TEXT("underbarrel")));
    Rig->SetGunsmithOpticVariant(Parts.FindRef(TEXT("optic")));Rig->SetGunsmithMagazineAttachment(Parts.FindRef(TEXT("magazine")));Rig->SetGunsmithMuzzle(Parts.FindRef(TEXT("muzzle")));Rig->SetGunsmithStock(Parts.FindRef(TEXT("stock")));Rig->SetGunsmithRearGrip(Parts.FindRef(TEXT("reargrip")),G->Weapon(Item.Definition),Parts.FindRef(TEXT("grip_body")));Rig->SetGunsmithTactical(Parts.FindRef(TEXT("tactical")),Parts.FindRef(TEXT("tactical_secondary")));Rig->UpdateFoldingSights(1.f);
    Rig->SetGunsmithBipod(Parts.FindRef(TEXT("bipod")));
    Rig->SetSuper90Speedloader((Item.Definition==Super90WeaponAssets::Definition||Item.Definition==M870WeaponAssets::Definition)
        &&Parts.FindRef(TEXT("reload_device"))==Super90SpeedloaderAssets::Id);
    if(Item.Definition==M24WeaponAssets::Definition)M24Attachments::SetBoltMaterial(Rig->AKMViewmodel,Parts.FindRef(TEXT("bolt")));
    PolymerMagazine::Show(Rig->LargeDrum,Item.Magazine);
    StandaloneKey=Key;StandaloneParts=Parts;PreviewBoundsCache.Empty();
    if(bSameWeapon){PoseStandalone();PreviewMotion=1.f;CaptureAccumulator=1.f;}
    else SetSidePreview(true);
}
void UM4GunsmithWidget::PoseStandalone()
{
    if(StandaloneMelee){if(ColdSteelBowAssembly::IsBowRoot(StandaloneMelee))SyncStandaloneBowPreview();else SyncStandaloneMeleePreview();return;}
    if(!StandaloneRig)return;auto* Rig=StandaloneRig.Get();auto* Mesh=Rig->AKMViewmodel.Get();
    Mesh->SetVisibility(true);if(!Rig->SampleRSH12Presentation(bAimPreview?Rig->AimAnimation:Rig->IdleAnimation)){Mesh->PlayAnimation(bAimPreview?Rig->AimAnimation:Rig->IdleAnimation,false);Mesh->SetPosition(0.f,false);}Mesh->TickAnimation(0.f,false);Mesh->RefreshBoneTransforms();
    Rig->FirstPersonCamera->SetFieldOfView(Rig->VerticalToHorizontalFOV(bAimPreview?Rig->EffectiveADSVerticalFOV():Rig->BaseVerticalFieldOfView));
    Rig->SetGunsmithInspection(!bAimPreview);
    // SyncStudioPreview applies the same arm mask to standalone and equipped guns.
    if(bAimPreview){Rig->bSightCalibrated=false;Rig->UpdateADSPose();Mesh->SetRelativeTransform(FTransform(Rig->CalibratedADSRotation,Rig->CalibratedADSLocation,FVector(Rig->ViewmodelScale)));}
    Mesh->UpdateComponentToWorld();Mesh->UpdateChildTransforms();PreviewBoundsCache.Empty();
}
void UM4GunsmithWidget::TickStandalonePreview(float Delta,TSharedPtr<SWidget> Surface)
{
    PreviewSurface=Surface;
    if(StandaloneRig)
    {
        if(auto* Astral=StandaloneRig->FindComponentByClass<UM16AstralOrreryComponent>())
            Astral->AdvancePreviewSpin(Delta);
        if(auto* FLRotor=StandaloneRig->FindComponentByClass<UAKMFireLanceRotorComponent>())
            FLRotor->AdvancePreviewSpin(Delta);
    }
    TickCapture(Delta);
}
void UM4GunsmithWidget::CloseStandalonePreview(){StandaloneRig=nullptr;StandaloneKey.Reset();StandaloneParts.Empty();ReleasePreview(false);}
