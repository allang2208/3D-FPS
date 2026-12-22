#include "RevolverCaseSubsystem.h"
#include "../Building/VoxelBuildWorld.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "Components/BoxComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshSocket.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace RevolverCases
{
    // Match the existing impact tags and per-cell building material. Keep
    // soft surfaces separate instead of treating the entire landscape as rock.
    enum ESurface : int32 { Cement,Metal,Glass,Wood,Hollow,Dirt,Grass,Carpet,Mud,Sand,Water,Unknown };
    static ESurface Classify(const FString& S)
    {
        if(S.Contains(TEXT("carpet"))||S.Contains(TEXT("rug_"))||S.Contains(TEXT("fabric")))return Carpet;
        if(S.Contains(TEXT("hollow"))||S.Contains(TEXT("plywood")))return Hollow;
        if(S.Contains(TEXT("glass")))return Glass;
        if(S.Contains(TEXT("metal"))||S.Contains(TEXT("steel"))||S.Contains(TEXT("iron"))||S.Contains(TEXT("aluminium")))return Metal;
        if(S.Contains(TEXT("wood"))||S.Contains(TEXT("timber"))||S.Contains(TEXT("plank"))||S.Contains(TEXT("bark")))return Wood;
        if(S.Contains(TEXT("water"))||S.Contains(TEXT("puddle")))return Water;
        if(S.Contains(TEXT("mud"))||S.Contains(TEXT("swamp")))return Mud;
        if(S.Contains(TEXT("grass"))||S.Contains(TEXT("moss"))||S.Contains(TEXT("meadow")))return Grass;
        if(S.Contains(TEXT("stone"))||S.Contains(TEXT("rock"))||S.Contains(TEXT("concrete"))||
           S.Contains(TEXT("cement"))||S.Contains(TEXT("brick"))||S.Contains(TEXT("tile")))return Cement;
        if(S.Contains(TEXT("sand"))||S.Contains(TEXT("beach")))return Sand;
        if(S.Contains(TEXT("soil"))||S.Contains(TEXT("dirt"))||S.Contains(TEXT("earth"))||S.Contains(TEXT("terrain")))return Dirt;
        return Unknown;
    }
    static ESurface Surface(UPrimitiveComponent* Part,const FHitResult& Hit)
    {
        const auto* Actor=Part->GetOwner();
        for(const auto& Tag:Part->ComponentTags)
            if(const auto V=Classify(Tag.ToString());V!=Unknown)return V;
        if(Actor)for(const auto& Tag:Actor->Tags)
            if(const auto V=Classify(Tag.ToString());V!=Unknown)return V;
        if(const auto* Building=Cast<AVoxelBuildWorld>(Actor))
        {
            FVoxelBuildKey Key;
            if(Building->ResolveHit(Hit,Key))
                if(const auto V=Classify(Building->VolumeMaterialAt(Key.Volume,Key.Cell).ToString());V!=Unknown)return V;
        }
        if(Hit.PhysMaterial.IsValid())
            if(const auto V=Classify(Hit.PhysMaterial->GetName());V!=Unknown)return V;
        // Some Chaos contact pairs omit the face index. Refine only on the
        // component already contacted, never use a ray as an audio trigger.
        FHitResult Detail;
        if(Hit.FaceIndex==INDEX_NONE)
        {
            FCollisionQueryParams Params(SCENE_QUERY_STAT(RevolverCaseMaterial),true);
            Params.bReturnPhysicalMaterial=true;
            Params.bReturnFaceIndex=true;
            Part->LineTraceComponent(Detail,Hit.ImpactPoint+Hit.ImpactNormal*2.,
                Hit.ImpactPoint-Hit.ImpactNormal*2.,Params);
            if(Detail.PhysMaterial.IsValid())
                if(const auto V=Classify(Detail.PhysMaterial->GetName());V!=Unknown)return V;
        }
        const int32 Face=Hit.FaceIndex!=INDEX_NONE?Hit.FaceIndex:Detail.FaceIndex;
        int32 Section=INDEX_NONE;
        auto* Material=Face!=INDEX_NONE?Part->GetMaterialFromCollisionFaceIndex(Face,Section):nullptr;
        if(!Material && Part->GetNumMaterials()==1)Material=Part->GetMaterial(0);
        if(Material)
        {
            if(const auto* Physical=Material->GetPhysicalMaterial())
                if(const auto V=Classify(Physical->GetName());V!=Unknown)return V;
            if(const auto V=Classify(Material->GetName());V!=Unknown)return V;
        }
        if(const auto V=Classify(Part->GetName());V!=Unknown)return V;
        if(Actor)if(const auto V=Classify(Actor->GetName());V!=Unknown)return V;
        return Part->GetClass()->GetName().Contains(TEXT("Landscape")) ||
            (Actor && Actor->GetClass()->GetFName()==TEXT("TemperateHillsWorld"))?Dirt:Cement;
    }
}

