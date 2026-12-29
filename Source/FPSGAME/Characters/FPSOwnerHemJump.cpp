#include "FPSOwnerHemJump.h"

#include "ChaosCloth/ChaosClothConfig.h"
#include "ChaosCloth/ChaosClothingSimulationInteractor.h"
#include "ClothingAsset.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/Pawn.h"
#include "HAL/IConsoleManager.h"
#include "Rendering/SkeletalMeshRenderData.h"

namespace FPSOwnerHem
{
static TAutoConsoleVariable<int32> JumpEnabled(TEXT("fps.Outfit.OwnerHemJump"),1,
    TEXT("Local view skirts only. 1: smooth vertical loading at 120 Hz, 0: original cloth and detail."),ECVF_Default);

// Chaos velocity scales are diagonal in the authored simulation space.
// Distribute the vertical reduction over those axes, including pelvis-rooted
// cloth whose up axis is not necessarily local Z.
static FVector VerticalWeights(const USkeletalMeshComponent& Part,const UClothingAssetCommon& Cloth,
    EChaosSoftsSimulationSpace Space)
{
    FVector Up=FVector::UpVector;
    if(Space!=EChaosSoftsSimulationSpace::WorldSpace)
        Up=Part.GetComponentTransform().InverseTransformVectorNoScale(Up);
    if(Space==EChaosSoftsSimulationSpace::ReferenceBoneSpace)
    {
        const auto& Bones=Part.GetComponentSpaceTransforms();
        if(!Bones.IsValidIndex(Cloth.ReferenceBoneIndex))return FVector::ZeroVector;
        Up=Bones[Cloth.ReferenceBoneIndex].InverseTransformVectorNoScale(Up);
    }
    return Up*Up;
}
}

bool FFPSOwnerHemJump::Enabled()
{
    return FPSOwnerHem::JumpEnabled.GetValueOnGameThread()!=0;
}

void FFPSOwnerHemJump::Bind(USkeletalMesh* Mesh)
{
    Panels.Reset();
    BoundMesh.Reset();
    bHaveLocation=false;
    const auto* Data=Mesh?Mesh->GetResourceForRendering():nullptr;
    if(!Data||Data->LODRenderData.IsEmpty())return;
    // The existing visible-cloth path forces LOD 0. Resolve by the actual
    // render section, not by clothing array order or by matching an item ID.
    static const FName Skirt(TEXT("RobeSkirt")),Lining(TEXT("RobeSkirtLining"));
    const auto& Materials=Mesh->GetMaterials();
    for(const auto& Section:Data->LODRenderData[0].RenderSections)
    {
        if(!Materials.IsValidIndex(Section.MaterialIndex))continue;
        const FName Slot=Materials[Section.MaterialIndex].MaterialSlotName;
        if(Slot!=Skirt&&Slot!=Lining)continue;
        const int32 Index=Section.CorrespondClothAssetIndex;
        auto* Asset=Section.ClothingData.AssetGuid.IsValid()?Mesh->GetClothingAsset(Section.ClothingData.AssetGuid):
            (Mesh->GetMeshClothingAssets().IsValidIndex(Index)?Mesh->GetMeshClothingAssets()[Index].Get():nullptr);
        auto* Cloth=Cast<UClothingAssetCommon>(Asset);
        if(!Cloth||!Cloth->GetClothConfig<UChaosClothConfig>())continue;
        if(!Panels.ContainsByPredicate([Cloth](const FPanel& P){return P.Asset.Get()==Cloth;}))
            Panels.AddDefaulted_GetRef().Asset=Cloth;
    }
    BoundMesh=Mesh;
}

