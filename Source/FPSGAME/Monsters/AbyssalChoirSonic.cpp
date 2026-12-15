#include "AbyssalChoirMatriarch.h"

#include "HandBrainMonster.h"
#include "MonsterAIController.h"
#include "MonsterSpellAim.h"
#include "MonsterTargeting.h"
#include "../Skills/MagicOcclusion.h"
#include "Components/AudioComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Sound/SoundBase.h"

namespace ChoirCall
{
    constexpr TCHAR Shell[] = TEXT("/Game/Monsters/MineZombies/AbyssalChoirMatriarch/Sonic/SM_Choir_Sonic.SM_Choir_Sonic");
    constexpr TCHAR Voice[] = TEXT("/Game/Monsters/M10Mawcrawler/Audio/AudioV1/S_M10_Howl.S_M10_Howl");
    constexpr int32 Releases[] = {66,88,110};
    constexpr float FPS=60.f;
    constexpr float Lock=50.f/FPS;
    constexpr float Travel=60.f/FPS; // 25 metres at the original 25 m/s.
    constexpr float HalfAngle=33.f;
    // Three skinned lip midpoints are within 3 cm of this local origin.
    constexpr float LipForward=282.f;
    constexpr float LipBelowCentre=78.f;
    constexpr float HeightLimit=200.f;

    float Progress(float Age,int32 Index)
    {
        return (Age-Releases[Index]/FPS)/Travel;
    }
}

bool AAbyssalChoirMatriarch::CanCall(APawn* Victim) const
{
    return Now()>=NextCall && Clips.FindRef(TEXT("Sonic_V1")) &&
        FVector::DistSquared2D(GetActorLocation(),Victim->GetActorLocation())>=FMath::Square(500.f) &&
        InRangedArc(Victim,SonicRangeCM+ChoirCall::LipForward,.9f,ChoirCall::LipBelowCentre,ChoirCall::HeightLimit);
}

