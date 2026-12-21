#include "M4GunsmithWidget.h"
#include "GunsmithPreviewLighting.h"
#include "../Weapons/ModularSwordVisual.h"
#include "../Weapons/Shield/ModularShieldVisual.h"
#include "../Weapons/Bow/BowAssembly.h"
#include "../Weapons/Staff/StaffAssembly.h"
#include "Components/MeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "../Weapons/LMG201WeaponAssets.h"
#include "../Weapons/PitViper2011WeaponAssets.h"
#include "../Weapons/Saiga12KWeaponAssets.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Engine/Texture2D.h"
#include "Materials/MaterialInterface.h"

void UM4GunsmithWidget::UpdatePreviewStreaming(float Delta)
{
    PreviewStreamingAccumulator+=Delta;
    if(bPreviewStreamingDirty||PreviewStreamingAccumulator>=1.f)
    {
        PreviewStreamingAccumulator=0.f;bPreviewStreamingDirty=false;
        PreviewStreamedTextures.Reset();
        if(StandaloneMelee)
        {
            TArray<UMeshComponent*> Parts;
            if(ColdSteelBowAssembly::IsBowRoot(StandaloneMelee))Parts=ColdSteelBowAssembly::Components(StandaloneMelee);
            else if(IsStaffWorkbench()){for(auto* Part:ColdSteelStaffAssembly::Components(StandaloneMelee))Parts.Add(Part);}
            else if(StandaloneMelee->ComponentHasTag(TEXT("ShieldAssembly"))){for(auto* Part:ColdSteelModularShield::Components(StandaloneMelee))Parts.Add(Part);}
            else for(auto* Part:ColdSteelModularSword::Components(StandaloneMelee))Parts.Add(Part);
            for(auto* Part:Parts)
            {
                TArray<UTexture*> Textures;Part->GetUsedTextures(Textures,GetCurrentMaterialQualityLevelChecked());
                for(auto* Texture:Textures)if(auto* Texture2D=Cast<UTexture2D>(Texture))PreviewStreamedTextures.AddUnique(Texture2D);
            }
        }
        for(const auto& Pair:StudioCopies)if(Pair.Key.IsValid()&&Pair.Value&&Pair.Value->IsVisible())
        {
            TArray<UTexture*> Textures;
            Pair.Value->GetUsedTextures(Textures,GetCurrentMaterialQualityLevelChecked());
            for(auto* Texture:Textures)if(auto* Texture2D=Cast<UTexture2D>(Texture))PreviewStreamedTextures.AddUnique(Texture2D);
        }
        // Renew a short lease for this assembly only. It expires after closing or
        // changing parts, without clearing another preview's residency request.
        for(const auto& Weak:PreviewStreamedTextures)if(auto* Texture=Weak.Get())Texture->SetForceMipLevelsToBeResident(3.f);
    }
    bPreviewStreamingPending=false;
    for(const auto& Weak:PreviewStreamedTextures)if(auto* Texture=Weak.Get())bPreviewStreamingPending|=Texture->HasPendingInitOrStreaming();
}

