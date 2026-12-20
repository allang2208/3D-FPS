#include "FPSPlayerBodyComponent.h"
#include "FPSBodyEquipmentPrivate.h"
#include "../WorldGeneration/VillageOilCarry.h"
#include "FPSBodyHighlandMotion.h"
#include "../Weapons/BeiweiSwordTrailComponent.h"
#include "../Weapons/HighlandRidgeGatherComponent.h"
#include "../Movement/FPSFurnitureRestComponent.h"
#include "../Movement/HorseRiderComponent.h"
#include "../Building/FPSForgeWorkComponent.h"
#include "../Items/FPSPotionUseComponent.h"
#include "../Weapons/Unarmed/FPSUnarmedIdleComponent.h"
#include "../Weapons/WeaponBipodDeploymentComponent.h"
#include "../Weapons/Bow/BowWeaponComponent.h"
#include "../Weapons/Bow/BowScopeOptics.h"
#include "../Weapons/Staff/StaffWeaponComponent.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../UI/FPSPerformanceMetrics.h"
#include "FPSPlayerBodyAnimInstance.h"
#include "../Combat/RangedAttackQuery.h"
#include "FPSBodyWeaponMeshComponent.h"
#include "UObject/ConstructorHelpers.h"
#include "FPSBodyKukriMotion.h"
#include "FPSBodyKukriRifts.h"
#include "FPSPlayerBodyPoses.h"
#include "../FPSGAMECharacter.h"
#include "../Movement/FPSTraversalComponent.h"
#include "../Weapons/RuneSwordComponent.h"
#include "../Weapons/WeaponGripProfile.h"
#include "../Weapons/Kukri/KukriWeaponComponent.h"
#include "../Weapons/PistolDualWieldComponent.h"
#include "../Production/ProductionToolComponent.h"
#include "../Fishing/FishingComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StreamableManager.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Net/UnrealNetwork.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

#include "HAL/IConsoleManager.h"

namespace FPSPlayerBodyDiagnostics
{
/** Runtime switch for the world-space player body. 0 hides the third-person body
 *  mesh, the world weapon copies, the attachment copies and the outfit meshes, so the
 *  cost of the feature can be measured in a live session without a rebuild. Read at
 *  use sites rather than mirrored into a member, because a console variable set from
 *  the command line lands after the world has already been initialised. */
static int32 GWorldBodyVisible = 1;
static void OnWorldBodyVisibleChanged(IConsoleVariable* /*Variable*/);
static FAutoConsoleVariableRef CVarWorldBodyVisible(
    TEXT("fps.body.WorldBody"),
    GWorldBodyVisible,
    TEXT("1 = draw the third-person player body and its world equipment copies (default).\n")
    TEXT("0 = hide them. Runtime switch for measuring the feature's frame cost; the\n")
    TEXT("body mesh stays resident so toggling back is instant."),
    ECVF_Default);
static void OnWorldBodyVisibleChanged(IConsoleVariable*)
{
    // Apply at once instead of waiting for the 0.2 s visibility refresh, so the effect
    // of toggling in a live session is immediate.
    if(!GEngine)return;
    for(const FWorldContext& Context:GEngine->GetWorldContexts())
        if(UWorld* World=Context.World())
            for(TActorIterator<AFPSGAMECharacter> It(World);It;++It)
                if(auto* Body=It->FindComponentByClass<UFPSPlayerBodyComponent>())
                    Body->ApplyWorldBodyVisibility();
}

/** Diagnostic isolation for hitch captures: hides the body for the whole session.
 *  Distinct from GWorldBodyVisible, which is a live toggle. */
static int32 GWorldBodySuppress = 0;
static FAutoConsoleVariableRef CVarWorldBodySuppress(
    TEXT("fps.body.WorldBodySuppress"),
    GWorldBodySuppress,
    TEXT("1 = never build the world body at all, for isolation captures. Default 0.\n")
    TEXT("Must be set on the command line, since it is read once during initialisation."),
    ECVF_Default);
/** 阴影开关。第一人称下可见的身体与世界装备副本都带 OwnerNoSee + bCastHiddenShadow，
 *  也就是「看不见但仍然渲染阴影深度」。这几个网格 LOD0 加起来近 40 万三角面，
 *  每帧都要为 VSM/CSM 再走一遍深度 pass。此开关用于把这部分成本单独摘出来量。 */
static int32 GWorldBodyShadow = 1;
static void OnWorldBodyShadowChanged(IConsoleVariable* /*Variable*/);
static FAutoConsoleVariableRef CVarWorldBodyShadow(
    TEXT("fps.body.WorldBodyShadow"),
    GWorldBodyShadow,
    TEXT("1 = the player body and its world equipment copies cast shadows (default).\n")
    TEXT("0 = stop them casting. They are already invisible in first person, so this\n")
    TEXT("only removes their shadow-map depth pass. Runtime switch for A/B measurement."),
    ECVF_Default);
static void OnWorldBodyShadowChanged(IConsoleVariable*)
{
    if(!GEngine)return;
    for(const FWorldContext& Context:GEngine->GetWorldContexts())
        if(UWorld* World=Context.World())
            for(TActorIterator<AFPSGAMECharacter> It(World);It;++It)
                if(auto* Body=It->FindComponentByClass<UFPSPlayerBodyComponent>())
                    Body->ApplyWorldBodyShadow();
}
static int32 GFirstPersonShadowOpt = 1;
static FAutoConsoleVariableRef CVarFirstPersonShadowOpt(
    TEXT("fps.body.FirstPersonShadowOpt"),
    GFirstPersonShadowOpt,
    TEXT("1 = in local first-person view, rasterize the invisible 3P body/outfits at LOD2 for shadow depth and skip hidden shadows on fine weapon sub-attachments (default).\n")
    TEXT("0 = keep full LOD0 hidden shadow depth on all 3P parts."),
    FConsoleVariableDelegate::CreateStatic(&OnWorldBodyShadowChanged),
    ECVF_Default);
}

