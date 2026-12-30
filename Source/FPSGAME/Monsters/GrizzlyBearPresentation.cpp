#include "GrizzlyBearMonster.h"
#include "QuadrupedAnimationTemplate.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Camera/PlayerCameraManager.h"
#include "Kismet/GameplayStatics.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundAttenuation.h"
#if WITH_EDITOR
#include "AssetRegistry/AssetRegistryModule.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "UObject/Package.h"
#endif

namespace GrizzlyAssets
{
    constexpr TCHAR MeshPath[]=TEXT("/Game/Monsters/Wildlife/GrizzlyBear/R7/SK_GrizzlyCombat.SK_GrizzlyCombat");
    constexpr TCHAR Actions[]=TEXT("/Game/Monsters/Wildlife/GrizzlyBear/R6/Claws/DA_WL_GrizzlyBear_AnimationSet.DA_WL_GrizzlyBear_AnimationSet");
    constexpr TCHAR Smoke[]=TEXT("/Game/WorldGeneration/TemperateHills/HighVillageDefense/SiegeEngines/FX/NS_TrebuchetStoneImpact.NS_TrebuchetStoneImpact");
    constexpr TCHAR Stone[]=TEXT("/Game/WorldGeneration/TemperateHills/OreRocks/SM_LS_Rock_00A_Stone.SM_LS_Rock_00A_Stone");
    static const TCHAR* const Names[]={TEXT("Left"),TEXT("Right"),TEXT("Roar"),TEXT("Slam"),TEXT("Growl"),
        TEXT("Sweep"),TEXT("Charge"),TEXT("Leap"),TEXT("Land"),TEXT("Step"),TEXT("Breath"),TEXT("Pain"),
        TEXT("PainHeavy"),TEXT("Dazed"),TEXT("Fall"),TEXT("Rise"),TEXT("Death")};
    static FString Path(const TCHAR* Tag)
    {
        return FString::Printf(TEXT("/Game/Monsters/Wildlife/GrizzlyBear/R7/Audio/S_Grizzly_%s.S_Grizzly_%s"),Tag,Tag);
    }
    static FTransform Reference(const USkeletalMesh* Asset,FName Name)
    {
        const auto& Skel=Asset->GetRefSkeleton();
        FTransform Result=FTransform::Identity;
        for(int32 I=Skel.FindBoneIndex(Name);I!=INDEX_NONE;I=Skel.GetParentIndex(I))
            Result=Result*Skel.GetRefBonePose()[I];
        return Result;
    }
}

void AGrizzlyBearMonster::GatherAssetPaths(TArray<FSoftObjectPath>& Out,bool bVisuals)
{
    Out.AddUnique(FSoftObjectPath(GrizzlyAssets::MeshPath));
    Out.AddUnique(FSoftObjectPath(GrizzlyAssets::Actions));
    if(!bVisuals)return;
    Out.AddUnique(FSoftObjectPath(GrizzlyAssets::Smoke));
    Out.AddUnique(FSoftObjectPath(GrizzlyAssets::Stone));
    for(const TCHAR* Tag:GrizzlyAssets::Names)Out.AddUnique(FSoftObjectPath(GrizzlyAssets::Path(Tag)));
}

void AGrizzlyBearMonster::LoadPresentation()
{
    // The spawn preloader resolves the paths; direct placement resolves once
    // on creation, never in the attack, footstep or replication callbacks.
    Motions=LoadObject<UQuadrupedAnimationSet>(nullptr,GrizzlyAssets::Actions);
    auto* Model=LoadObject<USkeletalMesh>(nullptr,GrizzlyAssets::MeshPath);
    if(!Model && Motions)Model=Motions->ReferenceMesh;
    if(Model)
    {
        const FVector Forward=GrizzlyAssets::Reference(Model,TEXT("head")).GetLocation()
            -GrizzlyAssets::Reference(Model,TEXT("hips")).GetLocation();
        GetMesh()->SetRelativeRotation(FRotator(0,-Forward.Rotation().Yaw,0));
        GetMesh()->SetSkeletalMesh(Model);
        GetMesh()->SetAnimInstanceClass(UQuadrupedTemplateAnimInstance::StaticClass());
        CacheInitialMeshOffset(GetMesh()->GetRelativeLocation(),GetMesh()->GetRelativeRotation());
    }
    if(GetNetMode()==NM_DedicatedServer)return;
    Dust=LoadObject<UNiagaraSystem>(nullptr,GrizzlyAssets::Smoke);
    if(UStaticMesh* StoneMesh=LoadObject<UStaticMesh>(nullptr,GrizzlyAssets::Stone))
    {
        Stones=NewObject<UInstancedStaticMeshComponent>(this,TEXT("GrizzlyStoneChips"));
        Stones->SetMobility(EComponentMobility::Movable);
        Stones->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Stones->SetCanEverAffectNavigation(false);
        Stones->SetCastShadow(false);
        Stones->SetVisibleInRayTracing(false);
        Stones->bAffectDistanceFieldLighting=false;
        Stones->bAffectDynamicIndirectLighting=false;
        Stones->SetReceivesDecals(false);
        Stones->SetStaticMesh(StoneMesh);
        // The same rock is also a large landscape prop. Render only its
        // small fallback for the centimetre-scale fragments on this component.
        if(StoneMesh->GetNumLODs()>=4)
        {
            Stones->bDisallowNanite=true;
            Stones->SetForcedLodModel(4);
        }
        RockSize=FMath::Max(1.f,StoneMesh->GetBounds().BoxExtent.GetMax());
    }
    Falloff=NewObject<USoundAttenuation>(this);
    auto& Att=Falloff->Attenuation;
    Att.bAttenuate=true;
    Att.bSpatialize=true;
    Att.AttenuationShape=EAttenuationShape::Sphere;
    Att.AttenuationShapeExtents=FVector(275,0,0);
    Att.FalloffDistance=2650.f;
    for(const TCHAR* Tag:GrizzlyAssets::Names)
        if(auto* Sound=LoadObject<USoundBase>(nullptr,*GrizzlyAssets::Path(Tag)))Sounds.Add(FName(Tag),Sound);
}