void URevolverCaseSubsystem::Prime(bool Heavy)
{
    if(!GetWorld() || GetWorld()->GetNetMode()==NM_DedicatedServer || Audio[Heavy])return;
    TArray<FSoftObjectPath> Paths;
    for(const TCHAR* Type:RevolverCases::Surfaces)
        for(int32 I=1;I<=4;++I)Paths.Emplace(RevolverCases::Sound(Heavy,Type,I));
    Audio[Heavy]=UAssetManager::GetStreamableManager().RequestAsyncLoad(Paths);
    if(!Brass)
    {
        Brass=NewObject<UPhysicalMaterial>(this);
        Brass->Friction=.36f;Brass->Restitution=.32f;
        Brass->bOverrideRestitutionCombineMode=true;
        Brass->RestitutionCombineMode=EFrictionCombineMode::Max;
        Attenuation=NewObject<USoundAttenuation>(this);
        Attenuation->Attenuation.bAttenuate=true;
        Attenuation->Attenuation.bSpatialize=true;
        Attenuation->Attenuation.AttenuationShapeExtents=FVector(110.,0.,0.);
        Attenuation->Attenuation.FalloffDistance=1050.f;
    }
}

void URevolverCaseSubsystem::Arm(AActor* Owner,bool Heavy,int32 Live,int32 Cases,bool Discard)
{
    if(!Owner || GetWorld()->GetNetMode()==NM_DedicatedServer)return;
    Prime(Heavy);
    for(auto It=Reloads.CreateIterator();It;++It)if(!It.Key().IsValid())It.RemoveCurrent();
    const int32 Count=FMath::Clamp(Cases,0,Heavy?5:6);
    Reloads.Add(Owner,FLoad{FMath::Clamp(Live,0,Count),Count,Heavy,Discard});
    for(int32 I=Discard?0:Live;I<Count;++I)
    {
        const auto Path=RevolverCases::Geometry(Heavy,0,I,I<Live);
        if(!Geometry.Contains(Path))Geometry.Add(Path,LoadObject<UStaticMesh>(nullptr,*Path));
    }
}

