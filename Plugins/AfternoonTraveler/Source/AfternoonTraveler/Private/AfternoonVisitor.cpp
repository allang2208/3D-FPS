#include "AfternoonVisitor.h"
#include "AfternoonTide.h"
#include "Net/UnrealNetwork.h"
#include "GameFramework/GameStateBase.h"
#include "HAL/IConsoleManager.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerStart.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Modules/ModuleManager.h"

IMPLEMENT_MODULE(FDefaultModuleImpl, AfternoonTraveler)

#if !UE_BUILD_SHIPPING
static FAutoConsoleCommandWithWorldAndArgs GAfternoonTide(
    TEXT("Afternoon.Tide"),TEXT("1: Star reveal on the plaza host. 0: reset to everyday form."),
    FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args,UWorld* World)
    {
        if (!World || !World->IsGameWorld() || World->GetNetMode()==NM_Client) return;
        for (TActorIterator<AAfternoonVisitor> It(World);It;++It)
            It->RequestTide(Args.IsEmpty() || Args[0]!=TEXT("0"));
    }));
#endif

void AAfternoonVisitor::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& Props) const
{
    Super::GetLifetimeReplicatedProps(Props);
    TArray<FLifetimeProperty>& OutLifetimeProps=Props;
    DOREPLIFETIME(AAfternoonVisitor,TideEpoch);
}
void AAfternoonVisitor::RequestTide(bool bEnabled)
{
    if (!HasAuthority() || (TideEpoch>=0.)==bEnabled) return;
    const auto* GS=GetWorld()->GetGameState();
    TideEpoch=bEnabled?(GS?GS->GetServerWorldTimeSeconds():GetWorld()->GetTimeSeconds())+.45:-1.;
    ForceNetUpdate();
    ReceiveTide();
}
void AAfternoonVisitor::ReceiveTide()
{
    if (!bReady || GetNetMode()==NM_DedicatedServer) return;
    // Replication can coalesce 0 -> 1 into a new epoch with no intervening
    // reset on a client. Never reuse a finished take or its pending callbacks.
    if (Tide && Tide->Matches(TideEpoch)) return;
    if (Tide)
    {
        Tide->ResetForm(*this);
        Tide=nullptr;
    }
    if (TideEpoch<0.) return;
    Tide=NewObject<UAfternoonTide>(this);
    Tide->Prepare(*this,TideEpoch);
}
bool AAfternoonVisitor::IsInTide() const { return Tide && Tide->Active(); }
int32 AAfternoonVisitor::GetTidePoseFrame() const { return IsInTide()?Tide->PoseFrame():INDEX_NONE; }

namespace AfternoonAssets
{
const FSoftObjectPath Suit(TEXT("/Game/Characters/Afternoon/Garments/R15/SK_Afternoon_Traveler_Carry_Kaitlin.SK_Afternoon_Traveler_Carry_Kaitlin"));
const FSoftObjectPath Visor(TEXT("/Game/Characters/Afternoon/Heads/R14/SK_Afternoon_Hood_Wisp_Kaitlin.SK_Afternoon_Hood_Wisp_Kaitlin"));
const FSoftObjectPath Idle(TEXT("/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_abf5f26d70_J_MM_Idle.K_abf5f26d70_J_MM_Idle"));
const FName Mood(TEXT("Emotion")), OldMood(TEXT("PreviousEmotion")), Mix(TEXT("EmotionBlend"));
}

bool UAfternoonPlaza::DoesSupportWorldType(EWorldType::Type Type) const
{
    return Type == EWorldType::Game || Type == EWorldType::PIE;
}