void AGrizzlyBearMonster::PlayCue(FName Cue,FVector At)
{
    const auto* Entry=Sounds.Find(Cue);
    if(!Entry || !Entry->Get())return;
    const bool bQuiet=Cue==TEXT("Breath") || Cue==TEXT("Step");
    const auto* PC=GetWorld()->GetFirstPlayerController();
    if(PC && PC->PlayerCameraManager && FVector::DistSquared(PC->PlayerCameraManager->GetCameraLocation(),At)>
       FMath::Square(bQuiet?1650.f:3200.f))return;
    UGameplayStatics::PlaySoundAtLocation(this,Entry->Get(),At,FRotator::ZeroRotator,
        bQuiet?.52f:.92f,FMath::FRandRange(.957f,1.032f),0.f,Falloff);
}

void AGrizzlyBearMonster::MulticastBeat_Implementation(FName Cue,FVector_NetQuantize Point,
    FVector_NetQuantizeNormal Normal,float Radius)
{
    if(GetNetMode()==NM_DedicatedServer)return;
    PlayCue(Cue,Point);
    if(Radius<=0.f)return;
    if(const auto* PC=GetWorld()->GetFirstPlayerController();PC && PC->PlayerCameraManager &&
       FVector::DistSquared(PC->PlayerCameraManager->GetCameraLocation(),Point)>FMath::Square(5400.f))return;
    RockFrame=FRotationMatrix::MakeFromZ(Normal).ToQuat();
    RockOrigin=FVector(Point)+FVector(Normal)*3.f;
    const bool bLeap=Cue==TEXT("Land");
    const float Scale=(bLeap?.85f:.56f)*1.45f;
    if(Dust)
    {
        if(auto* FX=UNiagaraFunctionLibrary::SpawnSystemAtLocation(GetWorld(),Dust,RockOrigin,RockFrame.Rotator(),
            FVector(Scale),true,false,ENCPoolMethod::AutoRelease))
        {
            FX->SetVariableFloat(TEXT("User.Radius"),Radius/Scale);
            FX->SetVariableFloat(TEXT("User.Seed"),float(Clock.Serial%983));
            FX->Activate(true);
        }
    }
    if(!Stones)return;
    // Distant bears never need a scene proxy for these transient particles.
    if(!Stones->IsRegistered())
    {
        Stones->RegisterComponent();
        Stones->SetWorldTransform(FTransform::Identity);
    }
    RockAge=0;
    Stones->ClearInstances();
    for(int32 I=0;I<(bLeap?16:10);++I)Stones->AddInstance(FTransform(RockFrame,RockOrigin,FVector(.001)));
    UpdateStones(0);
}

void AGrizzlyBearMonster::UpdateStones(float Dt)
{
    if(!Stones)return;
    RockAge+=Dt;
    if(RockAge>=1.1f){Stones->ClearInstances();return;}
    const int32 Count=Stones->GetInstanceCount();
    const float Power=Count>10?1.18f:.91f;
    FRandomStream R(7919+Count);
    for(int32 I=0;I<Count;++I)
    {
        const float Angle=I*2.399963f+R.FRandRange(-.16f,.16f);
        const float Speed=Power*R.FRandRange(130.f,315.f);
        const float Up=Power*R.FRandRange(176.f,425.f);
        const float T=FMath::Max(0.f,RockAge-R.FRandRange(0.f,.047f));
        const float End=2.f*Up/980.f;
        const float C=FMath::Min(T,End);
        const float D=Speed*C+R.FRandRange(4.f,23.f);
        const FVector Offset(D*FMath::Cos(Angle),D*FMath::Sin(Angle),C*(Up-490.f*C));
        const FQuat Spin=RockFrame*FRotator(C*595.f,I*67.f+C*395.f,C*250.f).Quaternion();
        const float S=R.FRandRange(3.8f,11.f)*Power/RockSize*FMath::Clamp((End+.13f-T)*8.f,0.f,1.f);
        const FVector Size(S,S*.77f,S*.64f);
        const FVector Center=RockOrigin+RockFrame.RotateVector(Offset)-Spin.RotateVector(Size*Stones->GetStaticMesh()->GetBounds().Origin);
        Stones->UpdateInstanceTransform(I,FTransform(Spin,Center,Size),true,I==Count-1,true);
    }
}