void AAbyssalChoirMatriarch::AdvanceCall(float Age,float Delta)
{
    using namespace ChoirCall;
    const auto* AI=Cast<AMonsterAIController>(GetController());
    APawn* Focus=AttackTarget.Get();
    if (!AI || !AI->bDecisionEnabled || (!Clock.bAimLocked && !MonsterTargeting::IsLivingOpponent(Focus)))
    {
        Enter(EChoirAction::Free);
        return;
    }
    if (Age<Lock)
    {
        // Predict the first wave's arrival from the mouth, including the
        // remaining animation lead-in. Never follow an occluded target.
        if (MonsterSpellAim::ClearSegment(this,Focus,GetPawnViewLocation(),Focus->GetActorLocation()))
        {
            const FVector Mouth=GetActorLocation()+GetActorForwardVector()*LipForward-FVector(0,0,LipBelowCentre);
            const FVector Aim=MonsterSpellAim::InterceptPoint2D(this,Focus,Mouth,SonicRangeCM/Travel,
                Releases[0]/FPS-Age,SonicRangeCM,850.f,1.f);
            FacePoint(Aim,Delta);
        }
        return;
    }
    if (!Clock.bAimLocked)
    {
        Clock.AimYaw=GetActorRotation().Yaw;
        Clock.AimOrigin=GetActorLocation()+GetActorForwardVector()*LipForward-FVector(0,0,LipBelowCentre);
        Clock.bAimLocked=true;
        ForceNetUpdate();
    }
    const float Previous=LastCallAge;
    LastCallAge=Age;
    if (Age>=Releases[0]/FPS && Previous<=Releases[2]/FPS+Travel)
    {
        const uint16 Serial=Clock.Serial;
        const FVector Origin=Clock.AimOrigin;
        const FVector Forward=FRotator(0,Clock.AimYaw,0).Vector();
        const FVector Chest=Origin-Forward*LipForward;
        const float Cos=FMath::Cos(FMath::DegreesToRadians(HalfAngle));
        TArray<APawn*> Targets;
        MonsterTargeting::GatherAreaOpponents(GetWorld(),Origin,SonicRangeCM+260.f,Targets);
        FCollisionQueryParams Query(SCENE_QUERY_STAT(ChoirCallCover),true,this);
        for (APawn* Pawn : Targets) if (IsValid(Pawn)) Query.AddIgnoredActor(Pawn);
        FHitResult Block;
        const bool bMouthClear=!MagicOcclusion::TraceBlocker(GetWorld(),Chest,Origin,Query,Block,this);
        for (int32 I=0; I<UE_ARRAY_COUNT(Releases); ++I)
        {
            const float To=Progress(Age,I),From=Progress(Previous,I);
            if (To<0.f || From>=1.f) continue;
            // Cover the entire time step, including a frame that spans a whole wave.
            const float Inner=FMath::Max(0.f,From)*SonicRangeCM;
            const float Outer=FMath::Min(1.f,To)*SonicRangeCM;
            const uint8 Bit=uint8(1u<<I);
            for (APawn* Pawn : Targets)
            {
                if (Clock.Serial!=Serial || HardControl()) return;
                if (!MonsterTargeting::IsLivingOpponent(Pawn)) continue;
                const TWeakObjectPtr<APawn> TargetKey(Pawn);
                if ((ReachedByCall.FindRef(TargetKey)&Bit)!=0) continue;
                const FVector At=Pawn->GetActorLocation();
                const FVector Offset=At-Origin;
                const FVector CenterOffset=At-Chest;
                const float DistanceFromMouth=Offset.Size2D();
                const float DistanceFromCenter=CenterOffset.Size2D();
                // Once the first crest has passed, entering the mouth region
                // must not grant an extra contact from that old pulse.
                const bool bCloseSnoutHit = From <= 0.18f
                    && DistanceFromCenter <= LipForward + 95.f
                    && FMath::Abs(CenterOffset.Z) <= HeightLimit
                    && FVector::DotProduct(Forward, CenterOffset.GetSafeNormal2D()) >= Cos;
                const bool bWaveBandHit = DistanceFromMouth<=SonicRangeCM
                    && DistanceFromMouth+40.f>=Inner && DistanceFromMouth-40.f<=Outer
                    && FMath::Abs(Offset.Z)<=HeightLimit
                    && FVector::DotProduct(Forward, Offset.GetSafeNormal2D())>=Cos;
                if (!bWaveBandHit && !bCloseSnoutHit) continue;
                // Commit before damage callbacks. A dodge, block or cover consumes this pulse.
                ReachedByCall.FindOrAdd(TargetKey)|=Bit;
                const FVector OccStart = bCloseSnoutHit ? Chest : Origin;
                if ((!bCloseSnoutHit && !bMouthClear) || MagicOcclusion::TraceBlocker(GetWorld(),OccStart,At,Query,Block,this)) continue;
                UGameplayStatics::ApplyDamage(Pawn,SonicDamage,GetController(),this,UHandBrainMagicDamage::StaticClass());
                if (Clock.Serial!=Serial) return;
            }
        }
    }
    if (Age>=Clock.Duration) Enter(EChoirAction::Free);
}

void AAbyssalChoirMatriarch::GatherSonicAssets(TArray<FSoftObjectPath>& Out)
{
    Out.AddUnique(FSoftObjectPath(ChoirCall::Shell));
    Out.AddUnique(FSoftObjectPath(ChoirCall::Voice));
}