bool FPSBodyEquipment::FirstPersonShadowOptEnabled()
{
    return FPSPlayerBodyDiagnostics::GFirstPersonShadowOpt != 0;
}

bool FPSPlayerBodyWorldBodySuppressed()
{
    return FPSPlayerBodyDiagnostics::GWorldBodySuppress != 0;
}

bool FPSPlayerBodyWorldBodyHidden()
{
    return FPSPlayerBodyDiagnostics::GWorldBodyVisible == 0;
}

bool FPSPlayerBodyWorldBodyShadowEnabled()
{
    return FPSPlayerBodyDiagnostics::GWorldBodyShadow != 0;
}

bool UFPSPlayerBodyComponent::ShouldWorldBodyCastShadow() const
{
    // The diagnostic shadow switch controls the local first-person body only.
    const bool FirstPersonOwner=Character.IsValid()&&Character->IsLocallyControlled()&&!IsThirdPersonViewEnabled();
    return !IsWorldBodyPresentationHidden()&&(!FirstPersonOwner||FPSPlayerBodyWorldBodyShadowEnabled());
}

bool UFPSPlayerBodyComponent::UsesWarhammerFirstPersonPass() const
{
    if(!Character.IsValid()||!Character->IsLocallyControlled()||IsThirdPersonViewEnabled()||IsDeathViewActive())return false;
    const auto* Tool=Character->FindComponentByClass<UProductionToolComponent>();
    return Tool&&Tool->IsEquipped()&&Tool->Kind==TEXT("warhammer");
}

void UFPSPlayerBodyComponent::SetMirrorReflectionActive(bool bActive)
{
    if(bMirrorReflectionActive==bActive)return;
    bMirrorReflectionActive=bActive;
    ApplyWorldBodyShadow();
}

void UFPSPlayerBodyComponent::SetRoomMirrorSource(UActorComponent* Source, bool bActive)
{
    ActiveRoomMirrors.RemoveAll([Source](const auto& Entry){ return !Entry.IsValid() || Entry.Get()==Source; });
    if(bActive && IsValid(Source))ActiveRoomMirrors.Add(Source);
    SetMirrorReflectionActive(!ActiveRoomMirrors.IsEmpty());
}

void UFPSPlayerBodyComponent::ApplyWorldBodyShadow()
{
    if(!Character.IsValid())return;
    const bool bCast=ShouldWorldBodyCastShadow();
    FPSBodyEquipment::ApplyShadowFlags(GetBodyMesh(),bCast&&!bInitialAppearancePending);
    for(const TObjectPtr<USkeletalMeshComponent>& Outfit:OutfitMeshes)
        FPSBodyEquipment::ApplyShadowFlags(Outfit,bCast&&!bInitialAppearancePending);
    for(const TObjectPtr<UStaticMeshComponent>& Outfit:OutfitStaticMeshes)
        FPSBodyEquipment::ApplyShadowFlags(Outfit,bCast&&!bInitialAppearancePending);
    // In local 1P when the 3P body is actually hidden from the owner (bOwnerNoSee=true; e.g. NOT
    // 1P horse-riding saddle-hands view where the 3P body is directly visible), dropping hidden shadow
    // casters to LOD2 cuts VSM shadow skinning/rasterization ~4-8x with identical ground silhouette.
    const auto* BodyMesh=GetBodyMesh();
    const bool bOwnerHidden=BodyMesh&&BodyMesh->bOwnerNoSee;
    const bool bFirstPersonHiddenShadowOpt=bCast&&!bInitialAppearancePending
        &&FPSBodyEquipment::FirstPersonShadowOptEnabled()
        &&Character->IsLocallyControlled()&&bOwnerHidden&&!IsThirdPersonViewEnabled()&&!IsDeathViewActive()
        &&!bMirrorReflectionActive;
    auto ApplyHiddenShadowLOD=[bFirstPersonHiddenShadowOpt](USkeletalMeshComponent* Mesh)
    {
        if(!Mesh)return;
        if(Mesh->ComponentHasTag(TEXT("OutfitRobeDrape"))&&!Mesh->IsClothingSimulationSuspended())return;
        int32 DesiredForcedLOD=0;
        if(bFirstPersonHiddenShadowOpt)
        {
            const int32 NumLODs=Mesh->GetNumLODs();
            // SetForcedLOD uses 1-based indexing (0=auto, 1=LOD0, 2=LOD1, 3=LOD2).
            DesiredForcedLOD=NumLODs>=3?3:(NumLODs>=2?2:0);
        }
        if(Mesh->GetForcedLOD()!=DesiredForcedLOD)Mesh->SetForcedLOD(DesiredForcedLOD);
    };
    ApplyHiddenShadowLOD(GetBodyMesh());
    ApplyHiddenShadowLOD(HeadMesh.Get());
    ApplyHiddenShadowLOD(Cast<USkeletalMeshComponent>(HeadEquipment.Get()));
    for(const TObjectPtr<USkeletalMeshComponent>& Outfit:OutfitMeshes)ApplyHiddenShadowLOD(Outfit.Get());
    // Weapons use the same policy plus traversal / per-hand occupancy.
    UpdateWorldWeaponPresentation();
    UpdateAppearanceVisibility();
    // VSM keeps this representation's shadow on the world, but excludes it
    // from FirstPerson pixels. A hidden world hand must not shadow the native
    // FPS palm at the same grip position. Ordinary environment shadows remain.
    const auto ShadowType=UsesWarhammerFirstPersonPass()?EFirstPersonPrimitiveType::WorldSpaceRepresentation:EFirstPersonPrimitiveType::None;
    const auto SetShadowRole=[ShadowType](UPrimitiveComponent* Mesh)
    {
        if(Mesh&&Mesh->FirstPersonPrimitiveType!=ShadowType)Mesh->SetFirstPersonPrimitiveType(ShadowType);
    };
    SetShadowRole(GetBodyMesh());
    for(auto Outfit:OutfitMeshes)SetShadowRole(Outfit);
    for(auto Outfit:OutfitStaticMeshes)SetShadowRole(Outfit);
    for(auto Weapon:WorldWeapons)SetShadowRole(Weapon);
    for(auto Part:WorldParts)SetShadowRole(Part);
    for(auto Prop:WorldReloadProps)SetShadowRole(Prop);
}

