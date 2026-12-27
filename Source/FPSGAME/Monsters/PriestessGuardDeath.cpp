#include "PriestessGuardLord.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Rendering/SkeletalMeshRenderData.h"

namespace PriestessDrop
{
    struct FDropKey
    {
        float X, Y, Z, QX, QY, QZ, QW;
        FTransform Pose() const
        {
            return FTransform(FQuat(QX,QY,QZ,QW).GetNormalized(),FVector(X,Y,Z));
        }
    };
#include "PriestessGuardDrop.inl"

    template<SIZE_T Count>
    FTransform At(const FDropKey (&Keys)[Count],float Index)
    {
        const float F = FMath::Clamp(Index,0.f,float(Count-1));
        const int32 I = FMath::FloorToInt(F);
        FTransform Transform = Keys[I].Pose();
        if (I+1 < int32(Count))
        {
            const FTransform Next = Keys[I+1].Pose();
            Transform.SetLocation(FMath::Lerp(Transform.GetLocation(),Next.GetLocation(),F-I));
            Transform.SetRotation(FQuat::Slerp(Transform.GetRotation(),Next.GetRotation(),F-I));
        }
        return Transform;
    }

    // The original shaft is a rigid hand_r skin section in all three LODs.
    // Hide only that material. Do not hide the hand bone or the gauntlet.
    bool HideHeldWeapon(USkeletalMeshComponent* Body)
    {
        const int32 Slot = Body->GetMaterialIndex(TEXT("PG_Halberd"));
        const FSkeletalMeshRenderData* Data = Body->GetSkeletalMeshRenderData();
        if (!Data || Slot==INDEX_NONE) return false;
        bool Found=false;
        for (int32 L=0; L<Data->LODRenderData.Num(); ++L)
        {
            const auto& Sections=Data->LODRenderData[L].RenderSections;
            for (int32 S=0; S<Sections.Num(); ++S)
            {
                if (Sections[S].MaterialIndex!=Slot) continue;
                Body->ShowMaterialSection(Slot,S,false,L);
                Found=true;
            }
        }
        return Found;
    }
}

void APriestessGuardLord::UpdateDeathProp()
{
    using namespace PriestessDrop;
    if (GetNetMode()==NM_DedicatedServer || !DropMesh || !GetMesh()->GetSkeletalMeshAsset()) return;
    const bool Prone=Action.bReactionBridge;
    const float Frame=MotionClock.Time*60.f-(Prone?DeathDownRelease:DeathRelease);
    if (Frame<0.f && !DroppedHalberd) return;
    const auto PoseAt=[Prone](float F)
    {
        return Prone?At(DeathDownKeys,F):At(DeathKeys,F);
    };
    if (!DroppedHalberd)
    {
        if (!HideHeldWeapon(GetMesh())) return;
        auto* Prop=NewObject<UStaticMeshComponent>(this,NAME_None,RF_Transient);
        DroppedHalberd=Prop;
        Prop->SetupAttachment(GetMesh());
        Prop->SetMobility(EComponentMobility::Movable);
        Prop->SetStaticMesh(DropMesh);
        Prop->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Prop->SetGenerateOverlapEvents(false);
        Prop->SetCanEverAffectNavigation(false);
        Prop->SetVisibleInRayTracing(false);
        Prop->bAffectDistanceFieldLighting=false;
        Prop->bReceivesDecals=false;
        Prop->SetCullDistance(9500.f);
        Prop->SetComponentTickEnabled(false);
        // Fit the baked plane to static support at rest. The prop is visual
        // only, with no pickup, physics replication, hit query or loot spawn.
        const FTransform MeshFrame=GetMesh()->GetComponentTransform();
        const FTransform End=PoseAt(145.f);
        DropPivot=End.TransformPosition(FVector(0,0,42));
        DropPivot.Z=0.;
        const FVector Ground=MeshFrame.TransformPosition(DropPivot);
        FHitResult Floor;
        FCollisionQueryParams Params(SCENE_QUERY_STAT(PriestessGuardWeaponFloor),false,this);
        FCollisionObjectQueryParams Objects(ECC_WorldStatic);
        Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
        if (GetWorld()->LineTraceSingleByObjectType(Floor,Ground+FVector(0,0,48),Ground-FVector(0,0,95),Objects,Params)
            && !Floor.bStartPenetrating && Floor.ImpactNormal.Z>.68f)
        {
            DropShift=MeshFrame.InverseTransformPosition(Floor.ImpactPoint)-DropPivot;
            DropTilt=FQuat::FindBetweenNormals(FVector::UpVector,MeshFrame.InverseTransformVectorNoScale(Floor.ImpactNormal).GetSafeNormal());
        }
    }
    FTransform Pose=PoseAt(Frame);
    const float Fit=FMath::SmoothStep(0.f,Prone?7.f:18.f,Frame);
    const FQuat Angle=FQuat::Slerp(FQuat::Identity,DropTilt,Fit);
    Pose.SetTranslation(DropPivot+Angle.RotateVector(Pose.GetLocation()-DropPivot)+DropShift*Fit);
    Pose.SetRotation((Angle*Pose.GetRotation()).GetNormalized());
    DroppedHalberd->SetRelativeTransform(Pose);
    if (!DroppedHalberd->IsRegistered()) DroppedHalberd->RegisterComponent();
}