void UM4GunsmithWidget::CapturePreview()
{
    UpdatePreviewStreaming(0.f);
    // Gun framing excludes hidden arms and includes every fitted attachment.
    // Static workbench assemblies and ADS instead use their visible components.
    bool bSharedSwordGrip=false;
    FBox LightBounds=(!StandaloneMelee&&!bAimPreview)?PreviewFramingBounds:FBox(ForceInit);
    if(!LightBounds.IsValid)
    {
        const FTransform ToView=Capture->GetComponentTransform().Inverse();
        for(const auto& Weak:Capture->ShowOnlyComponents)
            if(auto* Part=Weak.Get();Part&&Part->IsVisible())
            {
                LightBounds+=Part->Bounds.GetBox().TransformBy(ToView);
                // Stock and modified grips share option IDs across different meshes.
                // Use the actual fitted leather surface for the calibrated studio fill.
                if(StandaloneMelee&&Part->ComponentHasTag(TEXT("SwordSlot=grip")))
                    if(const auto* Grip=Cast<UStaticMeshComponent>(Part))
                        bSharedSwordGrip|=Grip->GetMaterialIndex(TEXT("M_SharedGrip_Leather"))!=INDEX_NONE;
            }
    }
    bool bGraphite201=false,bPitViper2011=false,bSaiga12K=false,bDarkAkmFinish=false;
    for(const auto& Pair:StudioCopies)
        if(Pair.Key.IsValid()&&Pair.Value&&Pair.Value->IsVisible())
        {
            bDarkAkmFinish |= Pair.Key->ComponentHasTag(TEXT("AKM.RedRidge")) || Pair.Key->ComponentHasTag(TEXT("AKM.BlackFalcon"));
            if(auto* Skinned=Cast<USkeletalMeshComponent>(Pair.Value))
            {
                // QJB-201 upgraded to unified PKM/M249 matte 4K PBR (2026-12-21) -> uses standard Key=6/Fill=3/Sky=1 studio lighting!
                bPitViper2011|=PitViper2011WeaponAssets::Matches(Skinned);
                bSaiga12K|=Saiga12KWeaponAssets::Matches(Skinned);
            }
        }
    // Recalculate family-specific levels when the same widget changes weapons.
    // A restrained Pit Viper fill preserves contrast between its WS black
    // coating, copper barrel and polymer grip in the compact studio framing.
    const float KeyLevel=bDarkAkmFinish?1.8f:bPitViper2011?2.2f:(bGraphite201||bSaiga12K)?2.5f:6.f;
    const float FillLevel=bDarkAkmFinish?.35f:bPitViper2011?.5f:(bGraphite201||bSaiga12K)?.65f:3.f;
    const float SkyLevel=bDarkAkmFinish?.20f:bPitViper2011?.25f:(bGraphite201||bSaiga12K)?.28f:1.f;
    if(!FMath::IsNearlyEqual(Studio->DirectionalLight->Intensity,KeyLevel))Studio->SetLightBrightness(KeyLevel);
    if(StudioFill&&!FMath::IsNearlyEqual(StudioFill->Intensity,FillLevel))StudioFill->SetIntensity(FillLevel);
    if(!FMath::IsNearlyEqual(Studio->SkyLight->Intensity,SkyLevel))Studio->SetSkyBrightness(SkyLevel);
    // The XuanChi blade also uses this softbox calibration with its stock grip.
    const bool bXuanChi=StandaloneMelee&&StandaloneKey.Contains(TEXT("|ue_xuanchi_zhenyue|"));
    const float SoftboxIntensityScale=bDarkAkmFinish?.05f:(bXuanChi||bSharedSwordGrip)?.025f:bSaiga12K?.55f:1.f;
    GunsmithPreviewLighting::Update(*Capture,LightBounds,bGraphite201||bPitViper2011||bSaiga12K||bDarkAkmFinish,SoftboxIntensityScale);
    TGuardValue<float> Exposure(Capture->PostProcessSettings.AutoExposureBias,
        bDarkAkmFinish ? GunsmithPreviewLighting::DarkAkmExposure : Capture->PostProcessSettings.AutoExposureBias);
    PreviewCoverageCapture->ShowOnlyComponents=Capture->ShowOnlyComponents;
    PreviewCoverageCapture->SetWorldTransform(Capture->GetComponentTransform());
    PreviewCoverageCapture->ProjectionType=Capture->ProjectionType;
    PreviewCoverageCapture->FOVAngle=Capture->FOVAngle;
    PreviewCoverageCapture->OrthoWidth=Capture->OrthoWidth;
    PreviewCoverageCapture->bAutoCalculateOrthoPlanes=Capture->bAutoCalculateOrthoPlanes;
    PreviewCoverageCapture->bUseCustomProjectionMatrix=Capture->bUseCustomProjectionMatrix;
    PreviewCoverageCapture->CustomProjectionMatrix=Capture->CustomProjectionMatrix;
    PreviewCoverageCapture->CaptureScene();
    Capture->CaptureScene();
}