void FFPSOwnerHemJump::Apply(USkeletalMeshComponent& Part,float Response)
{
    for(auto& Panel:Panels)
    {
        if(Response<=0.f&&!Panel.LastInteractor.IsValid())continue;
        const auto* Cloth=Panel.Asset.Get();
        const auto* Config=Cloth?Cloth->GetClothConfig<UChaosClothConfig>():nullptr;
        if(!Config)continue;
        auto* Simulation=Part.GetClothingSimulationInteractor(Cloth->GetFName());
        auto* Driver=Simulation?Cast<UChaosClothingInteractor>(Simulation->GetClothingInteractor(Cloth->GetFName())):nullptr;
        if(!Driver)continue;
        FVector Scale=Config->LinearVelocityScale;
        if(Response>0.f)
        {
            const FVector Weights=FPSOwnerHem::VerticalWeights(Part,*Cloth,Config->VelocityScaleSpace);
            // Preserve the relative weight of each authored fabric. The same
            // 15/35 ratio as the cuff reduces only the projected vertical drive.
            Scale-=Scale*Weights*((1.0-FFPSViewClothJump::JumpShare/FFPSViewClothJump::NormalShare)*Response);
            if(Panel.LastInteractor.Get()==Driver&&Scale.Equals(Panel.LastScale,.001))continue;
        }
        // Queue a per-instance command. Never edit a shared cloth config or
        // apply a component-wide multiplier to the separate stole simulation.
        Driver->SetVelocityScale(Scale,Config->AngularVelocityScale,Config->FictitiousAngularScale);
        Panel.LastScale=Scale;
        if(Response>0.f)Panel.LastInteractor=Driver;
        else Panel.LastInteractor.Reset();
    }
}

void FFPSOwnerHemJump::Update(USkeletalMeshComponent& Part,float Delta)
{
    if(Part.GetSkeletalMeshAsset()!=BoundMesh.Get())Bind(Part.GetSkeletalMeshAsset());
    if(Panels.IsEmpty())return;
    const auto* Pawn=Cast<APawn>(Part.GetOwner());
    if(!Enabled()||!Pawn||!Pawn->IsLocallyControlled()||!Part.IsVisible()||Part.bHiddenInGame||
        Part.IsClothingSimulationSuspended()||Delta>.15f)
    {
        Apply(Part,0.f);
        bHaveLocation=false;
        return;
    }
    if(Delta<=UE_SMALL_NUMBER)return;
    const FVector Location=Pawn->GetActorLocation();
    const FVector Travel=Location-PreviousLocation;
    PreviousLocation=Location;
    // Hidden view bodies may have their animation tick disabled entirely.
    // Never divide travel across a hidden interval by one visible frame.
    const bool Skipped=bHaveLocation&&GFrameCounter>LastFrame+1;
    LastFrame=GFrameCounter;
    if(!bHaveLocation||Skipped||Travel.SizeSquared()>250.*250.)
    {
        Jump={};
        PriorWeight=Weight=Remaining=0.f;
        bHaveLocation=true;
        Apply(Part,0.f);
        return;
    }
    const double SpeedZ=Travel.Z/Delta;
    constexpr float Dt=FFPSViewClothJump::Step;
    // Only the peak envelope controls Chaos. Once both samples are zero
    // and the new speed is below onset, no panel command is required.
    if(Weight==0.f&&PriorWeight==0.f&&FMath::Max(Jump.PeakZ,FMath::Abs(SpeedZ))<=FFPSViewClothJump::OnsetSpeed)
    {
        Remaining=FMath::Fmod(Remaining+Delta,Dt);
        return;
    }
    Remaining=FMath::Min(Remaining+Delta,12.f*Dt);
    // Catch the first impulse even above 120 FPS. Interpolate the release
    // between fixed samples, without ticking Chaos or the skeletal pose again.
    Jump.PeakZ=FMath::Max(Jump.PeakZ,FMath::Abs(SpeedZ));
    while(Remaining>=Dt)
    {
        PriorWeight=Weight;
        Weight=Jump.AdvancePeak(SpeedZ,Dt);
        Remaining-=Dt;
    }
    const float Response=FMath::Max(FFPSViewClothJump::Weight(SpeedZ),
        FMath::Lerp(PriorWeight,Weight,Remaining/Dt));
    Apply(Part,Response);
}
