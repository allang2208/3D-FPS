#include "FPSFurnitureRestComponent.h"
#include "HorseRiderComponent.h"
#include "../PostProcessShaderGuardSubsystem.h"
#include "../FPSGAMECharacter.h"
#include "../FPSGAMEPlayerController.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Characters/FPSPlayerBodyAnimInstance.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../UI/ColdSteelWorldInteraction.h"
#include "../WorldGeneration/LumberMillTimberWagon.h"
#include "Components/StaticMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/CapsuleComponent.h"
#include "Camera/CameraComponent.h"
#include "Camera/CameraTypes.h"
#include "Animation/AnimSequence.h"
#include "Engine/StaticMesh.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Materials/MaterialInterface.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerState.h"
#include "Net/UnrealNetwork.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"
#include "Dom/JsonObject.h"

DEFINE_LOG_CATEGORY_STATIC(LogFurnitureRest,Log,All);

namespace FurnitureRest
{
constexpr float MovingAlignDurationSec=0.38f;
constexpr float MovingEnterTrimStartSec=1.25f;
constexpr float MovingExitDurationSec=0.55f;
constexpr float MovingExitClipSpanSec=1.15f;

bool IsCanopy(FName Kind)
{
    static const FName Seat(TEXT("CanopySeat")),Bed(TEXT("CanopyBed"));
    return Kind==Seat||Kind==Bed;
}

struct FSlot { FVector Seat,Focus; float Yaw=90.f; FName Kind; FString Label; bool bMirror=false; };
struct FProfile
{
    FString Caption;
    TArray<FSlot> Slots;
    FVector Scale=FVector::OneVector;
    TArray<FName> FittedComponentTags;
    bool bAutoSelectFreeSlot=false, bBackless=false, bEitherBedSide=false;
    bool bSitFromEitherEdge=false;
    FName RequiredPool;
    FBox FocusBox=FBox(ForceInit);
    float NetSanityGain=0.f, CoverLiftCm=0.f;
};
struct FClip { float Duration=1.f; TArray<FVector> Eyes; TArray<float> Pitches,Yaws; };
struct FType { float SurfaceHeight=0.f,EntryYaw=0.f; FVector EntryOffset=FVector::ZeroVector; bool bLying=false; };
FVector EntryOffset(const FType& Type,bool bMirror)
{FVector V=Type.EntryOffset;if(bMirror)V.Y=-V.Y;return V;}
float EntryYaw(const FType& Type,bool bMirror){return bMirror?-Type.EntryYaw:Type.EntryYaw;}
struct FLibrary
{
    TMap<FString,FProfile> Profiles;
    TMap<FName,FClip> Clips;
    TMap<FName,FType> Types;
    TArray<TWeakObjectPtr<UFPSFurnitureRestComponent>> Occupants;
    FLibrary()
    {
        Load(TEXT("furniture_rest.json"));
        Load(TEXT("apartment_furniture_rest.json"));
        Load(TEXT("village_furniture_rest.json"));
        Load(TEXT("hedgemaze_furniture_rest.json"));
    }
    void Load(const TCHAR* File)
    {
        FString Text;TSharedPtr<FJsonObject> Json;
        if(!FFileHelper::LoadFileToString(Text,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData")/File))||
            !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Json)||!Json)return;
        if(!Json->HasTypedField<EJson::Object>(TEXT("types")))return;
        const auto Vec=[](const TArray<TSharedPtr<FJsonValue>>& A){return FVector(A[0]->AsNumber(),A[1]->AsNumber(),A[2]->AsNumber());};
        for(const auto& Pair:Json->GetObjectField(TEXT("types"))->Values)
        {
            const auto O=Pair.Value->AsObject();FType T;T.SurfaceHeight=O->GetNumberField(TEXT("surface_height"));
            T.EntryYaw=O->GetNumberField(TEXT("entry_yaw"));T.bLying=O->GetBoolField(TEXT("lying"));
            const FVector V=Vec(O->GetArrayField(TEXT("entry_offset")));T.EntryOffset=FVector(V.Y,-V.X,V.Z);
            Types.Add(FName(*Pair.Key),T);
        }
        for(const auto& Value:Json->GetArrayField(TEXT("furniture")))
        {
            const auto O=Value->AsObject();FProfile P;P.Caption=O->GetStringField(TEXT("caption"));
            if(O->HasTypedField<EJson::Array>(TEXT("scale")))P.Scale=Vec(O->GetArrayField(TEXT("scale")));
            O->TryGetBoolField(TEXT("auto_select_free_slot"),P.bAutoSelectFreeSlot);
            O->TryGetBoolField(TEXT("backless"),P.bBackless);
            O->TryGetBoolField(TEXT("either_bed_side"),P.bEitherBedSide);
            O->TryGetBoolField(TEXT("sit_from_either_edge"),P.bSitFromEitherEdge);
            FString Pool;
            if(O->TryGetStringField(TEXT("instance_pool"),Pool) && !Pool.IsEmpty())
            {
                P.RequiredPool=FName(*Pool);
                double Setting=0.;
                if(O->TryGetNumberField(TEXT("net_sanity_per_second"),Setting)&&FMath::IsFinite(Setting)&&Setting>0.)
                    P.NetSanityGain=float(Setting);
                if(O->TryGetNumberField(TEXT("cover_lift_cm"),Setting)&&FMath::IsFinite(Setting))
                    P.CoverLiftCm=float(FMath::Clamp(Setting,0.,22.));
                const TArray<TSharedPtr<FJsonValue>> *Lo=nullptr,*Hi=nullptr;
                if(O->TryGetArrayField(TEXT("focus_min"),Lo)&&O->TryGetArrayField(TEXT("focus_max"),Hi)
                    &&Lo->Num()==3&&Hi->Num()==3)
                    P.FocusBox=FBox(Vec(*Lo),Vec(*Hi));
            }
            const TArray<TSharedPtr<FJsonValue>>* Tags=nullptr;
            if(O->TryGetArrayField(TEXT("fitted_component_tags"),Tags))
                for(const auto& Tag:*Tags)P.FittedComponentTags.Add(FName(*Tag->AsString()));
            for(const auto& V:O->GetArrayField(TEXT("slots")))
            {
                const auto S=V->AsObject();FSlot Slot;Slot.Seat=Vec(S->GetArrayField(TEXT("seat")));Slot.Focus=Slot.Seat;
                if(S->HasTypedField<EJson::Array>(TEXT("focus")))Slot.Focus=Vec(S->GetArrayField(TEXT("focus")));
                Slot.Yaw=S->GetNumberField(TEXT("yaw"));Slot.Kind=FName(*S->GetStringField(TEXT("kind")));
                S->TryGetBoolField(TEXT("mirror"),Slot.bMirror);S->TryGetStringField(TEXT("label"),Slot.Label);P.Slots.Add(MoveTemp(Slot));
            }
            Profiles.Add(O->GetStringField(TEXT("mesh")),MoveTemp(P));
        }
        for(const auto& Pair:Json->GetObjectField(TEXT("clips"))->Values)
        {
            const auto O=Pair.Value->AsObject();FClip C;C.Duration=O->GetNumberField(TEXT("duration"));
            for(const auto& V:O->GetArrayField(TEXT("camera")))
            {const auto& A=V->AsArray();C.Eyes.Add(Vec(A));C.Pitches.Add(A[3]->AsNumber());C.Yaws.Add(A.Num()>4?A[4]->AsNumber():0.f);}
            Clips.Add(FName(*Pair.Key),MoveTemp(C));
        }
    }
};
FLibrary& Library(UWorld* World)
{
    // A new play world must read the newly published timing and entry anchors.
    // Keep file reads out of focus/camera ticks and do not change an active rest.
    static TMap<TWeakObjectPtr<UWorld>,TSharedPtr<FLibrary>> Libraries;
    const TWeakObjectPtr<UWorld> Key(World);
    if(const auto* Found=Libraries.Find(Key))return **Found;
    for(auto It=Libraries.CreateIterator();It;++It)if(!It.Key().IsValid())It.RemoveCurrent();
    const auto Data=MakeShared<FLibrary>();Libraries.Add(Key,Data);return *Data;
}
float Ease(float T){T=FMath::Clamp(T,0.f,1.f);return T*T*(3.f-2.f*T);}
FName ClipKey(FName Kind,const TCHAR* Phase){return FName(FString::Printf(TEXT("Rest.%s.%s"),*Kind.ToString(),Phase));}
float Duration(UWorld* World,FName Kind,const TCHAR* Phase)
{const auto* C=Library(World).Clips.Find(ClipKey(Kind,Phase));return C?C->Duration:1.f;}
}