void UFPSPlayerBodyComponent::ApplyWorldBodyVisibility()
{
    // Equipment is handled separately with its hand-occupancy rules; never briefly
    // unhide a stowed weapon here before hiding it again later in the same frame.
    const bool bHidden=IsWorldBodyPresentationHidden()||bInitialAppearancePending;
    TArray<UPrimitiveComponent*> Targets;
    if(auto* Body=GetBodyMesh())Targets.Add(Body);
    // These arrays hold TObjectPtr, so the element type must be spelled out rather than
    // deduced with auto*.
    for(const TObjectPtr<USkeletalMeshComponent>& Outfit:OutfitMeshes)if(Outfit)Targets.Add(Outfit.Get());
    for(const TObjectPtr<UStaticMeshComponent>& Outfit:OutfitStaticMeshes)if(Outfit)Targets.Add(Outfit.Get());

    for(UPrimitiveComponent* Target:Targets)
    {
        if(Target->IsVisible()==bHidden)Target->SetVisibility(!bHidden);
        if(Target->bHiddenInGame!=bHidden)Target->SetHiddenInGame(bHidden);
    }
    // Other players and hidden-shadow passes still consume bone transforms.
    // Only a body excluded from both rendering and shadows can skip the refresh.
    if(auto* Body=GetBodyMesh())
    {
        const bool bDrawn=!bHidden&&Character.IsValid()&&(!Character->IsLocallyControlled()||IsThirdPersonViewEnabled()
            ||ShouldWorldBodyCastShadow()||(FirstPersonLowerBody&&ShouldShowFirstPersonLowerBody()));
        // The first head CopyPose must run while the assembly is still hidden.
        const auto Wanted=(bDrawn||bInitialAppearancePending)?EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones
                                :EVisibilityBasedAnimTickOption::AlwaysTickPose;
        if(Body->VisibilityBasedAnimTickOption!=Wanted)Body->VisibilityBasedAnimTickOption=Wanted;
    }
    // Apply each primitive's final shadow state, including stowed equipment.
    ApplyWorldBodyShadow();
    UpdateAppearanceFallbackVisibility();
    UpdateFirstPersonLowerBodyVisibility();
}