void URevolverCaseSubsystem::ReleaseSingle(AActor* Owner,USkeletalMeshComponent* Rig,float Age)
{
    FLoad R;
    if(!Owner || !Rig || !Reloads.RemoveAndCopyValue(Owner,R))return;
    auto* Body=Owner->FindComponentByClass<UFPSPlayerBodyComponent>();
    for(int32 I=R.Discard?0:R.Live; I<R.Count; ++I)
    {
        auto* Prop=Geometry.FindRef(RevolverCases::Geometry(R.Heavy,0,I,I<R.Live)).Get();
        if(!Prop)continue;
        const FName Bone(*FString::Printf(TEXT("WPN_Case_%d"),I));
        if(Rig->GetBoneIndex(Bone)==INDEX_NONE)continue;
        FTransform Frame=Rig->GetSocketTransform(Bone,RTS_World);
        Frame.SetScale3D(FVector::OneVector);
        FVector Axis=Frame.GetRotation().RotateVector(FVector(-.0871535,0,.9961948)).GetSafeNormal();
        // Guarantee downward gravity-assisted tumble even if player pitches sharply during tactical partial eject
        // so spent brass always arcs visibly down-left past the gun and never flies into the 1P camera lens.
        if(Axis.Z > -.35)
        {
            Axis.Z = -.35;
            Axis = Axis.GetSafeNormal();
        }
        const FVector Velocity=Owner->GetVelocity()+Axis*FMath::FRandRange(68.f,104.f)
            +FVector(0.,0.,-24.)+FMath::VRand()*14.;
        if(Body)Body->ReportGunCartridge(0,Prop,Frame,Velocity,Age);
        if(Body && Body->IsThirdPersonViewEnabled())
        {
            FTransform World;
            if(!Body->ResolveWorldWeaponFrame(Rig,Rig,Frame,World))continue;
            const FVector Local=Frame.InverseTransformVectorNoScale(Velocity-Owner->GetVelocity());
            Drop(Owner,Prop,World,World.TransformVectorNoScale(Local)+Owner->GetVelocity(),Age);
        }
        else Drop(Owner,Prop,Frame,Velocity,Age);
    }
}

void URevolverCaseSubsystem::Drop(AActor* Owner,UStaticMesh* Mesh,FTransform Frame,FVector Velocity,float Age)
{
    UWorld* World=GetWorld();
    if(!IsValid(Owner)||!Mesh||!World||World->GetNetMode()==NM_DedicatedServer||Frame.ContainsNaN()||Velocity.ContainsNaN())return;
    const FString Label=Mesh->GetName();
    const bool Heavy=Label.Contains(TEXT("RSH12"));
    const bool Empty=Label.Contains(TEXT("_Case_"));
    Prime(Heavy);
    Drops.RemoveAll([](const FDrop& D){return !D.Shape.IsValid();});
    int32 Earliest=INDEX_NONE,Count=0;
    for(int32 I=0;I<Drops.Num();++I)if(Drops[I].Owner==Owner){if(Earliest==INDEX_NONE)Earliest=I;++Count;}
    if(Count>=48 || Drops.Num()>=192)
    {
        const int32 I=Count>=48?Earliest:0;
        if(auto* Shape=Drops[I].Shape.Get())if(auto* Old=Shape->GetOwner())Old->Destroy();
        Drops.RemoveAt(I);
    }
    // The case prop is authored directly in centimetres. Its pivot can be
    // offset from the centre and its skeletal donor carries a 100x FBX root.
    Frame.SetScale3D(FVector::OneVector);
    const auto Box=Mesh->GetBoundingBox();
    const FVector Extent=Box.GetExtent().ComponentMax(FVector(.19));
    FVector Center=Frame.TransformPosition(Box.GetCenter());
    const float Dt=FMath::Clamp(Age,0.f,.08f);
    if(Dt>.0001f)
    {
        const FVector Gravity(0,0,World->GetGravityZ());
        const FVector Step=Velocity*Dt+Gravity*(.5*Dt*Dt);
        FHitResult Hit;FCollisionQueryParams Params(SCENE_QUERY_STAT(RevolverCaseAdvance),false,Owner);
        if(!World->SweepSingleByObjectType(Hit,Center,Center+Step,Frame.GetRotation(),
            FCollisionObjectQueryParams(ECC_WorldStatic),FCollisionShape::MakeBox(Extent),Params))
        {
            Center+=Step;Frame.AddToTranslation(Step);Velocity+=Gravity*Dt;
        }
    }
    FActorSpawnParameters Spawn;
    Spawn.Owner=Owner;Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    Spawn.ObjectFlags|=RF_Transient;
    AActor* Shell=World->SpawnActor<AActor>(AActor::StaticClass(),Center,Frame.Rotator(),Spawn);
    if(!Shell)return;
    auto* Shape=NewObject<UBoxComponent>(Shell,TEXT("CaseBody"));
    Shell->SetRootComponent(Shape);
    Shape->SetBoxExtent(Extent);
    Shape->SetCollisionObjectType(ECC_PhysicsBody);
    Shape->SetCollisionResponseToAllChannels(ECR_Ignore);
    Shape->SetCollisionResponseToChannel(ECC_WorldStatic,ECR_Block);
    Shape->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
    Shape->SetGenerateOverlapEvents(false);Shape->SetCanEverAffectNavigation(false);
    Shape->BodyInstance.bUseCCD=true;
    Shape->SetEnableGravity(true);
    Shape->SetLinearDamping(.20f);Shape->SetAngularDamping(.65f);
    Shape->SetPhysMaterialOverride(Brass);
    Shape->SetNotifyRigidBodyCollision(Empty);
    if(Empty)Shape->OnComponentHit.AddDynamic(this,&URevolverCaseSubsystem::Land);
    Shape->RegisterComponent();
    Shape->SetWorldLocationAndRotation(Center,Frame.GetRotation());
    auto* Visual=NewObject<UStaticMeshComponent>(Shell,TEXT("Cartridge"));
    Visual->SetStaticMesh(Mesh);Visual->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Visual->SetCanEverAffectNavigation(false);Visual->SetGenerateOverlapEvents(false);
    Visual->SetVisibleInRayTracing(false);Visual->bReceivesDecals=false;
    Visual->bAffectDistanceFieldLighting=false;Visual->bAffectDynamicIndirectLighting=false;
    Visual->LDMaxDrawDistance=4500.f;
    Visual->SetupAttachment(Shape);Visual->RegisterComponent();Visual->SetWorldTransform(Frame);
    Visual->SetCustomPrimitiveDataFloat(0,1.f);
    Drops.Add(FDrop{Owner,Shape,Heavy,false});
    Shape->SetSimulatePhysics(true);
    Shape->SetMassOverrideInKg(NAME_None,Empty?(Heavy?.018f:.007f):(Heavy?.044f:.016f),true);
    Shape->SetPhysicsLinearVelocity(Velocity+FMath::VRand()*12.);
    Shape->SetPhysicsAngularVelocityInDegrees(FMath::VRand()*FMath::FRandRange(260.f,720.f));
    Shell->SetLifeSpan(6.f);
}