void UAfternoonPlaza::OnWorldBeginPlay(UWorld& World)
{
    Super::OnWorldBeginPlay(World);
    if (World.GetNetMode()==NM_Client || UGameplayStatics::GetCurrentLevelName(&World,true)!=TEXT("DayNight_Lighting")) return;
    if (TActorIterator<AAfternoonVisitor>(&World)) return;
    for (TActorIterator<APlayerStart> It(&World); It; ++It)
    {
        const FRotator Heading(0.,It->GetActorRotation().Yaw,0.);
        const FRotationMatrix Frame(Heading);
        const FVector Start=It->GetActorLocation();
        // Keep the forward firing line and the chest on the right clear.
        for (const FVector2D Offset : {FVector2D(330.,-232.),FVector2D(275.,-262.),FVector2D(290.,-178.)})
        {
            const FVector Anchor=Start+Frame.GetUnitAxis(EAxis::X)*Offset.X+Frame.GetUnitAxis(EAxis::Y)*Offset.Y;
            FHitResult Hit;
            FCollisionQueryParams Query(SCENE_QUERY_STAT(AfternoonPlaza),false,*It);
            const FCollisionObjectQueryParams Static(ECC_WorldStatic);
            if (!World.LineTraceSingleByObjectType(Hit,Anchor+FVector(0,0,12),Anchor-FVector(0,0,290),Static,Query)
                || Hit.ImpactNormal.Z<.91 || Hit.bStartPenetrating || FMath::Abs(Hit.ImpactPoint.Z-Start.Z)>177.) continue;
            const FVector Foot=Hit.ImpactPoint+FVector(0,0,.32);
            if (World.OverlapBlockingTestByChannel(Foot+FVector(0,0,96),FQuat::Identity,ECC_Pawn,
                FCollisionShape::MakeCapsule(37.f,88.f),Query)) continue;
            FActorSpawnParameters Params;
            Params.OverrideLevel=World.PersistentLevel;
            Params.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
            auto* Visitor=World.SpawnActor<AAfternoonVisitor>(Foot,FRotator(0.,(Start-Foot).Rotation().Yaw,0.),Params);
            if (Visitor)
            {
                UE_LOG(LogTemp,Display,TEXT("AFTERNOON_PLAZA anchored %s yaw %.1f spawn %s tile %s"),*Foot.ToString(),Visitor->GetActorRotation().Yaw,*Start.ToString(),*GetNameSafe(Hit.GetActor()));
                return;
            }
        }
    }
    UE_LOG(LogTemp,Warning,TEXT("AFTERNOON_PLAZA No clear paving at PlayerStart"));
}

AAfternoonVisitor::AAfternoonVisitor()
{
    PrimaryActorTick.bCanEverTick=true;
    PrimaryActorTick.bStartWithTickEnabled=false;
    bReplicates=true;
    bNetLoadOnClient=false;
    // A 4 m margin outside visual culling for async preparation on re-entry.
    SetNetCullDistanceSquared(4200.f*4200.f);
    // Static plaza resident. Changes to the replicated take call ForceNetUpdate.
    SetNetUpdateFrequency(5.f);
    SetMinNetUpdateFrequency(1.f);
    SetReplicateMovement(false);
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("PlazaAnchor")));
    Outfit=CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Traveler"));
    Outfit->SetupAttachment(RootComponent);
    Outfit->SetRelativeRotation(FRotator(0.,-90.,0.));
    Hood=CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Hood"));
    Hood->SetupAttachment(Outfit);
    Tags.Add(TEXT("GodSpace.Afternoon"));
    for (USkeletalMeshComponent* Part : {Outfit.Get(),Hood.Get()})
    {
        Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Part->SetGenerateOverlapEvents(false);
        Part->SetCanEverAffectNavigation(false);
        Part->SetReceivesDecals(false);
        Part->SetCullDistance(3800.f);
        Part->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
        Part->SetVisibility(false);
    }
}