UFPSPlayerBodyComponent::UFPSPlayerBodyComponent()
{
    PrimaryComponentTick.bCanEverTick=true;
    PrimaryComponentTick.TickGroup=TG_PostUpdateWork;
    SetIsReplicatedByDefault(true);
    // One small, complete mesh is held by the class before pawns enter the world.
    // The selected MetaHuman face/hair never becomes a prerequisite for visibility.
    static ConstructorHelpers::FObjectFinder<USkeletalMesh> Fallback(TEXT("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple.SKM_Manny_Simple"));
    InitialAppearanceFallbackAsset=Fallback.Object;
}
void UFPSPlayerBodyComponent::BeginPlay()
{
    Super::BeginPlay();Character=Cast<AFPSGAMECharacter>(GetOwner());
    if(!Character.IsValid()||!GetWorld()->IsGameWorld()||GetWorld()->WorldType==EWorldType::GamePreview)
    {SetComponentTickEnabled(false);return;}
    AddTickPrerequisiteActor(Character.Get());
    if(auto* Sword=Character->FindComponentByClass<URuneSwordComponent>())AddTickPrerequisiteComponent(Sword);
    if(auto* Kukri=Character->FindComponentByClass<UKukriWeaponComponent>())AddTickPrerequisiteComponent(Kukri);
    if(auto* Bow=Character->FindComponentByClass<UBowWeaponComponent>())AddTickPrerequisiteComponent(Bow);
    if(auto* Staff=Character->FindComponentByClass<UStaffWeaponComponent>())AddTickPrerequisiteComponent(Staff);
    if(auto* Tool=Character->FindComponentByClass<UProductionToolComponent>())AddTickPrerequisiteComponent(Tool);
    if(auto* Fish=Character->FindComponentByClass<UFishingComponent>())AddTickPrerequisiteComponent(Fish);
    if(auto* Dual=Character->DualPistols.Get())AddTickPrerequisiteComponent(Dual);
    if(auto* Potion=Character->FindComponentByClass<UFPSPotionUseComponent>())AddTickPrerequisiteComponent(Potion);
    if(auto* Hands=Character->FindComponentByClass<UFPSUnarmedIdleComponent>())AddTickPrerequisiteComponent(Hands);
    if(auto* Bipod=Character->FindComponentByClass<UWeaponBipodDeploymentComponent>())AddTickPrerequisiteComponent(Bipod);
    FString Json;
    if(FFileHelper::LoadFileToString(Json,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData/player_body.json"))))
        FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json),Configuration);
    if(!Configuration.IsValid())
    {UE_LOG(LogTemp,Error,TEXT("PlayerBody: missing Content/ColdSteelData/player_body.json"));SetComponentTickEnabled(false);return;}
    InitializeBodyConfigurations();
    if(GetNetMode()!=NM_DedicatedServer)
    {
        bInitialAppearancePending=true;
        InitializeDeathPresentation();InitializeBody();
    }
}
void UFPSPlayerBodyComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    if(ObserverKukriRifts){ObserverKukriRifts->Clear(GetOwner());ObserverKukriRifts.Reset();}
    if(BeiweiWorldTrail){GetOwner()->RemoveInstanceComponent(BeiweiWorldTrail);BeiweiWorldTrail->DestroyComponent();BeiweiWorldTrail=nullptr;}
    if(WorldSweepTrail){GetOwner()->RemoveInstanceComponent(WorldSweepTrail);WorldSweepTrail->DestroyComponent();WorldSweepTrail=nullptr;}
    if(WorldRidgeGather){WorldRidgeGather->DestroyComponent();WorldRidgeGather=nullptr;}
    ReleaseDeathCamera();
    ClearGunPresentation();
    if(FirstPersonLowerBody){FirstPersonLowerBody->DestroyComponent();FirstPersonLowerBody=nullptr;}
    ClearBow();
    ClearMotion();
    ClearFloatingBook();
    ClearHeadEquipment();
    ++AppearanceRequest;
    if(AppearanceLoad){AppearanceLoad->CancelHandle();AppearanceLoad.Reset();}
    if(HeadMesh&&InitialHeadPoseHandle.IsValid())HeadMesh->UnregisterOnBoneTransformsFinalizedDelegate(InitialHeadPoseHandle);
    InitialHeadPoseHandle.Reset();
    if(InitialAppearanceFallback){InitialAppearanceFallback->DestroyComponent();InitialAppearanceFallback=nullptr;}
    ClearOutfitPresentation();
    if(auto* Profile=EquipmentProfile.Get())Profile->OnChanged.Remove(ProfileChanged);
    Super::EndPlay(Reason);
}
void UFPSPlayerBodyComponent::InitializeBody(bool bRefreshAppearance)
{
    auto* Body=GetBodyMesh();if(!Body)return;
    if(FPSPlayerBodyWorldBodySuppressed())
    {
        UE_LOG(LogTemp,Display,TEXT("PlayerBody: world body suppressed by fps.body.WorldBodySuppress 1 (capture isolation)"));
        SetComponentTickEnabled(false);return;
    }
    InitializeAppearanceFallback();
    const FString MeshPath=Configuration->GetStringField(TEXT("body_mesh"));
    auto* Mesh=LoadObject<USkeletalMesh>(nullptr,*MeshPath);
    if(!Mesh){UE_LOG(LogTemp,Error,TEXT("PlayerBody: cannot load %s"),*MeshPath);return;}
    Body->SetSkeletalMeshAsset(Mesh);
    FallbackPoseSource.Reset();
    // World weapon rigs were authored for Manny's hand axes. Retargeting the
    // body does not change those rigs; convert their mounts to the new bind axes.
    FString ReferencePath;
    if(Configuration->TryGetStringField(TEXT("weapon_pose_reference_mesh"),ReferencePath))
        if(const auto* Reference=LoadObject<USkeletalMesh>(nullptr,*ReferencePath))
        {
            const auto Bind=[](const USkeletalMesh* Asset,FName Bone)
            {
                FTransform Result=FTransform::Identity;const auto& Ref=Asset->GetRefSkeleton();
                for(int32 I=Ref.FindBoneIndex(Bone);I!=INDEX_NONE;I=Ref.GetParentIndex(I))Result=Result*Ref.GetRefBonePose()[I];
                return Result.GetRotation();
            };
            for(int32 I=0;I<2;++I)
            {
                const FName Bone=I==0?TEXT("hand_r"):TEXT("hand_l");
                HandRigOffsets[I]=FTransform(Bind(Mesh,Bone).Inverse()*Bind(Reference,Bone));
            }
        }
    Body->SetRelativeLocation(FVector(0,0,-Character->GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight()));
    Body->SetRelativeRotation(FRotator(0,-90,0));
    Character->CacheInitialMeshOffset(Body->GetRelativeLocation(),Body->GetRelativeRotation());
    Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Body->SetGenerateOverlapEvents(false);
    Body->SetReceivesDecals(false);
    Body->SetOnlyOwnerSee(false);Body->SetOwnerNoSee(true);
    Body->SetCastShadow(true);Body->bCastHiddenShadow=true;
    const bool bHideAssembly=IsWorldBodyPresentationHidden()||bInitialAppearancePending;
    Body->SetVisibility(!bHideAssembly);Body->SetHiddenInGame(bHideAssembly);
    Body->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    Body->SetAnimationMode(EAnimationMode::AnimationBlueprint);
    Body->SetAnimInstanceClass(UFPSPlayerBodyAnimInstance::StaticClass());
    BodyAnimation=Cast<UFPSPlayerBodyAnimInstance>(Body->GetAnimInstance());
    InitializeFurnitureCamera();
    if(BodyAnimation)
    {
        BodyAnimation->Clips.Reset();
        const TArray<TSharedPtr<FJsonValue>>* Scale=nullptr;
        if(Configuration->TryGetArrayField(TEXT("pose_scale"),Scale)&&Scale->Num()==3)
            BodyAnimation->PoseScale=FVector((*Scale)[0]->AsNumber(),(*Scale)[1]->AsNumber(),(*Scale)[2]->AsNumber());
        const TArray<TSharedPtr<FJsonValue>>* Mouth=nullptr;
        if(Configuration->TryGetArrayField(TEXT("consume_mouth_in_head"),Mouth)&&Mouth->Num()==3)
            BodyAnimation->ConsumeMouthInHead=FVector((*Mouth)[0]->AsNumber(),(*Mouth)[1]->AsNumber(),(*Mouth)[2]->AsNumber());
        const TSharedPtr<FJsonObject>* Clips=nullptr;
        if(Configuration->TryGetObjectField(TEXT("clips"),Clips))for(const auto& Pair:(*Clips)->Values)
        {
            // Retired world forge choreography stays on disk for recovery only.
            if(Pair.Key.ToView().StartsWith(TEXT("Forge.")))continue;
            if(auto* Sequence=LoadObject<UAnimSequence>(nullptr,*Pair.Value->AsString()))BodyAnimation->Clips.Add(FName(*Pair.Key),Sequence);
        }
        const bool bLongSwordGrip = !MotionBindings.IsEmpty()
            && MotionBindings[0].Definition.PoseFamily == TEXT("Sword")
            && MotionBindings[0].Mesh.IsValid()
            && MotionBindings[0].Mesh->GripProfile
            && MotionBindings[0].Mesh->GripProfile->Family == TEXT("Sword_LongGrip");
        FPSBodyHighlandMotion::SelectGrip(BodyAnimation->Clips, bLongSwordGrip);
    }
    Body->AddTickPrerequisiteComponent(this);
    BodyPoseFinalizedHandle=Body->RegisterOnBoneTransformsFinalizedDelegate(FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateUObject(this,&ThisClass::OnBodyPoseFinalized));
    if(bRefreshAppearance&&!Character->IsLocallyControlled()&&GetNetMode()!=NM_Standalone)
    {RebuildWeapons(ReplicatedWeapons);ApplyOutfit(ReplicatedOutfit);}
    if(bRefreshAppearance)ApplyAppearance(ReplicatedAppearance);
    InitializeFirstPersonLowerBody();
    ApplyWorldBodyVisibility();
    UpdateOwnerVisibility();
}
USkeletalMeshComponent* UFPSPlayerBodyComponent::GetBodyMesh() const
{return Character.IsValid()?Character->GetMesh():nullptr;}
float UFPSPlayerBodyComponent::ServerClock() const
{
    const auto* World=GetWorld();
    if(const auto* State=World?World->GetGameState():nullptr)return State->GetServerWorldTimeSeconds();
    return World?World->GetTimeSeconds():0.f;
}
void UFPSPlayerBodyComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(UFPSPlayerBodyComponent,ReplicatedState);
    DOREPLIFETIME_CONDITION(UFPSPlayerBodyComponent,bWorkstationIdle,COND_SkipOwner);
    DOREPLIFETIME(UFPSPlayerBodyComponent,ReplicatedWeapons);
    DOREPLIFETIME(UFPSPlayerBodyComponent,ReplicatedOutfit);
    DOREPLIFETIME(UFPSPlayerBodyComponent,ReplicatedAppearance);
    DOREPLIFETIME(UFPSPlayerBodyComponent,Reactions);
}
void UFPSPlayerBodyComponent::SetAuthoritativeState(const FFPSBodyState& State)
{
    if(!GetOwner()->HasAuthority())return;
    bExternalAuthorityState=true;ReplicatedState=State;DisplayState=State;
}
void UFPSPlayerBodyComponent::OnRep_BodyState()
{
    if(!Character.IsValid()||Character->IsLocallyControlled())return;
    // On simulated clients the authority-side receipt timestamp is otherwise
    // unused. Retain a local receipt only for an advancing, continuous S12K laser
    // stream. The first state after joining or swapping gear cannot renew it.
    if(GetNetMode()==NM_Client)
    {
        const bool bSameStream=ReplicatedState.Weapon==TEXT("ue_saiga12k")
            &&DisplayState.Weapon==ReplicatedState.Weapon
            &&!ReplicatedState.WeaponInstance.IsEmpty()
            &&DisplayState.WeaponInstance==ReplicatedState.WeaponInstance
            &&!ReplicatedState.Lasers.IsEmpty()&&!DisplayState.Lasers.IsEmpty();
        const float Step=ReplicatedState.PresentationSampledAt-DisplayState.PresentationSampledAt;
        if(!bSameStream||Step<0.f||Step>.25f)LastPresentationReceivedAt=-100.f;
        else if(Step>0.f)LastPresentationReceivedAt=GetWorld()->GetTimeSeconds();
    }
    DisplayState=ReplicatedState;
}
void UFPSPlayerBodyComponent::BeginWorkstationIdle(AActor* View)
{
    if(!View||!Character.IsValid()||!Character->IsLocallyControlled())return;
    WorkstationView=View;bWorkstationIdle=true;
    if(GetOwner()->HasAuthority())GetOwner()->ForceNetUpdate();else ServerSetWorkstationIdle(true);
    RefreshViewMode();
}
void UFPSPlayerBodyComponent::EndWorkstationIdle(AActor* View)
{
    // A delayed EndPlay from an old view must not release a newly opened one.
    if(!View||WorkstationView!=TWeakObjectPtr<AActor>(View))return;
    WorkstationView.Reset();bWorkstationIdle=false;
    if(GetOwner()->HasAuthority())GetOwner()->ForceNetUpdate();else ServerSetWorkstationIdle(false);
    RefreshViewMode();
}
bool UFPSPlayerBodyComponent::IsWorkstationIdle() const
{return bWorkstationIdle||UFPSForgeWorkComponent::IsWorking(Character.Get());}
void UFPSPlayerBodyComponent::ServerSetWorkstationIdle_Implementation(bool bIdle)
{
    // Cosmetic only: station systems retain their own reach, job and inventory authority.
    bWorkstationIdle=bIdle;GetOwner()->ForceNetUpdate();OnRep_WorkstationIdle();
}
void UFPSPlayerBodyComponent::OnRep_WorkstationIdle()
{RefreshViewMode();}
void UFPSPlayerBodyComponent::SetAuthoritativeEquipment(const TArray<FFPSBodyWeapon>& Weapons,const TArray<FFPSBodyOutfitSlot>& Outfit)
{
    if(!GetOwner()->HasAuthority())return;
    ReplicatedWeapons=Weapons;ReplicatedOutfit=Outfit;
    if(GetNetMode()!=NM_DedicatedServer){RebuildWeapons(Weapons);ApplyOutfit(Outfit);}
    GetOwner()->ForceNetUpdate();
}
void UFPSPlayerBodyComponent::OnRep_Equipment()
{if(GetNetMode()!=NM_DedicatedServer&&Character.IsValid()&&!Character->IsLocallyControlled())RebuildWeapons(ReplicatedWeapons);}
void UFPSPlayerBodyComponent::OnRep_Outfit()
{if(GetNetMode()!=NM_DedicatedServer&&Character.IsValid()&&!Character->IsLocallyControlled())ApplyOutfit(ReplicatedOutfit);}
void UFPSPlayerBodyComponent::RefreshEquipment(){bEquipmentDirty=true;bOutfitDirty=true;}