void URevolverCaseSubsystem::Land(UPrimitiveComponent* HitComponent,AActor* OtherActor,UPrimitiveComponent* OtherComponent,
    FVector NormalImpulse,const FHitResult& Hit)
{
    if(!OtherComponent || Hit.bStartPenetrating || Hit.ImpactNormal.Z<.36 ||
       OtherActor==HitComponent->GetOwner() || !GetWorld())return;
    auto* Entry=Drops.FindByPredicate([HitComponent](const FDrop& D){return D.Shape.Get()==HitComponent;});
    if(!Entry || Entry->Landed || Entry->Owner.Get()==OtherActor)return;
    Entry->Landed=true;
    // Original samples contain their own rattle. Sound only the first actual
    // landing, not every solver contact, edge roll, wall tap or sleep event.
    const double Now=GetWorld()->GetTimeSeconds();
    if(Now-WindowStart>.095){WindowStart=Now;PlayedInWindow=0;}
    if(PlayedInWindow>=4)return;
    const auto Surface=RevolverCases::Surface(OtherComponent,Hit);
    const auto Path=RevolverCases::Sound(Entry->Heavy,RevolverCases::Surfaces[Surface],FMath::RandRange(1,4));
    auto* Wave=Cast<USoundBase>(FSoftObjectPath(Path).ResolveObject());
    if(!Wave)return;
    const float Gain=PlayedInWindow==0?.56f:.29f;
    ++PlayedInWindow;
    UGameplayStatics::PlaySoundAtLocation(GetWorld(),Wave,Hit.ImpactPoint,Gain,FMath::FRandRange(.96f,1.035f),0.f,Attenuation);
}
void URevolverCaseSubsystem::Deinitialize()
{
    for(auto& Handle:Audio)Handle.Reset();
    Drops.Reset();Reloads.Reset();Geometry.Reset();
    Super::Deinitialize();
}