void AAfternoonVisitor::BeginPlay()
{
    Super::BeginPlay();
    if (GetNetMode()==NM_DedicatedServer) return;
#if WITH_EDITOR
    FString Slot;
    bReview=GetWorld()->WorldType==EWorldType::Game && GetNetMode()==NM_Standalone
        && FParse::Param(FCommandLine::Get(),TEXT("AfternoonMotionReview"))
        && FParse::Value(FCommandLine::Get(),TEXT("ColdSteelProfile="),Slot)
        && Slot.StartsWith(TEXT("AfternoonAudit_"));
#endif
    Request=UAssetManager::GetStreamableManager().RequestAsyncLoad(
        TArray<FSoftObjectPath>{AfternoonAssets::Suit,AfternoonAssets::Visor,AfternoonAssets::Idle},
        FStreamableDelegate::CreateUObject(this,&AAfternoonVisitor::Assemble));
}

void AAfternoonVisitor::EndPlay(const EEndPlayReason::Type Reason)
{
    bReady=false;
    if (Tide) { Tide->Stop(); Tide=nullptr; }
    if (PoseUpdated.IsValid() && Outfit)
    {
        Outfit->UnregisterOnBoneTransformsFinalizedDelegate(PoseUpdated);
        PoseUpdated.Reset();
    }
    if (Request) { Request->CancelHandle(); Request.Reset(); }
    Super::EndPlay(Reason);
}

void AAfternoonVisitor::Assemble()
{
    using namespace AfternoonAssets;
    USkeletalMesh* BodyMesh=Cast<USkeletalMesh>(Suit.ResolveObject());
    USkeletalMesh* HeadMesh=Cast<USkeletalMesh>(Visor.ResolveObject());
    UAnimSequence* IdleClip=Cast<UAnimSequence>(Idle.ResolveObject());
    if (!BodyMesh || !HeadMesh || !IdleClip || BodyMesh->GetSkeleton()!=HeadMesh->GetSkeleton())
    {
        UE_LOG(LogTemp,Error,TEXT("AFTERNOON_PLAZA missing/incompatible %s %s %s"),*GetNameSafe(BodyMesh),*GetNameSafe(HeadMesh),*GetNameSafe(IdleClip));
        return;
    }
    Outfit->SetSkeletalMeshAsset(BodyMesh);
    Hood->SetSkeletalMeshAsset(HeadMesh);
    Hood->SetLeaderPoseComponent(Outfit);
    const int32 WeatherIndex=Hood->GetMaterialIndex(TEXT("Weather"));
    if (WeatherIndex==INDEX_NONE) { UE_LOG(LogTemp,Error,TEXT("AFTERNOON_PLAZA missing Weather"));return; }
    Weather=Hood->CreateDynamicMaterialInstance(WeatherIndex);
    if (!Weather) return;
    // The hub uses perpetual noon exposure. Preserve detail in the sky and boat
    // without changing the shared presets or the world's lighting.
    Weather->SetScalarParameterValue(TEXT("Glow"),.33f);
    Weather->SetScalarParameterValue(TEXT("Hologram"),.22f);
    Outfit->AnimationData.AnimToPlay=IdleClip;
    Outfit->AnimationData.bSavedLooping=true;
    Outfit->SetAnimInstanceClass(UAfternoonIdle::StaticClass());
    if (auto* Anim=Cast<UAfternoonIdle>(Outfit->GetAnimInstance()))
    {
        Anim->SetAnimationAsset(IdleClip,true,1.f);
        Anim->SetPlaying(true);
    }
    else { UE_LOG(LogTemp,Error,TEXT("AFTERNOON_PLAZA missing idle anim instance"));return; }
    Satchel.Bind(*Outfit);
    PoseUpdated=Outfit->RegisterOnBoneTransformsFinalizedDelegate(
        FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateUObject(this,&AAfternoonVisitor::OnPoseReady));
    Outfit->AddTickPrerequisiteActor(this);
    Outfit->SetVisibility(true,true);
    SetActorTickEnabled(true);
    bReady=true;
    if (TideEpoch>=0.) ReceiveTide();
    UE_LOG(LogTemp,Display,TEXT("AFTERNOON_PLAZA ready hood=%s outfit=%s idle=%s length=%.3f slot=%d"),
        *HeadMesh->GetName(),*BodyMesh->GetName(),*IdleClip->GetName(),IdleClip->GetPlayLength(),WeatherIndex);
}