void UFPSPlayerBodyComponent::UpdateOwnerVisibility()
{
    UFPSPerformanceMetricsSubsystem::CountVisibilityUpdate(this);
    FFPSPerformanceScope PerformanceScope(this,TEXT("PlayerBody.OwnerVisibility"));
    if(!Character.IsValid()||!Character->FirstPersonCamera)return;
    // A network pawn can become locally controlled after BeginPlay.
    InitializeFirstPersonLowerBody();
    const bool bThirdPerson=IsThirdPersonViewEnabled();
    const bool bSaddleHands=UHorseRiderComponent::UsesSaddleHands(Character.Get());
    UpdateWorldOwnerVisibility(!bThirdPerson&&!IsDeathViewActive()&&(!bSaddleHands||bRideEyeOccluded));
    // Compress only the owning pistol viewmodel's rendered depth. Sleeves,
    // bare skin, gloves, optics and dual-wield parts must use the same space;
    // scaling a sleeve alone would reverse its depth order against the hand.
    const bool bPistol=Character->IsLocallyControlled()&&Character->HasInventoryWeapon()&&Character->IsPistolWeapon();
    const auto ViewmodelType=bPistol||UsesWarhammerFirstPersonPass()
        ?EFirstPersonPrimitiveType::FirstPerson:EFirstPersonPrimitiveType::None;
    const auto* Bow=Character->FindComponentByClass<UBowWeaponComponent>();
    const auto* BowOptics=Bow?Bow->ScopeOptics():nullptr;
    const auto ApplyFirstPersonVisibility=[&](USceneComponent* Child,EFirstPersonPrimitiveType PrimitiveType)
    {
        auto* Primitive=Cast<UPrimitiveComponent>(Child);if(!Primitive)return;
        // Ground dressing must not project onto owner hands, sleeves or held parts.
        if(Primitive->bReceivesDecals)Primitive->SetReceivesDecals(false);
        if(BowOptics&&BowOptics->OwnsPrimitive(Primitive))PrimitiveType=EFirstPersonPrimitiveType::FirstPerson;
        if(Primitive->FirstPersonPrimitiveType!=PrimitiveType)Primitive->SetFirstPersonPrimitiveType(PrimitiveType);
        // Every setter below marks the primitive's render state dirty and
        // re-registers it in the shadow scene, so only touch what actually
        // changed: this runs again on every camera update and every 0.2 s.
        // The scope owns its recorded hide request until it releases it. Clearing
        // it here every 0.2 s exposes the rifle/arms for a frame during scoped ADS.
        const bool bHideFromOwner=bThirdPerson||bSaddleHands||IsDeathViewActive()||UFPSFurnitureRestComponent::IsResting(Character.Get())||IsWorkstationIdle()||Character->ScopeHiddenParts.Contains(Primitive)
            ||(BowOptics&&BowOptics->HidesPrimitive(Primitive));
        FPSBodyEquipment::ApplyOwnerVisibilityFlags(Primitive,/*bOnlyOwnerSee=*/true,/*bOwnerNoSee=*/bHideFromOwner);
        FPSBodyEquipment::ApplyShadowFlags(Primitive,false);
        // Owner-only 1P camera viewmodels never belong in the world ray-tracing TLAS/BLAS
        // or GI/DF cache (e.g. 443k-vert SK_LMG201_Cover10 skinning every frame).
        if(Primitive->bVisibleInRayTracing||Primitive->bAffectDynamicIndirectLighting||Primitive->bAffectDistanceFieldLighting)
        {
            Primitive->bVisibleInRayTracing=false;
            Primitive->bAffectDynamicIndirectLighting=false;
            Primitive->bAffectDistanceFieldLighting=false;
            Primitive->MarkRenderStateDirty();
        }
    };
    TArray<USceneComponent*> Children;Character->FirstPersonCamera->GetChildrenComponents(true,Children);
    for(auto* Child:Children)ApplyFirstPersonVisibility(Child,ViewmodelType);
    if(const auto* Traversal=Character->FindComponentByClass<UFPSTraversalComponent>())
    {
        if(auto* Arms=Traversal->GetFirstPersonArms())
        {
            // Traversal anchors FPS hands in world space, so camera descendants
            // alone miss both these arms and their sleeve/glove followers.
            // Keep their render space unchanged even when a pistol is equipped.
            ApplyFirstPersonVisibility(Arms,EFirstPersonPrimitiveType::None);
            Children.Reset();Arms->GetChildrenComponents(true,Children);
            for(auto* Child:Children)ApplyFirstPersonVisibility(Child,EFirstPersonPrimitiveType::None);
        }
    }
    // Reapply visibility and the remote/hidden-shadow bone-update policy.
    // fps.body.WorldBody 0 overrides all of it: the switch has to be re-applied here
    // because the world equipment copies are rebuilt behind this path.
    ApplyWorldBodyVisibility();
}
void UFPSPlayerBodyComponent::TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Tick)
{
    Super::TickComponent(Delta,Type,Tick);if(!Character.IsValid())return;
    if(ObserverKukriRifts)ObserverKukriRifts->Advance(GetWorld()->GetTimeSeconds());
    UpdateReactions();
    const bool Local=GetNetMode()==NM_Standalone||Character->IsLocallyControlled();
    if(Local&&!bExternalAuthorityState)
    {
        DisplayState=SampleLocalState();
        if(DisplayState.Action!=PreviousAction)
        {
            PreviousAction=DisplayState.Action;UnclockedActionStartedAt=ServerClock();

        }
        if(DisplayState.ActionDuration<=0.f)DisplayState.ActionStartedAt=UnclockedActionStartedAt;
        RefreshCountdown-=Delta;
        if(RefreshCountdown<=0.f||bEquipmentDirty)
        {RefreshCountdown=1.0f;CaptureEquipment();bEquipmentDirty=false;}
        CaptureMotion(DisplayState);
        SendBodyPresentation(Delta);
        if(GetOwner()->HasAuthority())ReplicatedState=DisplayState;
    }
    else if(GetOwner()->HasAuthority())
    {
        // 联机：服务端为远端玩家 pawn 组装权威身体态——本地输入路径在服务端不成立，
        // 采样服务端可信事实（CMC 意图位/装备）+ 客户端汇报的离散动作。
        RefreshCountdown-=Delta;
        if(RefreshCountdown<=0.f)
        {
            RefreshCountdown=.1f;
            DisplayState=SampleRemoteAuthorityState();
            if(DisplayState.WeaponInstance!=ReplicatedState.WeaponInstance||DisplayState.OffhandInstance!=ReplicatedState.OffhandInstance)
                bEquipmentDirty=true;
            ReplicatedState=DisplayState;
        }
        RemoteEquipCountdown-=Delta;
        if(RemoteEquipCountdown<=0.f||bEquipmentDirty)
        {RemoteEquipCountdown=1.f;CaptureEquipment();bEquipmentDirty=false;}
    }
    else DisplayState=ReplicatedState;
    if(GetOwner()->HasAuthority())FlushAuthorityGunEvents();
    if(!Local)
    {
        DisplayState=ReplicatedState;
        AdvanceBodyPresentation(DisplayState,ServerClock());
        PresentRecentGunShots(ServerClock());
        PresentRemoteAzureDragon();
    }
    // World-body presentation is independent of the minigame's first-person arms.
    // Keep crouched capsules consistent, and leave death/reaction layers in charge.
    if(IsWorkstationIdle()&&DisplayState.Action!=EFPSBodyAction::Dead)
    {
        const bool Crouched=DisplayState.bCrouched;
        DisplayState=FFPSBodyState();DisplayState.bCrouched=Crouched;
    }
    // Keep weapons stowed through the short return from an interrupted hand pose.
    const float Now=ServerClock();
    struct FBodyOilCache
    {
        TWeakObjectPtr<const AActor> Owner;
        int32 CompCount = INDEX_NONE;
        TWeakObjectPtr<const UVillageOilCarry> Oil;
    };
    // 16 slots support full multiplayer rooms without thrashing; prefer reclaiming stale slots first.
    static FBodyOilCache BodyOilSlots[16];
    static int32 BodyOilNextEvict = 0;
    const AActor* BodyOwner = GetOwner();
    const int32 BodyCompCount = BodyOwner ? BodyOwner->GetComponents().Num() : INDEX_NONE;
    const UVillageOilCarry* Oil = nullptr;
    {
        FBodyOilCache* Slot = nullptr;
        FBodyOilCache* FreeSlot = nullptr;
        for (FBodyOilCache& Candidate : BodyOilSlots)
        {
            const AActor* Existing = Candidate.Owner.Get();
            if (Existing == BodyOwner) { Slot = &Candidate; break; }
            if (!Existing && !FreeSlot) FreeSlot = &Candidate;
        }
        if (!Slot)
        {
            Slot = FreeSlot ? FreeSlot : &BodyOilSlots[BodyOilNextEvict];
            if (!FreeSlot) BodyOilNextEvict = (BodyOilNextEvict + 1) & 15;
            Slot->Owner = BodyOwner;
            Slot->CompCount = INDEX_NONE;
        }
        if (Slot->CompCount != BodyCompCount)
        {
            Slot->CompCount = BodyCompCount;
            Slot->Oil = BodyOwner ? BodyOwner->FindComponentByClass<UVillageOilCarry>() : nullptr;
        }
        Oil = Slot->Oil.Get();
    }
    if(FPSBodyPoses::Traversing(DisplayState.Motion) || (Oil && Oil->Occupied()))
    {WorldWeaponsHiddenUntil=Now+.1f;OffhandWeaponHiddenUntil=Now+.1f;}
    const bool StowableLeft=DisplayState.bDual||DisplayState.bOffhandPistol||
        (BodyAnimation&&FPSBodyKukriMotion::MatchesOffhand(DisplayState,
            BodyAnimation->bOffhandKukriEquipment,BodyAnimation->OffhandKukriEquipmentInstance));
    if(StowableLeft&&DisplayState.Action==EFPSBodyAction::Cast&&DisplayState.Contacts.Channel!=TEXT("StaffCast"))OffhandWeaponHiddenUntil=Now+.1f;
    if(StowableLeft&&DisplayState.Action==EFPSBodyAction::Consume&&DisplayState.ActionWeight>UE_KINDA_SMALL_NUMBER)
    {
        // Cancellation fades the native consume arm out at 10/s. Keep its
        // offhand weapon hidden until that arm has returned from the mouth/food.
        if(DisplayState.ConsumeHands&1)WorldWeaponsHiddenUntil=Now+.1f;
        if(DisplayState.ConsumeHands&2)OffhandWeaponHiddenUntil=Now+.1f;
    }
    VisibilityCountdown-=Delta;
    if(VisibilityCountdown<=0.f){VisibilityCountdown=1.0f;UpdateOwnerVisibility();}
    UpdateFirstPersonLowerBodyVisibility();
    UpdateWorldWeaponPresentation();
    UpdateBow();
    ApplyMotion(Delta);
    PresentGunEvents();
    if(BodyAnimation)
    {
        BodyAnimation->BodyState=DisplayState;BodyAnimation->Clock=ServerClock();
        BodyAnimation->bHasGunAimTarget=DisplayState.bHasGunAimTarget&&DisplayState.Action!=EFPSBodyAction::Dead;
        BodyAnimation->GunAimTarget=DisplayState.GunAimTarget;
        BodyAnimation->Reactions=Reactions;
        const FVector LocalVelocity=Character->GetActorQuat().UnrotateVector(Character->GetVelocity());
        BodyAnimation->Speed=LocalVelocity.Size2D();
        if(BodyAnimation->Speed>3.f)BodyAnimation->Direction=FMath::RadiansToDegrees(FMath::Atan2(LocalVelocity.Y,LocalVelocity.X));
        BodyAnimation->VerticalSpeed=LocalVelocity.Z;BodyAnimation->bFalling=Character->GetCharacterMovement()->IsFalling();
        const FVector Location=!Character->IsLocallyControlled()&&Character->GetMesh()?
            Character->GetMesh()->GetComponentLocation():Character->GetActorLocation();
        const bool HammerSprint=DisplayState.Family==TEXT("Tool")&&DisplayState.Weapon==TEXT("warhammer")&&
            (DisplayState.ActionVariant==TEXT("WarhammerSprintLift")||DisplayState.ActionVariant==TEXT("WarhammerSprintSlam"));
        const bool RidgeDash=FPSBodyHighlandMotion::IsDash(DisplayState);
        const bool ShieldChargeRush=DisplayState.ShieldPose==8&&DisplayState.ShieldPoseProgress>=.20f&&DisplayState.ShieldPoseProgress<=.72f;
        if((HammerSprint||RidgeDash||ShieldChargeRush)&&!BodyAnimation->bFalling&&bHasSprintBodyLocation&&Delta>SMALL_NUMBER)
        {
            // Capsule sweeps and observer network smoothing do not populate
            // locomotion Velocity. Drive both owner and observer feet by travel.
            const FVector Travel=Character->GetActorQuat().UnrotateVector(Location-PreviousSprintBodyLocation);
            const float MaxLegSpeed=ShieldChargeRush?1350.f:1800.f;
            BodyAnimation->Speed=Travel.Size2D()<400.f?FMath::Min(float(Travel.Size2D()/Delta),MaxLegSpeed):0.f;
            if(BodyAnimation->Speed>3.f)BodyAnimation->Direction=FMath::RadiansToDegrees(FMath::Atan2(Travel.Y,Travel.X));
        }
        PreviousSprintBodyLocation=Location;bHasSprintBodyLocation=true;
        if(DisplayState.Action==EFPSBodyAction::Whirlwind&&DisplayState.ActionVariant==TEXT("ZhufengWhirlwind"))
        {
            const float Progress=FPSBodyPoses::Progress(DisplayState,ServerClock());
            BodyAnimation->Speed=Progress<DisplayState.ReleaseFraction?DisplayState.ZhufengForwardSpeed:0.f;
            BodyAnimation->Direction=0.f;
        }
    }
    // Existing component tick only; the readiness check performs no loading or discovery.
    if(bInitialAppearancePending)FinishInitialAppearance();
}