UFPSFurnitureRestComponent::UFPSFurnitureRestComponent()
{
    PrimaryComponentTick.bCanEverTick=true;PrimaryComponentTick.TickGroup=TG_PrePhysics;
    PrimaryComponentTick.bStartWithTickEnabled=false;SetIsReplicatedByDefault(true);
}
void UFPSFurnitureRestComponent::BeginPlay()
{
    Super::BeginPlay();Character=Cast<AFPSGAMECharacter>(GetOwner());
    (void)FurnitureRest::Library(GetWorld());
    if(Character.IsValid())Character->GetCharacterMovement()->AddTickPrerequisiteComponent(this);
    // Initial replicated state can arrive before this component's BeginPlay.
    if(IsResting())ApplyState();
    if(Character.IsValid()&&Character->IsLocallyControlled())
        OutlineLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(
            FSoftObjectPath(TEXT("/Game/Dungeons/StaffLiving20261002/ScenePolishV4/Materials/M_Staff_ContainerOutline_V4.M_Staff_ContainerOutline_V4")),
            FStreamableDelegate::CreateUObject(this,&ThisClass::OutlineLoaded));
}
void UFPSFurnitureRestComponent::OutlineLoaded()
{
    OutlineMaterial=Cast<UMaterialInterface>(FSoftObjectPath(TEXT("/Game/Dungeons/StaffLiving20261002/ScenePolishV4/Materials/M_Staff_ContainerOutline_V4.M_Staff_ContainerOutline_V4")).ResolveObject());
    if(OutlineMaterial&&Character.IsValid()&&Character->FirstPersonCamera)
        UFPSPostProcessShaderGuardSubsystem::SetCameraBlendable(GetWorld(),Character->FirstPersonCamera,OutlineMaterial,1.f);
}
bool UFPSFurnitureRestComponent::IsResting(const AActor* Actor)
{const auto* Rest=Actor?Actor->FindComponentByClass<UFPSFurnitureRestComponent>():nullptr;return Rest&&Rest->IsResting();}
bool UFPSFurnitureRestComponent::HasSeatedPlayerOnActor(const UWorld* World,const AActor* MountActor)
{
    if(!World||!IsValid(MountActor))return false;
    if(const AGameStateBase* GS=World->GetGameState())
    {
        for(const APlayerState* PS:GS->PlayerArray)
        {
            const APawn* P=PS?PS->GetPawn():nullptr;
            const auto* Rest=P?P->FindComponentByClass<UFPSFurnitureRestComponent>():nullptr;
            if(Rest&&Rest->IsMovingSeat()&&IsValid(Rest->State.MountComponent)&&Rest->State.MountComponent->GetOwner()==MountActor)
                return true;
        }
    }
    return false;
}
bool UFPSFurnitureRestComponent::IsRestingInBed() const
{
    if(State.Phase!=3)return false;
    const auto* Type=FurnitureRest::Library(GetWorld()).Types.Find(State.Kind);
    return Type&&Type->bLying;
}
float UFPSFurnitureRestComponent::SanityLossRate(float AmbientLoss,float DefaultBedGain,float StepSeconds) const
{
    if(!IsResting())return AmbientLoss;
    if(ActiveNetSanityGain<=0.f || State.bMovingSeat)
        return AmbientLoss-(IsRestingInBed()?DefaultBedGain:0.f);
    if(!ActiveMesh.IsValid() || !ActiveMesh->IsRegistered() || StepSeconds<=0.f ||
        (State.Phase!=3 && State.Phase!=4))return AmbientLoss;
    // A survival tick can straddle either end of the settled pose. Pay only its idle portion.
    const float Elapsed=FMath::Clamp(Clock()-State.Started,0.f,StepSeconds);
    const float IdleSeconds=State.Phase==3?Elapsed:FMath::Min(LastIdleDuration,StepSeconds-Elapsed);
    return FMath::Lerp(AmbientLoss,-ActiveNetSanityGain,IdleSeconds/StepSeconds);
}
void UFPSFurnitureRestComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{Super::GetLifetimeReplicatedProps(OutLifetimeProps);DOREPLIFETIME(UFPSFurnitureRestComponent,State);}
float UFPSFurnitureRestComponent::Clock() const
{const auto* GS=GetWorld()->GetGameState();return GS?GS->GetServerWorldTimeSeconds():GetWorld()->GetTimeSeconds();}
float UFPSFurnitureRestComponent::PhaseDuration() const
{
    if(State.bMovingSeat)
    {
        if(State.Phase==1)return FurnitureRest::MovingAlignDurationSec;
        if(State.Phase==2)return FMath::Max(0.25f,FurnitureRest::Duration(GetWorld(),State.Kind,TEXT("Enter"))-FurnitureRest::MovingEnterTrimStartSec);
        if(State.Phase==4)return FurnitureRest::MovingExitDurationSec;
        return FurnitureRest::Duration(GetWorld(),State.Kind,TEXT("Idle"));
    }
    if(State.Phase==1)return .6f;
    return FurnitureRest::Duration(GetWorld(),State.Kind,State.Phase==4?TEXT("Exit"):State.Phase==3?TEXT("Idle"):TEXT("Enter"));
}
FTransform UFPSFurnitureRestComponent::LiveSeatRoot() const
{
    if(State.bMovingSeat&&IsValid(State.MountComponent))
    {
        return State.Root*State.MountComponent->GetComponentTransform();
    }
    return State.Root;
}
void UFPSFurnitureRestComponent::SyncMountTickPrerequisite()
{
    AActor* DesiredOwner=(IsResting()&&State.bMovingSeat&&IsValid(State.MountComponent))
        ? State.MountComponent->GetOwner() : nullptr;
    if(ActiveMountOwner.Get()!=DesiredOwner)
    {
        if(AActor* Prev=ActiveMountOwner.Get())
        {
            RemoveTickPrerequisiteActor(Prev);
        }
        ActiveMountOwner=DesiredOwner;
        if(DesiredOwner)
        {
            AddTickPrerequisiteActor(DesiredOwner);
        }
    }
    const bool bWantMeshPrereq=(DesiredOwner!=nullptr);
    if(bWantMeshPrereq!=bActiveMeshPrereq)
    {
        if(Character.IsValid()&&Character->GetMesh())
        {
            if(bWantMeshPrereq)Character->GetMesh()->AddTickPrerequisiteComponent(this);
            else Character->GetMesh()->RemoveTickPrerequisiteComponent(this);
        }
        bActiveMeshPrereq=bWantMeshPrereq;
    }
    USkeletalMeshComponent* DesiredBodyMesh=nullptr;
    if(bWantMeshPrereq&&Character.IsValid())
    {
        if(auto* Body=Character->FindComponentByClass<UFPSPlayerBodyComponent>())
            DesiredBodyMesh=Body->GetBodyMesh();
    }
    if(ActiveTickBodyMesh.Get()!=DesiredBodyMesh)
    {
        if(USkeletalMeshComponent* PrevBody=ActiveTickBodyMesh.Get())
        {
            PrevBody->RemoveTickPrerequisiteComponent(this);
        }
        ActiveTickBodyMesh=DesiredBodyMesh;
        if(DesiredBodyMesh)
        {
            DesiredBodyMesh->AddTickPrerequisiteComponent(this);
        }
    }
}
bool UFPSFurnitureRestComponent::ResolveMovingWagonSeat(
    const FHitResult& Hit,FTransform& Transform,int32& Slot,FName& Kind,FVector& Seat,float& Yaw,bool& bOccupied,
    FString* OutCaption,FString* OutSlotLabel,FVector* OutLocalSeat,float* OutLocalYaw) const
{
    const UPrimitiveComponent* Comp=Hit.GetComponent();
    if(!Comp||!Comp->ComponentHasTag(TEXT("Wagon.PlayerSeat")))return false;
    const AActor* Wagon=Comp->GetOwner();
    if(!IsValid(Wagon))return false;
    Transform=Wagon->GetActorTransform();
    if(FVector::DotProduct(Transform.GetUnitAxis(EAxis::Z),FVector::UpVector)<0.85f)return false;

    // Extended rear oiled-oak tailboard bench (top Z=97.0 cm, footrest Z=48.5 cm = exact Bench 48.5 cm delta, Yaw=180 deg rearward!).
    struct FWagonSlotDef { FVector Seat; FVector Focus; float Yaw; const TCHAR* Label; };
    static const FWagonSlotDef Slots[2]={
        {FVector(-169.0,-28.0,97.0),FVector(-172.0,-28.0,100.0),180.f,TEXT("车尾左座")},
        {FVector(-169.0, 28.0,97.0),FVector(-172.0, 28.0,100.0),180.f,TEXT("车尾右座")},
    };

    bool Occupied[2]={false,false};
    bool bIsTimberWagon = false;
    if (const auto* TimberWagon = Cast<ALumberMillTimberWagon>(Wagon))
    {
        bIsTimberWagon = true;
        if (IsValid(TimberWagon->GetRearPassengerWorker()) || TimberWagon->IsRearSeatReservedForHunter())
        {
            // Rear right slot (Y=+28) is occupied/reserved for the commuting Hilltop Hunter NPC -> player seamlessly takes left slot (Y=-28)!
            Occupied[1] = true;
        }
    }
    const bool bAuthority=GetOwner()->HasAuthority();
    auto RecordWagonOccupant=[&](const UFPSFurnitureRestComponent* Other)
    {
        if(!Other||Other==this||!Other->IsResting()||!Other->State.bMovingSeat)return;
        if(Other->State.MountComponent!=Comp)return;
        if(Other->State.SlotIndex>=0&&Other->State.SlotIndex<2)Occupied[Other->State.SlotIndex]=true;
    };
    if(bAuthority)
    {
        for(const auto& Occupant:FurnitureRest::Library(GetWorld()).Occupants)
            RecordWagonOccupant(Occupant.Get());
    }
    else if(const auto* GameState=GetWorld()->GetGameState())
    {
        for(const APlayerState* Player:GameState->PlayerArray)
            if(const auto* OtherPawn=Player?Player->GetPawn():nullptr)
                RecordWagonOccupant(OtherPawn->FindComponentByClass<UFPSFurnitureRestComponent>());
    }

    float Best=TNumericLimits<float>::Max(),BestFree=Best;
    Slot=INDEX_NONE;int32 FreeSlot=INDEX_NONE;
    for(int32 I=0;I<2;++I)
    {
        const FVector P=Transform.TransformPosition(Slots[I].Focus);
        const float D=FVector::DistSquared(P,Hit.ImpactPoint);
        if(D<Best){Best=D;Slot=I;bOccupied=Occupied[I];}
        if(!Occupied[I]&&D<BestFree){BestFree=D;FreeSlot=I;}
    }
    // On Lumber Mill Timber Wagon, default-prefer Slot 0 (left seat Y=-28) whenever free so a solo player doesn't camp in the Hunter's Slot 1!
    if (bIsTimberWagon && !Occupied[0])
    {
        FreeSlot = 0;
        if (!bOccupied) Slot = 0;
    }
    if(Slot==INDEX_NONE)return false;
    if(bOccupied&&FreeSlot!=INDEX_NONE){Slot=FreeSlot;bOccupied=false;}

    Kind=FName(TEXT("Bench"));
    Seat=Transform.TransformPosition(Slots[Slot].Seat);
    Yaw=Transform.Rotator().Yaw+Slots[Slot].Yaw;
    if(OutLocalSeat)*OutLocalSeat=Slots[Slot].Seat;
    if(OutLocalYaw)*OutLocalYaw=Slots[Slot].Yaw;
    if(OutSlotLabel)*OutSlotLabel=Slots[Slot].Label;
    if(OutCaption)
    {
        if(Comp->ComponentHasTag(TEXT("Wagon.PlayerSeat.Lumber")))*OutCaption=TEXT("运木马车");
        else if(Comp->ComponentHasTag(TEXT("Wagon.PlayerSeat.Quarry")))*OutCaption=TEXT("运石马车");
        else if(Comp->ComponentHasTag(TEXT("Wagon.PlayerSeat.IronMine")))*OutCaption=TEXT("运铁马车");
        else *OutCaption=TEXT("运输马车");
    }
    return true;
}
bool UFPSFurnitureRestComponent::FindMovingSeatExit(const AActor* MountActor,const FTransform& LiveRoot,FVector& OutExit) const
{
    if(!Character.IsValid()||!GetWorld())return false;
    const auto* Cap=Character->GetCapsuleComponent();
    const float H=Cap->GetScaledCapsuleHalfHeight();
    FCollisionQueryParams FloorQ(SCENE_QUERY_STAT(FurnitureRestWagonExitFloor),false,GetOwner());
    if(IsValid(MountActor))FloorQ.AddIgnoredActor(MountActor);

    TArray<FVector,TInlineAllocator<8>> Candidates;
    if(IsValid(MountActor))
    {
        const FTransform WagonTf=MountActor->GetActorTransform();
        const float PrefY=(State.SlotIndex==1)?1.f:-1.f;
        Candidates.Add(WagonTf.TransformPosition(FVector(-258.0,PrefY*30.0,40.0)));
        Candidates.Add(WagonTf.TransformPosition(FVector(-236.0,PrefY*92.0,40.0)));
        Candidates.Add(WagonTf.TransformPosition(FVector(-195.0,PrefY*142.0,40.0)));
        Candidates.Add(WagonTf.TransformPosition(FVector(-258.0,-PrefY*30.0,40.0)));
        Candidates.Add(WagonTf.TransformPosition(FVector(-195.0,-PrefY*142.0,40.0)));
        Candidates.Add(WagonTf.TransformPosition(FVector(-288.0,0.0,40.0)));
    }
    else
    {
        const FVector Base=LiveRoot.GetLocation();
        Candidates.Add(Base+LiveRoot.GetUnitAxis(EAxis::X)*85.0);
        Candidates.Add(Base);
    }

    FVector SoftFallback=FVector::ZeroVector;
    bool bHasSoftFallback=false;
    for(const FVector& Cand:Candidates)
    {
        FHitResult Floor;
        if(!GetWorld()->LineTraceSingleByChannel(Floor,Cand+FVector(0,0,170.f),Cand-FVector(0,0,280.f),ECC_Visibility,FloorQ)
            ||Floor.ImpactNormal.Z<0.60f)continue;
        const FVector P=Floor.ImpactPoint+FVector(0,0,H+4.f);
        if(!bHasSoftFallback){SoftFallback=P;bHasSoftFallback=true;}
        if(ExitClear(P)){OutExit=P;return true;}
    }
    if(bHasSoftFallback){OutExit=SoftFallback;return true;}
    OutExit=LiveRoot.GetLocation()+FVector(0,0,H+65.f);
    return true;
}
bool UFPSFurnitureRestComponent::ResolveFocus(FHitResult& Hit,FTransform& Transform,int32& Slot,FName& Kind,FVector& Seat,float& Yaw,bool& bOccupied) const
{
    bOccupied=false;
    const auto* Pawn=Character.Get();const auto* PC=Pawn?Cast<APlayerController>(Pawn->GetController()):nullptr;
    if(!PC||PC->bShowMouseCursor)return false;
    // A remote controller's camera cache can lag behind its authoritative pawn.
    // Use the same server eye/aim contract as door reach; keep local camera modes.
    FVector Eye=Pawn->GetMeleeAimTransform().GetLocation();FRotator View=Pawn->GetControlRotation();
    if(Pawn->IsLocallyControlled())ColdSteelWorldInteraction::GetReachViewPoint(PC,Eye,View);
    FCollisionQueryParams Q(SCENE_QUERY_STAT(FurnitureRestFocus),false,Pawn);
    if(!GetWorld()->LineTraceSingleByChannel(Hit,Eye,Eye+View.Vector()*265.f,ECC_Visibility,Q))return false;
    if(ResolveMovingWagonSeat(Hit,Transform,Slot,Kind,Seat,Yaw,bOccupied))
    {
        Hit.Item=INDEX_NONE;
        return true;
    }
    const auto* Mesh=Cast<UStaticMeshComponent>(Hit.GetComponent());
    if(!Mesh||!Mesh->GetStaticMesh())return false;
    const auto* Profile=FurnitureRest::Library(GetWorld()).Profiles.Find(Mesh->GetStaticMesh()->GetPathName());
    if(!Profile)return false;
    Transform=Mesh->GetComponentTransform();
    if(const auto* Instances=Cast<UInstancedStaticMeshComponent>(Mesh))
    {
        if(Hit.Item<0||!Instances->GetInstanceTransform(Hit.Item,Transform,true))return false;
    }
    else Hit.Item=INDEX_NONE; // Only instanced meshes use the collision item as a furniture identity.
    if(!Profile->RequiredPool.IsNone() && (Hit.Item==INDEX_NONE || Mesh->GetFName()!=Profile->RequiredPool))
        return false;
    // One T8 mesh includes the whole tree and both steps. Only the bed itself is usable.
    if(Profile->FocusBox.IsValid && !Profile->FocusBox.IsInsideOrOn(Transform.InverseTransformPosition(Hit.ImpactPoint)))
        return false;
    // Fallen/scattered furniture is scenery, never an upside-down rest anchor.
    if(FVector::DotProduct(Transform.GetUnitAxis(EAxis::Z),FVector::UpVector)<.96f)return false;
    // Furniture size is explicit in its profile; the pawn and bone lengths stay native.
    if(Profile->FittedComponentTags.IsEmpty())
    {
        if(!Transform.GetScale3D().Equals(Profile->Scale,.02f))return false;
    }
    else if(Transform.GetScale3D().GetMin()<=0. ||
        !Profile->FittedComponentTags.ContainsByPredicate([Mesh](FName Tag){return Mesh->ComponentHasTag(Tag);}))return false;
    float Best=TNumericLimits<float>::Max(),BestFree=Best;Slot=INDEX_NONE;int32 FreeSlot=INDEX_NONE;
    TBitArray<TInlineAllocator<1>> Occupied(false,Profile->Slots.Num());
    const bool bAuthority=GetOwner()->HasAuthority();
    const auto RecordOccupied=[&](const UFPSFurnitureRestComponent* Other)
    {
        if(!Other||Other==this||!Other->IsResting())return;
        const int32 Index=Other->State.SlotIndex;
        if(!Profile->Slots.IsValidIndex(Index))return;
        if(bAuthority)
        {
            if(Other->ActiveMesh.Get()==Mesh&&Other->ActiveInstance==Hit.Item)Occupied[Index]=true;
        }
        else if(Other->State.SlotLocation.Equals(Transform.TransformPosition(Profile->Slots[Index].Focus),1.f))Occupied[Index]=true;
    };
    if(bAuthority)
    {
        for(const auto& Occupant:FurnitureRest::Library(GetWorld()).Occupants)
            RecordOccupied(Occupant.Get());
    }
    else if(const auto* GameState=GetWorld()->GetGameState())
    {
        for(const APlayerState* Player:GameState->PlayerArray)
            if(const auto* OtherPawn=Player?Player->GetPawn():nullptr)
                RecordOccupied(OtherPawn->FindComponentByClass<UFPSFurnitureRestComponent>());
    }
    for(int32 I=0;I<Profile->Slots.Num();++I)
    {
        const auto& S=Profile->Slots[I];const FVector P=Transform.TransformPosition(S.Focus);
        const float Distance=FVector::DistSquared(P,Hit.ImpactPoint);
        const bool Taken=Occupied[I];
        if(Distance<Best){Best=Distance;Slot=I;bOccupied=Taken;}
        if(!Taken&&Distance<BestFree){BestFree=Distance;FreeSlot=I;}
    }
    if(Slot==INDEX_NONE)return false;
    if(bOccupied&&Profile->bAutoSelectFreeSlot&&FreeSlot!=INDEX_NONE){Slot=FreeSlot;bOccupied=false;}
    const auto& Selected=Profile->Slots[Slot];Kind=Selected.Kind;Seat=Transform.TransformPosition(Selected.Seat);
    Yaw=Transform.Rotator().Yaw+Selected.Yaw;
    // Backless long seats use the same reservation from either edge.
    if(Profile->bSitFromEitherEdge && Transform.InverseTransformPosition(Pawn->GetActorLocation()).X<0.)
    {
        Seat=Transform.TransformPosition(FVector(-Selected.Seat.X,Selected.Seat.Y,Selected.Seat.Z));
        Yaw+=180.f;
    }
    return true;
}
void UFPSFurnitureRestComponent::ClearFocus()
{
    FocusMesh.Reset();FocusInstance=FocusSlot=INDEX_NONE;
    CachedPrompt.Reset();CachedFocusHint=FFurnitureFocusHint{};LastFocusTime=-1.;
    if(Outline && Outline->GetStaticMesh())
    {
        Outline->SetVisibility(false);
        Outline->EmptyOverrideMaterials();
        Outline->SetStaticMesh(nullptr);
    }
}
FFurnitureFocusHint UFPSFurnitureRestComponent::UpdateFocusHint(bool bAllowed)
{
    if(!Character.IsValid()||!Character->IsLocallyControlled()||!bAllowed){ClearFocus();return FFurnitureFocusHint{};}
    if(IsResting())
    {
        ClearFocus();
        FFurnitureFocusHint Hint;
        if(State.bMovingSeat)
        {
            FString WagonTitle=ActiveFurnitureCaption;
            if(WagonTitle.IsEmpty()&&IsValid(State.MountComponent))
            {
                if(State.MountComponent->ComponentHasTag(TEXT("Wagon.PlayerSeat.Lumber")))WagonTitle=TEXT("运木马车");
                else if(State.MountComponent->ComponentHasTag(TEXT("Wagon.PlayerSeat.Quarry")))WagonTitle=TEXT("运石马车");
                else if(State.MountComponent->ComponentHasTag(TEXT("Wagon.PlayerSeat.IronMine")))WagonTitle=TEXT("运铁马车");
                else WagonTitle=TEXT("运输马车");
            }
            Hint.Title=WagonTitle.IsEmpty()?TEXT("运输马车"):WagonTitle;
            if(State.Phase==4){Hint.Action=TEXT("下车中");Hint.bAction=false;}
            else if(State.Phase==1||State.Phase==2){Hint.Action=TEXT("上车就座");Hint.bAction=false;}
            else{Hint.Action=TEXT("下车离开");Hint.bAction=true;}
            return Hint;
        }
        Hint.Title=ActiveFurnitureCaption.IsEmpty()?TEXT("家具"):ActiveFurnitureCaption;
        if(State.Phase==4){Hint.Action=TEXT("起身中");Hint.bAction=false;}
        else if(State.Phase==1||State.Phase==2){Hint.Action=TEXT("就位中");Hint.bAction=false;}
        else{Hint.Action=TEXT("起身离开");Hint.bAction=true;}
        return Hint;
    }
    const double Now=GetWorld()->GetTimeSeconds();
    if(LastFocusTime>=0.&&Now>=LastFocusTime&&Now-LastFocusTime<.06)return CachedFocusHint;
    LastFocusTime=Now;
    FHitResult Hit;FTransform T;int32 Slot;FName Kind;FVector Seat;float Yaw;bool bOccupied;
    if(!ResolveFocus(Hit,T,Slot,Kind,Seat,Yaw,bOccupied)){ClearFocus();LastFocusTime=Now;return FFurnitureFocusHint{};}
    FString WagonCaption,WagonSlotLabel;
    if(ResolveMovingWagonSeat(Hit,T,Slot,Kind,Seat,Yaw,bOccupied,&WagonCaption,&WagonSlotLabel))
    {
        if(Outline)Outline->SetVisibility(false);
        FocusMesh.Reset();FocusInstance=INDEX_NONE;FocusSlot=Slot;FocusTransform=T;
        ActiveFurnitureCaption=WagonCaption;
        if(bOccupied)
        {
            CachedPrompt=WagonCaption+TEXT(" · 座位已满");
            CachedFocusHint={WagonCaption,WagonSlotLabel,TEXT("座位已满"),false};
            return CachedFocusHint;
        }
        const FString Verb=TEXT("坐上搭乘");
        CachedPrompt=WagonCaption+TEXT(" · ")+WagonSlotLabel+TEXT(" · ")+Verb;
        CachedFocusHint={WagonCaption,WagonSlotLabel,Verb,true};
        return CachedFocusHint;
    }
    auto* Mesh=CastChecked<UStaticMeshComponent>(Hit.GetComponent());
    const auto& Profile=FurnitureRest::Library(GetWorld()).Profiles.FindChecked(Mesh->GetStaticMesh()->GetPathName());
    // The physical slot is stable for reservations. Its left/right caption faces the viewer.
    const bool bReverseLabel=Profile.bSitFromEitherEdge&&Profile.Slots.Num()==2&&
        T.InverseTransformPosition(Character->GetActorLocation()).X<0.;
    const int32 LabelIndex=bReverseLabel?1-Slot:Slot;
    const FString& Label=Profile.Slots.IsValidIndex(LabelIndex)?Profile.Slots[LabelIndex].Label:FString();
    if(bOccupied)
    {
        ClearFocus();LastFocusTime=Now;
        CachedPrompt=Profile.Caption+TEXT(" · 已被占用");
        CachedFocusHint={Profile.Caption,Label,TEXT("已被占用"),false};
        return CachedFocusHint;
    }
    // A whole-mesh outline on the bed would also illuminate the trunk and overhead limbs.
    if(!Profile.FocusBox.IsValid && (FocusMesh!=Mesh||FocusInstance!=Hit.Item||!T.Equals(FocusTransform)))
    {
        if(!Outline)
        {
            Outline=NewObject<UStaticMeshComponent>(GetOwner(),TEXT("FurnitureFocusOutline"),RF_Transient);
            GetOwner()->AddInstanceComponent(Outline);Outline->SetMobility(EComponentMobility::Movable);
            Outline->SetCollisionEnabled(ECollisionEnabled::NoCollision);Outline->SetGenerateOverlapEvents(false);
            Outline->SetCanEverAffectNavigation(false);Outline->SetCastShadow(false);
            Outline->SetRenderInMainPass(false);Outline->SetRenderInDepthPass(false);
            Outline->SetVisibleInRayTracing(false);Outline->SetOnlyOwnerSee(true);
            Outline->SetCustomDepthStencilValue(201);Outline->SetRenderCustomDepth(true);
            Outline->RegisterComponent();
        }
        Outline->EmptyOverrideMaterials();
        Outline->SetStaticMesh(Mesh->GetStaticMesh());
        for(int32 I=0;I<Mesh->GetNumMaterials();++I)Outline->SetMaterial(I,Mesh->GetMaterial(I));
        Outline->SetWorldTransform(T);
    }
    if(Outline)Outline->SetVisibility(!Profile.FocusBox.IsValid);
    FocusMesh=Mesh;FocusInstance=Hit.Item;FocusSlot=Slot;FocusTransform=T;
    ActiveFurnitureCaption=Profile.Caption;
    const auto* Type=FurnitureRest::Library(GetWorld()).Types.Find(Kind);
    const FString Verb=(Type&&Type->bLying)?(Profile.NetSanityGain>0.f?TEXT("入睡"):TEXT("躺下")):TEXT("坐下");
    CachedPrompt=Profile.Caption+(Label.IsEmpty()?FString():TEXT(" · ")+Label)+TEXT(" · ")+Verb;
    CachedFocusHint={Profile.Caption,Label,Verb,true};
    return CachedFocusHint;
}
FString UFPSFurnitureRestComponent::UpdateFocus(bool bAllowed)
{
    const FFurnitureFocusHint Hint=UpdateFocusHint(bAllowed);
    if(!Hint.IsValid())return FString();
    return IsResting()?Hint.Action:CachedPrompt;
}
bool UFPSFurnitureRestComponent::Interact()
{
    if(IsResting()){RequestLeave();return true;}
    FHitResult Hit;FTransform T;int32 Slot;FName Kind;FVector Seat;float Yaw;bool bOccupied;
    if(!ResolveFocus(Hit,T,Slot,Kind,Seat,Yaw,bOccupied))return false;
    if(bOccupied)return true;
    // Each initiating player owns presentation readiness.
    const auto* Body=Character->FindComponentByClass<UFPSPlayerBodyComponent>();
    const auto* Anim=Body&&Body->GetBodyMesh()?Cast<UFPSPlayerBodyAnimInstance>(Body->GetBodyMesh()->GetAnimInstance()):nullptr;
    if(!Anim)return true;
    for(const TCHAR* Phase:{TEXT("Enter"),TEXT("Idle"),TEXT("Exit")})
        if(!Anim->Clips.FindRef(FurnitureRest::ClipKey(Kind,Phase)))return true;
    const bool bIsWagonSeat=(Hit.GetComponent()&&Hit.GetComponent()->ComponentHasTag(TEXT("Wagon.PlayerSeat")));
    if(bIsWagonSeat)
    {
        if(GetOwner()->HasAuthority())StartMovingSeatRest(Hit.GetComponent(),Slot);
        else ServerInteractMovingSeat(Hit.GetComponent(),Slot);
        return true;
    }
    if(GetOwner()->HasAuthority())StartRest();else ServerInteract();
    return true;
}
void UFPSFurnitureRestComponent::ServerInteract_Implementation(){StartRest();}
void UFPSFurnitureRestComponent::ServerInteractMovingSeat_Implementation(UPrimitiveComponent* TargetMount,int32 PreferredSlot)
{StartMovingSeatRest(TargetMount,PreferredSlot);}
bool UFPSFurnitureRestComponent::ExitClear(const FVector& Position) const
{
    if(!Character.IsValid())return false;
    const auto* Cap=Character->GetCapsuleComponent();
    FCollisionQueryParams Q(SCENE_QUERY_STAT(FurnitureRestExit),false,GetOwner());
    return !GetWorld()->OverlapBlockingTestByChannel(Position,FQuat::Identity,ECC_Pawn,
        FCollisionShape::MakeCapsule(Cap->GetScaledCapsuleRadius(),Cap->GetScaledCapsuleHalfHeight()),Q);
}
bool UFPSFurnitureRestComponent::FindExit(const FTransform& Root,FVector& Exit,FName Kind,bool bMirror,bool bFitted,const UPrimitiveComponent* IgnoreFurniture,bool bRequireReachableFromPawn) const
{
    const auto* Cap=Character->GetCapsuleComponent();const float H=Cap->GetScaledCapsuleHalfHeight();
    FCollisionQueryParams Q(SCENE_QUERY_STAT(FurnitureRestFloor),false,GetOwner());
    FCollisionQueryParams WallQ=Q;
    if(IgnoreFurniture)WallQ.AddIgnoredComponent(IgnoreFurniture);
    FCollisionQueryParams ApproachQ(SCENE_QUERY_STAT(FurnitureRestApproach),false,GetOwner());
    const auto* Type=FurnitureRest::Library(GetWorld()).Types.Find(Kind);if(!Type)return false;
    const FVector PawnLoc=Character->GetActorLocation();
    const auto TryCandidate=[&](const FVector& Candidate)
    {
        FHitResult Floor;
        const float Up=bFitted?34.f:100.f, Down=bFitted?38.f:220.f;
        if(!GetWorld()->LineTraceSingleByChannel(Floor,Candidate+FVector(0,0,Up),Candidate-FVector(0,0,Down),ECC_Visibility,Q)
            ||Floor.ImpactNormal.Z<.7f)return false;
        // A standing spot on the other side of a wall or a table is not a usable transfer.
        // Ignore the target furniture itself so tall chair/bed box colliders do not self-block the seat center.
        if(bFitted)
        {
            const FVector Clearance(0,0,Type->bLying?98.:68.);
            if(GetWorld()->LineTraceTestByChannel(Root.GetLocation()+Clearance,Candidate+Clearance,ECC_Visibility,WallQ))return false;
        }
        const FVector P=Floor.ImpactPoint+FVector(0,0,H+2.f);
        if(!ExitClear(P))return false;
        if(bRequireReachableFromPawn&&!Type->bLying)
        {
            if(GetWorld()->SweepTestByChannel(PawnLoc,P,FQuat::Identity,ECC_Pawn,
                FCollisionShape::MakeCapsule(Cap->GetScaledCapsuleRadius(),H-2.f),ApproachQ))return false;
        }
        Exit=P;return true;
    };
    // The animation ends at its authored entry point; validate that destination first.
    const FVector EntryOff=FurnitureRest::EntryOffset(*Type,bMirror);
    if(TryCandidate(Root.TransformPosition(EntryOff)))return true;
    if(ActiveNetSanityGain>0.f && IsResting() && !State.bMovingSeat)
    {
        // A teammate may have stepped into the entry lane. Keep this side
        // and the same exit clip, move the landing only along the open edge.
        const FVector Along=Type->bLying?FVector::ForwardVector:FVector::RightVector;
        for(float Shift:{48.f,-48.f,92.f,-92.f})
            if(TryCandidate(Root.TransformPosition(EntryOff+Along*Shift)))return true;
    }
    // Fitted chairs pulled neatly up to dining tables, desks, or vanities have their straight-ahead
    // +70 cm spot occupied by the tabletop; allow clean side-step / rear-corner entry & exit beside
    // the chair while preserving the natural seated facing toward the table/desk.
    if(bFitted&&!Type->bLying)
    {
        const float BaseDist=FMath::Max(70.f,float(EntryOff.Size2D()));
        const float PreferSide=FVector::DotProduct(PawnLoc-Root.GetLocation(),Root.GetUnitAxis(EAxis::Y))>=0.f?1.f:-1.f;
        TArray<FVector,TInlineAllocator<24>> Candidates;
        for(float Dist:{BaseDist,BaseDist+14.f})
        {
            if(Dist>BaseDist)Candidates.Add(Root.TransformPosition(FVector(Dist,0.f,0.f)));
            for(float Mag:{45.f,75.f,105.f,135.f,165.f})
            {
                for(float Sign:{PreferSide,-PreferSide})
                {
                    const FVector SideOff=FRotator(0.f,Mag*Sign,0.f).RotateVector(FVector(Dist,0.f,0.f));
                    Candidates.Add(Root.TransformPosition(SideOff));
                }
            }
            Candidates.Add(Root.TransformPosition(FVector(-Dist,0.f,0.f)));
        }
        // When entering, test spots nearest the player's actual standing side first so approaching
        // from behind a desk/dining chair never gets blocked sweeping through the chair backrest.
        if(bRequireReachableFromPawn)
        {
            Candidates.Sort([&PawnLoc](const FVector& A,const FVector& B)
            {
                return FVector::DistSquared2D(A,PawnLoc)<FVector::DistSquared2D(B,PawnLoc);
            });
        }
        for(const FVector& Cand:Candidates)
        {
            if(TryCandidate(Cand))return true;
        }
    }
    return false;
}
void UFPSFurnitureRestComponent::StartMovingSeatRest(UPrimitiveComponent* TargetMount,int32 PreferredSlot)
{
    if(IsResting()||!Character.IsValid()||!IsValid(TargetMount)||!TargetMount->ComponentHasTag(TEXT("Wagon.PlayerSeat")))return;
    auto* Pawn=Character.Get();const auto* PC=Cast<APlayerController>(Pawn->GetController());
    const auto* Health=Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
    if(!PC||AFPSGAMEPlayerController::BlocksOngoingActions(PC)||(Health&&Health->IsDead())||
        !Pawn->GetCharacterMovement()->IsMovingOnGround()||Pawn->IsTraversing()||Pawn->bIsCrouched||
        Pawn->IsDodging()||Pawn->IsSliding()||UHorseRiderComponent::IsRiding(Pawn))
    {return;}

    AActor* WagonActor=TargetMount->GetOwner();
    if(!IsValid(WagonActor)||WagonActor->IsActorBeingDestroyed())return;
    const FTransform WagonWorld=WagonActor->GetActorTransform();
    if(FVector::DotProduct(WagonWorld.GetUnitAxis(EAxis::Z),FVector::UpVector)<0.85f)return;

    struct FWagonSlotDef { FVector Seat; float Yaw; const TCHAR* Label; };
    static const FWagonSlotDef Slots[2]={
        {FVector(-169.0,-28.0,97.0),180.f,TEXT("车尾左座")},
        {FVector(-169.0, 28.0,97.0),180.f,TEXT("车尾右座")},
    };

    bool Occupied[2]={false,false};
    for(const auto& Occupant:FurnitureRest::Library(GetWorld()).Occupants)
    {
        const UFPSFurnitureRestComponent* Other=Occupant.Get();
        if(!Other||Other==this||!Other->IsResting()||!Other->State.bMovingSeat)continue;
        if(Other->State.MountComponent!=TargetMount)continue;
        if(Other->State.SlotIndex>=0&&Other->State.SlotIndex<2)Occupied[Other->State.SlotIndex]=true;
    }

    int32 Slot=FMath::Clamp(PreferredSlot,0,1);
    if(Occupied[Slot])
    {
        const int32 Alt=1-Slot;
        if(Occupied[Alt])return;
        Slot=Alt;
    }

    const FName Kind(TEXT("Bench"));
    const auto* Type=FurnitureRest::Library(GetWorld()).Types.Find(Kind);if(!Type)return;
    const FVector LocalSeat=Slots[Slot].Seat;
    const float LocalYaw=Slots[Slot].Yaw;
    const FVector SeatWorldPos=WagonWorld.TransformPosition(LocalSeat);
    // Allow generous 420 cm 2D server validation radius to tolerate 100-150 ms client RTT when chasing a moving 470 cm/s wagon!
    if(FVector::Dist2D(Pawn->GetActorLocation(),SeatWorldPos)>420.f)return;

    const float HalfHeight=Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
    const FTransform MountWorld=TargetMount->GetComponentTransform();
    const FVector AnchorInWagon=LocalSeat-FVector(0.0,0.0,Type->SurfaceHeight);
    const FTransform SeatWorld=FTransform(FRotator(0.f,LocalYaw,0.f),AnchorInWagon)*WagonWorld;
    const FTransform SeatLocalInMount=SeatWorld.GetRelativeTransform(MountWorld);

    FVector ApproachFeet=Pawn->GetActorLocation()-FVector(0.0,0.0,HalfHeight);
    const FVector DeltaFromSeat=ApproachFeet-SeatWorld.GetLocation();
    if(DeltaFromSeat.Size2D()>240.0)
    {
        ApproachFeet=SeatWorld.GetLocation()+DeltaFromSeat.GetSafeNormal2D()*240.0;
        ApproachFeet.Z=Pawn->GetActorLocation().Z-HalfHeight;
    }
    const FTransform ApproachLocalInMount=FTransform(Pawn->GetActorRotation(),ApproachFeet).GetRelativeTransform(MountWorld);

    FString WagonCaption=TEXT("运输马车");
    if(TargetMount->ComponentHasTag(TEXT("Wagon.PlayerSeat.Lumber")))WagonCaption=TEXT("运木马车");
    else if(TargetMount->ComponentHasTag(TEXT("Wagon.PlayerSeat.Quarry")))WagonCaption=TEXT("运石马车");
    else if(TargetMount->ComponentHasTag(TEXT("Wagon.PlayerSeat.IronMine")))WagonCaption=TEXT("运铁马车");

    SavedTransform=Pawn->GetActorTransform();
    FFurnitureRestState Next;
    Next.Kind=Kind;
    Next.Root=SeatLocalInMount;
    Next.Approach=ApproachLocalInMount;
    Next.SlotIndex=Slot;
    Next.SlotLocation=SeatWorldPos;
    Next.bMirror=false;
    Next.GroundZ=SeatWorld.GetLocation().Z;
    Next.SeatFloorCorrection=0.f;
    Next.MountComponent=TargetMount;
    Next.bMovingSeat=true;
    FindMovingSeatExit(WagonActor,SeatWorld,Next.Exit);

    State=Next;
    ActiveMesh.Reset();ActiveInstance=INDEX_NONE;ActiveTransform=WagonWorld;bActiveFitted=false;
    ActiveMountComponent=TargetMount;ActiveFurnitureCaption=WagonCaption;
    FurnitureRest::Library(GetWorld()).Occupants.AddUnique(this);
    LastHealth=Health?Health->Health:0.f;
    UE_LOG(LogTemp,Display,TEXT("FurnitureRest: moving_wagon=%s slot=%d (%s) seat_local=(%.1f,%.1f,%.1f)"),
        *WagonActor->GetName(),Slot,Slots[Slot].Label,LocalSeat.X,LocalSeat.Y,LocalSeat.Z);
    SetPhase(1);
}
void UFPSFurnitureRestComponent::StartRest()
{
    if(IsResting()||!Character.IsValid())return;
    auto* Pawn=Character.Get();const auto* PC=Cast<APlayerController>(Pawn->GetController());
    const auto* Health=Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
    if(!PC||AFPSGAMEPlayerController::BlocksOngoingActions(PC)||(Health&&Health->IsDead())||
        !Pawn->GetCharacterMovement()->IsMovingOnGround()||Pawn->IsTraversing()||Pawn->bIsCrouched||
        Pawn->IsDodging()||Pawn->IsSliding()||UHorseRiderComponent::IsRiding(Pawn))
    {UE_LOG(LogFurnitureRest,Verbose,TEXT("Start denied pawn=%s controller=%d blocked=%d dead=%d grounded=%d traversal=%d crouched=%d"),*Pawn->GetName(),PC!=nullptr,PC&&AFPSGAMEPlayerController::BlocksOngoingActions(PC),Health&&Health->IsDead(),Pawn->GetCharacterMovement()->IsMovingOnGround(),Pawn->IsTraversing(),Pawn->bIsCrouched);return;}
    FHitResult Hit;FTransform T;int32 Slot;FName Kind;FVector Seat;float Yaw;bool bOccupied;
    if(!ResolveFocus(Hit,T,Slot,Kind,Seat,Yaw,bOccupied)||bOccupied)
    {UE_LOG(LogFurnitureRest,Verbose,TEXT("Start denied pawn=%s focus/occupied=%d"),*Pawn->GetName(),bOccupied);return;}
    const float HalfHeight=Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
    if(Hit.GetComponent()&&Hit.GetComponent()->ComponentHasTag(TEXT("Wagon.PlayerSeat")))
    {
        StartMovingSeatRest(Hit.GetComponent(),Slot);
        return;
    }
    const auto* TargetMesh=CastChecked<UStaticMeshComponent>(Hit.GetComponent());
    const auto& Profile=FurnitureRest::Library(GetWorld()).Profiles.FindChecked(TargetMesh->GetStaticMesh()->GetPathName());
    const auto& Selected=Profile.Slots[Slot];
    const auto* Type=FurnitureRest::Library(GetWorld()).Types.Find(Kind);if(!Type)return;
    const FVector Anchor=Seat-FVector(0,0,Type->SurfaceHeight);
    SavedTransform=Pawn->GetActorTransform();
    FFurnitureRestState Next;Next.Kind=Kind;Next.Root=FTransform(FRotator(0,Yaw,0),Anchor);
    Next.SlotIndex=Slot;Next.SlotLocation=T.TransformPosition(Selected.Focus);Next.bMirror=Selected.bMirror;
    const bool bFitted=!Profile.FittedComponentTags.IsEmpty();
    const auto TryRoute=[&](float Facing,bool bMirror)
    {
        const FTransform Root(FRotator(0,Facing,0),Anchor);
        FVector Exit;
        if(!FindExit(Root,Exit,Kind,bMirror,bFitted,TargetMesh,!Type->bLying))return false;
        Next.Root=Root;Next.Exit=Exit;Next.bMirror=bMirror;return true;
    };
    bool bFound=false;
    if(Profile.bEitherBedSide)
    {
        const auto Entry=[&](bool bMirror){return Next.Root.TransformPosition(FurnitureRest::EntryOffset(*Type,bMirror));};
        const bool bNearMirror=FVector::DistSquared2D(Pawn->GetActorLocation(),Entry(true))<FVector::DistSquared2D(Pawn->GetActorLocation(),Entry(false));
        bFound=TryRoute(Yaw,bNearMirror)||TryRoute(Yaw,!bNearMirror);
    }
    else if(Profile.bBackless)
    {
        // Try the installed orientation, then the two open sides of the table.
        const float ApproachYaw=(Pawn->GetActorLocation()-Seat).Rotation().Yaw;
        const float Side=FMath::FindDeltaAngleDegrees(Yaw,ApproachYaw)>=0.f?1.f:-1.f;
        for(float Offset:{0.f,60.f*Side,-60.f*Side,90.f*Side,-90.f*Side})
            if(TryRoute(Yaw+Offset,false)){bFound=true;break;}
        if(!bFound)bFound=TryRoute(ApproachYaw,false);
    }
    else bFound=TryRoute(Yaw,Selected.bMirror);
    if(!bFound)return;
    Next.GroundZ=Next.Exit.Z-Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()-2.f;
    if(Type->bLying)Next.CoverLiftCm=Profile.CoverLiftCm;
    if(bFitted&&!Type->bLying)
        Next.SeatFloorCorrection=FMath::Clamp(float(Anchor.Z-Next.GroundZ),-10.f,10.f);
    if(Type->bLying)
    {
        // The focus trace already validates reach and visibility, and FindExit
        // validates the destination. Beds reposition directly from any side.
        const FQuat EntryTurn(FVector::UpVector,FMath::DegreesToRadians(FurnitureRest::EntryYaw(*Type,Next.bMirror)));
        Next.Approach=FTransform(Next.Root.GetRotation()*EntryTurn,Next.Root.TransformPosition(FurnitureRest::EntryOffset(*Type,Next.bMirror)));
        if(Next.CoverLiftCm>0.f)
            Next.Approach.AddToTranslation(FVector(0.,0.,Next.GroundZ-Next.Approach.GetLocation().Z));
    }
    else
    {
        Next.Approach=FTransform(Pawn->GetActorRotation(),Pawn->GetActorLocation()-FVector(0,0,HalfHeight));
    }
    State=Next;ActiveMesh=Cast<UStaticMeshComponent>(Hit.GetComponent());ActiveInstance=Hit.Item;ActiveTransform=T;bActiveFitted=bFitted;
    ActiveNetSanityGain=Profile.NetSanityGain;
    FurnitureRest::Library(GetWorld()).Occupants.AddUnique(this);
    LastHealth=Health?Health->Health:0.f;
    UE_LOG(LogTemp,Display,TEXT("FurnitureRest: mesh=%s kind=%s slot=%d direct_bed_align=%d"),
        *GetNameSafe(ActiveMesh->GetStaticMesh()),*Kind.ToString(),Slot,Type->bLying);
    SetPhase(1);
}
void UFPSFurnitureRestComponent::SetPhase(uint8 Phase)
{
    const float Now=Clock();
    LastIdleDuration=State.Phase==3 && Phase==4?FMath::Max(0.f,Now-State.Started):0.f;
    State.Phase=Phase;State.Started=Now;ApplyState();GetOwner()->ForceNetUpdate();
}
void UFPSFurnitureRestComponent::RequestLeave()
{if(GetOwner()->HasAuthority())ServerLeave_Implementation();else ServerLeave();}
void UFPSFurnitureRestComponent::ServerLeave_Implementation()
{
    if(!IsResting()||State.Phase==4)return;
    // E during entry waits until the seated pose, avoiding a pose discontinuity.
    if(State.Phase!=3)return;
    if(State.bMovingSeat)
    {
        const FTransform CurWorldRoot=LiveSeatRoot();
        const AActor* WagonActor=IsValid(State.MountComponent)?State.MountComponent->GetOwner():nullptr;
        FindMovingSeatExit(WagonActor,CurWorldRoot,State.Exit);
        // Freeze world-space launch transform so hop-off smoothly steps onto stationary road behind moving wagon!
        State.Approach=CurWorldRoot;
        SetPhase(4);
        return;
    }
    FVector Exit;if(!FindExit(State.Root,Exit,State.Kind,State.bMirror,bActiveFitted,ActiveMesh.Get()))return;
    State.Exit=Exit;SetPhase(4);
}
void UFPSFurnitureRestComponent::OnRep_State(){ApplyState();}
void UFPSFurnitureRestComponent::ApplyState()
{
    if(!Character.IsValid())return;
    auto* Pawn=Character.Get();auto* Move=Pawn->GetCharacterMovement();
    if(IsResting()&&!bApplied)
    {
        bApplied=true;bAppliedMovingSeat=State.bMovingSeat;
        SavedCollision=Pawn->GetCapsuleComponent()->GetCollisionEnabled();
        // Rest begins on ground. A late replica may already have received MOVE_None.
        SavedMovement=Move->MovementMode==MOVE_None?uint8(MOVE_Walking):uint8(Move->MovementMode);bSavedControllerYaw=Pawn->bUseControllerRotationYaw;
        if(Pawn->IsLocallyControlled())Pawn->InterruptActionsForPriority(false);
        if(auto* PC=Cast<APlayerController>(Pawn->GetController()))
        {SavedControlRotation=PC->GetControlRotation();PC->SetIgnoreMoveInput(true);LockedController=PC;}
        BeginRestCamera();
        Pawn->bUseControllerRotationYaw=false;
        Move->StopMovementImmediately();Move->DisableMovement();
        Pawn->GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
        if(const auto* Type=FurnitureRest::Library(GetWorld()).Types.Find(State.Kind);Type&&Type->bLying&&State.Phase==1)
            Pawn->SetActorLocationAndRotation(State.Approach.GetLocation()+FVector(0,0,Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()),
                State.Approach.GetRotation(),false,nullptr,ETeleportType::TeleportPhysics);
        // Keep damage queries enabled. Movement is disabled; no capsule sweep drives the pose.
        SyncMountTickPrerequisite();
        SetComponentTickEnabled(true);ClearFocus();
    }
    else if(!IsResting()&&bApplied)
    {
        const bool bWasMoving=bAppliedMovingSeat;
        bApplied=false;bAppliedMovingSeat=false;
        SyncMountTickPrerequisite();
        const auto* Health=Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
        const bool Dead=Health&&Health->IsDead();
        EndRestCamera(Dead);
        // A final movement packet can arrive before the last animation tick or be skipped.
        // Restore collision only after applying the server's landing, including a maze rebuild.
        if(!Dead&&(bWasMoving||FurnitureRest::IsCanopy(State.Kind))&&!GetOwner()->HasAuthority()&&!State.Exit.IsNearlyZero())
        {
            Pawn->SetActorLocation(State.Exit,false,nullptr,ETeleportType::TeleportPhysics);
        }
        if(!Dead)Pawn->GetCapsuleComponent()->SetCollisionEnabled(SavedCollision);
        Pawn->bUseControllerRotationYaw=bSavedControllerYaw;
        if(!Dead)Move->SetMovementMode(EMovementMode(SavedMovement));
        if(auto* PC=Cast<APlayerController>(LockedController.Get()))PC->SetIgnoreMoveInput(false);
        LockedController.Reset();SetComponentTickEnabled(false);
    }
    if(auto* Body=Pawn->FindComponentByClass<UFPSPlayerBodyComponent>())Body->RefreshViewMode();
}
void UFPSFurnitureRestComponent::FinishRest()
{
    if(!Character.IsValid())return;
    FurnitureRest::Library(GetWorld()).Occupants.RemoveSingleSwap(this);
    Character->SetActorLocation(State.Exit,false,nullptr,ETeleportType::TeleportPhysics);
    State.MountComponent=nullptr;State.bMovingSeat=false;
    ActiveNetSanityGain=0.f;
    SetPhase(0);ActiveMesh.Reset();ActiveMountComponent.Reset();
}
void UFPSFurnitureRestComponent::TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Tick)
{
    Super::TickComponent(Delta,Type,Tick);if(!Character.IsValid()||!IsResting())return;
    SyncMountTickPrerequisite();
    auto* Pawn=Character.Get();
    if(GetOwner()->HasAuthority())
    {
        const auto* Health=Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
        bool Gone=false;
        if(State.bMovingSeat)
        {
            const AActor* MountOwner=IsValid(State.MountComponent)?State.MountComponent->GetOwner():nullptr;
            Gone=!IsValid(State.MountComponent)||!IsValid(MountOwner)||MountOwner->IsActorBeingDestroyed();
        }
        else
        {
            Gone=!ActiveMesh.IsValid()||!ActiveMesh->IsQueryCollisionEnabled()||!ActiveMesh->GetOwner()->GetActorEnableCollision();
            if(!Gone)
            {
                FTransform Current=ActiveMesh->GetComponentTransform();
                if(const auto* Instances=Cast<UInstancedStaticMeshComponent>(ActiveMesh.Get()))
                    Gone=!Instances->GetInstanceTransform(ActiveInstance,Current,true);
                Gone|=!Current.Equals(ActiveTransform,.5f);
            }
        }
        if(Gone||!Pawn->GetController()||(Health&&Health->IsDead()))
        {
            if(State.bMovingSeat)
            {
                const AActor* MountOwner=IsValid(State.MountComponent)?State.MountComponent->GetOwner():nullptr;
                FindMovingSeatExit(MountOwner,LiveSeatRoot(),State.Exit);
            }
            else if(Gone&&FurnitureRest::IsCanopy(State.Kind)&&Pawn->GetController()&&!(Health&&Health->IsDead()))
            {
                // A regenerated T8 can be on an entirely different branch. Never use the old
                // exit to bypass a gate. HM_Camp00 and its spawn area are fixed across seeds.
                const auto* Start=Pawn->GetController()->StartSpot.Get();
                const FVector Origin=Start?Start->GetActorLocation():FVector::ZeroVector;
                const auto* Cap=Pawn->GetCapsuleComponent();
                const double H=Cap->GetScaledCapsuleHalfHeight();
                const double Spacing=2.*Cap->GetScaledCapsuleRadius()+24.;
                FCollisionQueryParams Q(SCENE_QUERY_STAT(CanopyRebuild),false,Pawn);
                auto TryCamp=[&](FVector P)
                {
                    FHitResult Floor;
                    if(!GetWorld()->LineTraceSingleByChannel(Floor,P+FVector(0,0,150),P-FVector(0,0,240),ECC_WorldStatic,Q)||
                        !Pawn->GetCharacterMovement()->IsWalkable(Floor)||FMath::Abs(Floor.ImpactPoint.Z)>55.)return false;
                    const FVector Landing=Floor.ImpactPoint+FVector(0,0,H+2.);
                    if(!ExitClear(Landing))return false;
                    State.Exit=Landing;
                    return true;
                };
                FVector Center=Origin.SizeSquared2D()<=FMath::Square(1100.)?Origin:FVector::ZeroVector;
                Center.Z=0.;
                bool bPlaced=TryCamp(Center);
                for(int Ring=1;Ring<=3&&!bPlaced;++Ring)
                    for(int I=0;I<8&&!bPlaced;++I)
                        bPlaced=TryCamp(Center+FVector(Ring*Spacing,0.,0.).RotateAngleAxis(I*45.,FVector::UpVector));
                if(!bPlaced&&!TryCamp(FVector::ZeroVector))
                {
                    State.Exit=FVector(0,0,H+8.);
                    GetWorld()->FindTeleportSpot(Pawn,State.Exit,Pawn->GetActorRotation());
                }
            }
            FinishRest();return;
        }
        if(Health&&Health->Health<LastHealth&&State.Phase==3)ServerLeave_Implementation();
        if(Health)LastHealth=Health->Health;
        // Damage may have just changed Idle to Exit and reset Started. Never
        // reuse the old idle age to finish the newly started exit this tick.
        const float Age=FMath::Max(0.f,Clock()-State.Started);
        if(Age>=PhaseDuration()&&State.Phase!=3)
        {
            if(State.Phase==4)
            {
                if(State.bMovingSeat)
                {
                    if(!ExitClear(State.Exit))
                    {
                        const AActor* MountOwner=IsValid(State.MountComponent)?State.MountComponent->GetOwner():nullptr;
                        FindMovingSeatExit(MountOwner,LiveSeatRoot(),State.Exit);
                    }
                    FinishRest();return;
                }
                if(!ExitClear(State.Exit)&&!FindExit(State.Root,State.Exit,State.Kind,State.bMirror,bActiveFitted,ActiveMesh.Get())){SetPhase(3);return;}
                FinishRest();return;
            }
            SetPhase(State.Phase+1);
        }
    }
    const auto* RestType=FurnitureRest::Library(GetWorld()).Types.Find(State.Kind);if(!RestType)return;
    const float CurrentAge=FMath::Max(0.f,Clock()-State.Started);
    const float HalfHeight=Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
    FTransform Root=LiveSeatRoot();
    if(State.bMovingSeat)
    {
        if(State.Phase!=4&&!IsValid(State.MountComponent))return;
        if(State.Phase==1)
        {
            const FTransform LiveApproach=State.Approach*State.MountComponent->GetComponentTransform();
            const FTransform TargetRoot=Root;
            const float Alpha=FurnitureRest::Ease(CurrentAge/FurnitureRest::MovingAlignDurationSec);
            Root.Blend(LiveApproach,TargetRoot,Alpha);
            Root.AddToTranslation(FVector(0.0,0.0,FMath::Sin(Alpha*PI)*12.0));
        }
        else if(State.Phase==4)
        {
            const float Alpha=FurnitureRest::Ease(CurrentAge/FurnitureRest::MovingExitDurationSec);
            const FVector ExitFeet=State.Exit-FVector(0.0,0.0,HalfHeight);
            const FRotator ExitRot(0.f,State.Approach.Rotator().Yaw,0.f);
            const FTransform ExitTarget(ExitRot,ExitFeet);
            Root.Blend(State.Approach,ExitTarget,Alpha);
            Root.AddToTranslation(FVector(0.0,0.0,FMath::Sin(Alpha*PI)*14.0));
        }
    }
    else
    {
        const FVector EntryOffset=FurnitureRest::EntryOffset(*RestType,State.bMirror);
        const float EntryYaw=FurnitureRest::EntryYaw(*RestType,State.bMirror);
        if(State.Phase==1)
        {
            const float Weight=FurnitureRest::Ease(CurrentAge/.18f);
            const FQuat EntryTurn(FVector::UpVector,FMath::DegreesToRadians(EntryYaw));
            const FTransform Entry(State.Root.GetRotation()*EntryTurn,State.Root.TransformPosition(EntryOffset));
            Root.Blend(State.Approach,Entry,FurnitureRest::Ease(CurrentAge/.6f));
            Root.SetRotation(Root.GetRotation()*FQuat(FVector::UpVector,FMath::DegreesToRadians(-EntryYaw*Weight)));
            Root.AddToTranslation(-Root.GetRotation().RotateVector(EntryOffset)*Weight);
        }
        if(State.Phase==4)
        {
            const float End=PhaseDuration();
            const FVector Feet=State.Exit-FVector(0,0,HalfHeight);
            const float PoseWeight=1.f-FurnitureRest::Ease((CurrentAge-(End-.18f))/.18f);
            Root.SetRotation(Root.GetRotation()*FQuat(FVector::UpVector,FMath::DegreesToRadians(EntryYaw*(1.f-PoseWeight))));
            const FVector EntryFeet=State.Root.TransformPosition(EntryOffset);
            Root.SetLocation(EntryFeet-Root.GetRotation().RotateVector(EntryOffset)*PoseWeight+(Feet-EntryFeet)*(1.f-PoseWeight));
        }
        if(State.CoverLiftCm>0.f && State.Phase!=3)
        {
            // The existing Ward motion starts at ground height and is seated
            // by 0.7 s. Blend the plinth rise in the first / last stride.
            const float TimeOnStep=State.Phase==1?0.f:
                State.Phase==2?CurrentAge:PhaseDuration()-CurrentAge;
            const double Floor=State.Phase==4?State.Exit.Z-HalfHeight-2.:State.GroundZ;
            FVector Location=Root.GetLocation();
            Location.Z=FMath::Lerp(Floor,State.Root.GetLocation().Z,double(FurnitureRest::Ease((TimeOnStep-.07f)/.56f)));
            Root.SetLocation(Location);
        }
    }
    Pawn->SetActorLocationAndRotation(Root.GetLocation()+FVector(0,0,HalfHeight),Root.GetRotation(),false,nullptr,ETeleportType::TeleportPhysics);
    if(auto* PC=Cast<APlayerController>(Pawn->GetController());PC&&Pawn->IsLocallyControlled())
    {
        FRotator Look=PC->GetControlRotation();
        // First-person neck limits are applied in the body frame by the camera;
        // keep the ordinary world-space controls for third-person observation.
        const auto* Body=Pawn->FindComponentByClass<UFPSPlayerBodyComponent>();
        if(Body&&!Body->IsThirdPersonViewEnabled())return;
        Look.Yaw=FRotator::NormalizeAxis(Look.Yaw);
        Look.Pitch=FMath::Clamp(FRotator::NormalizeAxis(Look.Pitch),-85.f,85.f);Look.Roll=0.f;
        PC->SetControlRotation(Look);
    }
}
void UFPSFurnitureRestComponent::AnimationSample(FName& Clip,float& Seconds,float& Weight) const
{
    Clip=NAME_None;Seconds=Weight=0.f;if(!IsResting())return;
    const float Age=FMath::Max(0.f,Clock()-State.Started);
    Clip=FurnitureRest::ClipKey(State.Kind,State.Phase==4?TEXT("Exit"):State.Phase==3?TEXT("Idle"):TEXT("Enter"));
    if(State.bMovingSeat)
    {
        const float FullDur=FurnitureRest::Duration(GetWorld(),State.Kind,State.Phase==4?TEXT("Exit"):State.Phase==3?TEXT("Idle"):TEXT("Enter"));
        if(State.Phase==1)
        {
            Seconds=FMath::Min(FurnitureRest::MovingEnterTrimStartSec,FullDur);
            Weight=FurnitureRest::Ease(Age/0.28f);
        }
        else if(State.Phase==2)
        {
            Seconds=FMath::Min(FurnitureRest::MovingEnterTrimStartSec+Age,FullDur);
            Weight=1.f;
        }
        else if(State.Phase==3)
        {
            Seconds=FMath::Fmod(Age,FMath::Max(0.1f,FullDur));
            Weight=1.f;
        }
        else
        {
            const float T=FMath::Clamp(Age/FurnitureRest::MovingExitDurationSec,0.f,1.f);
            Seconds=FMath::Min(T*FurnitureRest::MovingExitClipSpanSec,FullDur);
            Weight=1.f-FurnitureRest::Ease((Age-(FurnitureRest::MovingExitDurationSec-0.20f))/0.20f);
        }
        return;
    }
    Seconds=State.Phase==1?0.f:State.Phase==3?FMath::Fmod(Age,PhaseDuration()):FMath::Min(Age,PhaseDuration());
    Weight=State.Phase==1?FurnitureRest::Ease(Age/.18f):State.Phase==4?1.f-FurnitureRest::Ease((Age-(PhaseDuration()-.18f))/.18f):1.f;
}
void UFPSFurnitureRestComponent::ApplyCamera(FMinimalViewInfo& View)
{
    if(!Character.IsValid())return;
    if(!IsResting()){ApplyRestCameraReturn(View);return;}
    FName Clip;float Seconds,Weight;AnimationSample(Clip,Seconds,Weight);
    const auto* Data=FurnitureRest::Library(GetWorld()).Clips.Find(Clip);if(!Data||Data->Eyes.IsEmpty())return;
    const float Sample=FMath::Clamp(Seconds/Data->Duration,0.f,1.f)*(Data->Eyes.Num()-1);
    const int32 A=FMath::FloorToInt(Sample),B=FMath::Min(A+1,Data->Eyes.Num()-1);
    FVector Eye=FMath::Lerp(Data->Eyes[A],Data->Eyes[B],Sample-A);
    const auto* Body=Character->FindComponentByClass<UFPSPlayerBodyComponent>();
    if(!Body||!Body->GetBodyMesh())return;
    Body->SampleFurnitureEye(Clip,Seconds,Eye);
    if(State.bMirror)Eye.X=-Eye.X;
    View.Location=FMath::Lerp(View.Location,Body->GetBodyMesh()->GetComponentTransform().TransformPosition(Eye),Weight);
    // Authored eye tracks supply position; the first-person camera below owns
    // a bounded neck-local look, without adding authored head Euler angles.
    if(const auto* PC=Cast<APlayerController>(Character->GetController()))
        View.Rotation=PC->GetControlRotation();
    const auto* Type=FurnitureRest::Library(GetWorld()).Types.Find(State.Kind);
    if(Type&&!Body->IsThirdPersonViewEnabled())
        ApplyRestCamera(View,*Body->GetBodyMesh(),Type->bLying);
    else
        bRestCameraActive=bRestCameraHasView=false;
    View.bUseFirstPersonParameters=false;
}
float UFPSFurnitureRestComponent::FootDrop() const
{
    if(HasRaisedCover())
    {
        // Leave standing feet alone. Lift the ankles only as the legs swing onto the folds.
        if(State.Phase==1)return 0.f;
        if(State.Phase==3)return -State.CoverLiftCm;
        const float Age=Clock()-State.Started;
        const float TimeOnBed=State.Phase==4?PhaseDuration()-Age:Age;
        return -State.CoverLiftCm*FurnitureRest::Ease((TimeOnBed-1.18f)/.83f);
    }
    // Fit the existing ankle IK to the shop's stool height without moving the pelvis.
    if(!IsResting()||FMath::IsNearlyZero(State.SeatFloorCorrection))return 0.f;
    const float Blend=State.Phase==1?FurnitureRest::Ease((Clock()-State.Started)/.6f):1.f;
    return State.SeatFloorCorrection*Blend;
}
void UFPSFurnitureRestComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    if(IsResting()&&GetOwner()->HasAuthority())
        FurnitureRest::Library(GetWorld()).Occupants.RemoveSingleSwap(this);
    State.Phase=0;State.MountComponent=nullptr;State.bMovingSeat=false;ApplyState();ClearFocus();if(Outline)Outline->DestroyComponent();
    if(OutlineLoad)OutlineLoad->CancelHandle();
    if(OutlineMaterial&&Character.IsValid()&&Character->FirstPersonCamera)
        UFPSPostProcessShaderGuardSubsystem::RemoveCameraBlendable(GetWorld(),Character->FirstPersonCamera,OutlineMaterial);
    Super::EndPlay(Reason);
}