void AAfternoonVisitor::Greet()
{
    if (IsInTide()) return;
    WaveTime=0.f;
    GreetDelay=11.f;
    ShowWeather(EAfternoonSky::Joy,4.8f);
}

void AAfternoonVisitor::OnPoseReady()
{
    if (bReady && PoseDelta>0.f) Satchel.Advance(*Outfit,PoseDelta);
}

void AAfternoonVisitor::ShowWeather(EAfternoonSky Emotion,float Duration)
{
    if (IsInTide()) return;
    Override=Emotion;
    OverrideTime=FMath::Clamp(Duration,0.f,120.f);
}

void AAfternoonVisitor::UpdateReaction(float Dt)
{
    using namespace AfternoonAssets;
    const auto* GI=GetGameInstance();
    APlayerController* PC=GI?GI->GetFirstLocalPlayerController(GetWorld()):nullptr;
    const APawn* Viewer=PC ? PC->GetPawn() : nullptr;
    FVector Local=Viewer ? GetActorTransform().InverseTransformPosition(Viewer->GetActorLocation()) : FVector(-1.e4,0.,0.);
    const float Dist=float(Local.Size2D());
    bool Interested=Dist<525.f && Local.X>0.f;
    FVector2D Target=FVector2D::ZeroVector;
    if (Interested)
    {
        const FVector Eye=GetActorTransform().InverseTransformPosition(Viewer->GetPawnViewLocation());
        Target.X=FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(Eye.Y,Eye.X)),-32.,32.);
        Target.Y=FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(Eye.Z-155.,FMath::Max(42.,Eye.Size2D()))),-13.,15.);
    }
    GreetDelay=FMath::Max(0.f,GreetDelay-Dt);
    OverrideTime=FMath::Max(0.f,OverrideTime-Dt);
    WaveTime+=Dt;
    BreathTime=FMath::Fmod(BreathTime+Dt,120.f);
    if (!bClose && Interested && Dist<270.f && GreetDelay<=0.f) Greet();
    if (Dist>350.f || !Interested) bClose=false;
    else if (Dist<270.f) bClose=true;
    Attention=Interested ? Attention+Dt : 0.f;
    const EAfternoonSky Desired=OverrideTime>0.f ? Override :
        ((Interested && Attention<3.4f) ? EAfternoonSky::Wonder : EAfternoonSky::Calm);
    if (Shown!=Desired && Blend>=1.f)
    {
        Weather->SetScalarParameterValue(OldMood,float(Shown));
        Weather->SetScalarParameterValue(Mood,float(Desired));
        Shown=Desired;Blend=0.f;
    }
    if (Blend<1.f)
    {
        Blend=FMath::Min(1.f,Blend+Dt*1.45f);
        Weather->SetScalarParameterValue(Mix,Blend);
    }
    Look=FMath::Lerp(Look,Target,1.-FMath::Exp(-4.8*Dt));
    const float Lean=Shown==EAfternoonSky::Wonder ? 8.f : Shown==EAfternoonSky::Sadness ? -4.f : 0.f;
    Tilt=FMath::FInterpTo(Tilt,Lean,Dt,3.6f);
    const float Dip=Shown==EAfternoonSky::Sadness ? 11.f : Shown==EAfternoonSky::Anger ? 5.f : 0.f;
    Nod=FMath::FInterpTo(Nod,Dip,Dt,3.6f);
}

void AAfternoonVisitor::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (!bReady) return;
#if WITH_EDITOR
    if (bReview)
    {
        ReviewTick();
        DeltaSeconds=1.f/24.f;
    }
#endif
    PoseDelta=DeltaSeconds;
    if (Tide && TideEpoch>=0. && Tide->Advance(*this)) return;
    UpdateReaction(FMath::Min(DeltaSeconds,.12f));
}