bool AGrizzlyBearMonster::PrepareGrizzlyPhysics(USkeletalMesh* InMesh)
{
#if WITH_EDITOR
    if(!InMesh || InMesh->GetName()!=TEXT("SK_GrizzlyCombat"))return false;
    UPackage* Package=CreatePackage(TEXT("/Game/Monsters/Wildlife/GrizzlyBear/R7/PHYS_Grizzly"));
    if(!Package || FindObject<UPhysicsAsset>(Package,TEXT("PHYS_Grizzly")))return false;
    auto* Physics=NewObject<UPhysicsAsset>(Package,TEXT("PHYS_Grizzly"),RF_Public|RF_Standalone|RF_Transactional);
    // Kinematic query bodies, independent of the locomotion hull. Bind offsets
    // follow actual bone coordinates, including the axes produced by FBX.
    auto Add=[InMesh,Physics](FName Bone,FName To,float Radius)
    {
        if(InMesh->GetRefSkeleton().FindBoneIndex(Bone)==INDEX_NONE)return;
        USkeletalBodySetup* Body=NewObject<USkeletalBodySetup>(Physics,NAME_None,RF_Transactional);
        Body->BoneName=Bone;
        Body->bConsiderForBounds=true;
        Body->PhysicsType=PhysType_Kinematic;
        Body->CollisionTraceFlag=CTF_UseSimpleAsComplex;
        const auto From=GrizzlyAssets::Reference(InMesh,Bone);
        if(!To.IsNone() && InMesh->GetRefSkeleton().FindBoneIndex(To)!=INDEX_NONE)
        {
            const FVector Delta=From.InverseTransformPosition(GrizzlyAssets::Reference(InMesh,To).GetLocation());
            FKSphylElem Shape;
            Shape.Center=Delta*.5;
            Shape.Rotation=FRotationMatrix::MakeFromZ(Delta).Rotator();
            Shape.Radius=Radius;
            Shape.Length=FMath::Max(1.f,float(Delta.Size())-Radius*.65f);
            Body->AggGeom.SphylElems.Add(Shape);
        }
        else
        {
            FKSphereElem Shape;
            Shape.Radius=Radius;
            Body->AggGeom.SphereElems.Add(Shape);
        }
        Body->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
        Body->DefaultInstance.SetResponseToChannel(ECC_Pawn,ECR_Ignore);
        Body->DefaultInstance.SetResponseToChannel(ECC_Visibility,ECR_Block);
        Body->DefaultInstance.SetCollisionEnabled(ECollisionEnabled::QueryOnly);
        Body->InvalidatePhysicsData();
        Body->CreatePhysicsMeshes();
        Physics->SkeletalBodySetups.Add(Body);
    };
    Add(TEXT("hips"),TEXT("chest"),39.f);
    Add(TEXT("chest"),TEXT("neck_01"),36.f);
    Add(TEXT("neck_01"),TEXT("neck1"),24.f);
    Add(TEXT("head"),TEXT("head_03"),22.f);
    for(const TCHAR* Side:{TEXT("_L"),TEXT("_R")})
    {
        auto Bone=[Side](const TCHAR* Base){return FName(*(FString(Base)+Side));};
        Add(Bone(TEXT("clavicle")),Bone(TEXT("frontLwr")),17.f);
        Add(Bone(TEXT("frontLwr")),Bone(TEXT("frontHorselink")),13.f);
        Add(Bone(TEXT("frontHorselink")),Bone(TEXT("frontToe")),12.f);
        Add(Bone(TEXT("rearUpr")),Bone(TEXT("rearLwr")),20.f);
        const FName Ankle=FCString::Strcmp(Side,TEXT("_L"))==0?FName(TEXT("rearHorselink_L")):FName(TEXT("rearLeg_R_03"));
        Add(Bone(TEXT("rearLwr")),Ankle,15.f);
        Add(Ankle,Bone(TEXT("rearToe")),12.f);
    }
    Physics->UpdateBodySetupIndexMap();
    Physics->UpdateBoundsBodiesArray();
    FAssetRegistryModule::AssetCreated(Physics);
    Physics->PostEditChange();
    Physics->MarkPackageDirty();
    InMesh->Modify();
    InMesh->SetPhysicsAsset(Physics);
    InMesh->MarkPackageDirty();
    return Physics->SkeletalBodySetups.Num()>=15;
#else
    return false;
#endif
}