void AAbyssalChoirMatriarch::PrepareSonic()
{
    UStaticMesh* Shape=LoadObject<UStaticMesh>(nullptr,ChoirCall::Shell);
    if (Shape)
    {
        for (int32 I=0;I<UE_ARRAY_COUNT(ChoirCall::Releases);++I)
        {
            auto* Front=NewObject<UStaticMeshComponent>(this);
            Front->SetupAttachment(GetRootComponent());
            Front->SetAbsolute(true,true,true);
            Front->SetStaticMesh(Shape);
            Front->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Front->SetGenerateOverlapEvents(false);
            Front->SetCanEverAffectNavigation(false);
            Front->SetCastShadow(false);
            Front->SetVisibleInRayTracing(false);
            Front->bAffectDistanceFieldLighting=false;
            Front->SetReceivesDecals(false);
            Front->SetCullDistance(8500.f);
            Front->SetVisibility(false);
            Front->RegisterComponent();
            CallFronts.Add(Front);
            CallMaterials.Add(Front->CreateDynamicMaterialInstance(0));
        }
    }
    ThroatLight=NewObject<UPointLightComponent>(this);
    ThroatLight->SetupAttachment(GetMesh(),TEXT("Jaw"));
    ThroatLight->SetCastShadows(false);
    ThroatLight->SetCastVolumetricShadow(false);
    ThroatLight->SetVolumetricScatteringIntensity(0.f);
    ThroatLight->MaxDrawDistance=4500.f;
    ThroatLight->MaxDistanceFadeRange=750.f;
    ThroatLight->SetLightColor(FLinearColor(.045f,.52f,1.f));
    ThroatLight->SetAttenuationRadius(235.f);
    ThroatLight->SetIntensity(0.f);
    ThroatLight->SetVisibility(false);
    ThroatLight->RegisterComponent();

    CallVoice=NewObject<UAudioComponent>(this);
    CallVoice->SetupAttachment(GetMesh(),TEXT("Jaw"));
    CallVoice->bAutoActivate=false;
    CallVoice->bOverrideAttenuation=true;
    CallVoice->AttenuationOverrides.bAttenuate=true;
    CallVoice->AttenuationOverrides.bSpatialize=true;
    CallVoice->AttenuationOverrides.FalloffDistance=2300.f;
    CallVoice->SetSound(LoadObject<USoundBase>(nullptr,ChoirCall::Voice));
    CallVoice->SetVolumeMultiplier(.82f);
    CallVoice->RegisterComponent();
}

void AAbyssalChoirMatriarch::ShowCall(float Age)
{
    if (Age>=Clock.Duration)
    {
        StopCall();
        return;
    }
    if (CallVoice && !bVoiceStarted && Age>=.5f && Age<2.15f)
    {
        bVoiceStarted=true;
        CallVoice->Play(Age-.5f);
    }
    const float Charge=FMath::Square(FMath::Clamp((Age-.2f)/.82f,0.f,1.f))*FMath::Clamp((1.37f-Age)/.3f,0.f,1.f);
    float Brightness=Charge*.44f;
    for (int32 Frame : ChoirCall::Releases)
        Brightness+=FMath::Exp(-FMath::Square((Age*60.f-Frame)/5.f));
    if (ThroatLight)
    {
        ThroatLight->SetVisibility(Brightness>.01f);
        ThroatLight->SetIntensity(4700.f*Brightness);
    }
    for (int32 I=0;I<CallFronts.Num();++I)
    {
        UStaticMeshComponent* Front=CallFronts[I];
        const float P=ChoirCall::Progress(Age,I);
        const bool bShow=Clock.bAimLocked && P>=0.f && P<1.f;
        Front->SetVisibility(bShow);
        if (!bShow) continue;
        Front->SetWorldLocationAndRotation(Clock.AimOrigin,FRotator(0.f,Clock.AimYaw,5.f*FMath::Sin(ChoirCall::Releases[I]*.54f)));
        Front->SetWorldScale3D(FVector(FMath::Max(.14f,SonicRangeCM*P*.01f)));
        if (CallMaterials[I]) CallMaterials[I]->SetScalarParameterValue(TEXT("WaveGain"),5.4f*(1.f-FMath::Pow(P,1.25f)));
    }
}

void AAbyssalChoirMatriarch::StopCall()
{
    for (const auto& Front : CallFronts) if (Front) Front->SetVisibility(false);
    if (ThroatLight) ThroatLight->SetVisibility(false);
    if (CallVoice && bVoiceStarted) CallVoice->FadeOut(.12f,0.f);
    bVoiceStarted=false;
    ReachedByCall.Reset();
}
