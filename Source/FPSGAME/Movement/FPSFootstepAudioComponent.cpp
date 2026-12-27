#include "FPSFootstepAudioComponent.h"
#include "../Water/WaterLocalView.h"
#include "FPSCharacterMovementComponent.h"
#include "../Characters/FPSModularOutfitComponent.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../WorldGeneration/RiverPilotFXSubsystem.h"
#include "AutoFootstepEffectContext.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Components/DynamicMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/StreamableManager.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "PhysicsEngine/PhysicsSettings.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundConcurrency.h"
#include "Kismet/GameplayStatics.h"
#include "GameFramework/PlayerController.h"
#include "Camera/PlayerCameraManager.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "EngineUtils.h"
#include "../WorldGeneration/TemperateHillsWorld.h"

namespace
{
TAutoConsoleVariable<float> CVarArmorFoleyVolume(
    TEXT("fps.audio.ArmorFoleyVolume"),
    1.0f,
    TEXT("Global gain multiplier for Dark Souls 3-style heavy plate armor movement foley (0 disables)."),
    ECVF_Default);

struct FArmorFoleyBankDef
{
    const TCHAR* BankName;
    const TCHAR* Prefix;
    int32 Count;
};

constexpr FArmorFoleyBankDef GArmorFoleyBankDefs[] = {
    {TEXT("ArmorWalk"),   TEXT("SW_ArmorFoley_Walk"),   4},
    {TEXT("ArmorRun"),    TEXT("SW_ArmorFoley_Run"),    4},
    {TEXT("ArmorCrouch"), TEXT("SW_ArmorFoley_Crouch"), 3},
    {TEXT("ArmorLand"),   TEXT("SW_ArmorFoley_Land"),   3},
    {TEXT("ArmorDodge"),  TEXT("SW_ArmorFoley_Dodge"),  3},
};

const TCHAR* const GArmorFoleyRoot = TEXT("/Game/Audio/HeavyArmorFoley20261201");

float HeavyArmorPieceWeight(int32 Slot, FName Definition)
{
    if (Definition.IsNone()) return 0.f;
    static const FName KnightCuirass(TEXT("ue_knight_plate_cuirass"));
    static const FName KnightLegs(TEXT("ue_knight_plate_legs"));
    static const FName KnightBoots(TEXT("ue_knight_plate_boots"));
    static const FName KnightHelmet(TEXT("ue_knight_plate_helmet"));
    static const FName KnightGauntlets(TEXT("ue_knight_plate_gauntlets"));
    static const FName ArcaneCuirass(TEXT("ue_arcane_templar_cuirass"));
    static const FName GuardCuirass(TEXT("ue_priestess_guard_cuirass"));
    static const FName ArcaneLegs(TEXT("ue_arcane_templar_legs"));
    static const FName GuardLegs(TEXT("ue_priestess_guard_legs"));
    static const FName ArcaneBoots(TEXT("ue_arcane_templar_boots"));
    static const FName GuardBoots(TEXT("ue_priestess_guard_boots"));
    static const FName ArcaneHelmet(TEXT("ue_arcane_templar_helmet"));
    static const FName GuardHelmet(TEXT("ue_priestess_guard_helmet"));
    static const FName ArcaneGauntlets(TEXT("ue_arcane_templar_gauntlets"));
    static const FName GuardGauntlets(TEXT("ue_priestess_guard_gauntlets"));
    static const FName ChainmailShirt(TEXT("ue_chainmail_shirt"));
    static const FName ChainmailPants(TEXT("ue_chainmail_pants"));
    static const FName ArmoredBoots(TEXT("ue_armored_boots"));
    static const FName SteelArmet(TEXT("ue_steel_armet"));
    static const FName SteelGauntlets(TEXT("ue_steel_gauntlets"));

    switch (Slot)
    {
    case 7: // 铠甲
        if (Definition == KnightCuirass || Definition == ArcaneCuirass || Definition == GuardCuirass) return 0.42f;
        if (Definition == ChainmailShirt) return 0.32f;
        return 0.f;
    case 15: // 裤子
        if (Definition == KnightLegs || Definition == ArcaneLegs || Definition == GuardLegs) return 0.28f;
        if (Definition == ChainmailPants) return 0.22f;
        return 0.f;
    case 13: // 鞋靴
        if (Definition == KnightBoots || Definition == ArcaneBoots || Definition == GuardBoots) return 0.18f;
        if (Definition == ArmoredBoots)   return 0.14f;
        return 0.f;
    case 1: // 头部
        if (Definition == KnightHelmet || Definition == ArcaneHelmet || Definition == GuardHelmet) return 0.08f;
        if (Definition == SteelArmet)     return 0.08f;
        return 0.f;
    case 3: // 手套
        if (Definition == KnightGauntlets || Definition == ArcaneGauntlets || Definition == GuardGauntlets) return 0.06f;
        if (Definition == SteelGauntlets)  return 0.05f;
        return 0.f;
    default:
        return 0.f;
    }
}

// Physical pools already receive CharacterWater. Thin rain film shares the
// terrain MID across streamed chunks, so a ring also crosses chunk boundaries.
void StampRainFilm(const ATemperateHillsWorld* Hills,const FHitResult& Floor,const FVector& Foot)
{
    if(!Hills||Floor.GetActor()!=Hills)return;
    const auto* Ground=Cast<UDynamicMeshComponent>(Floor.GetComponent());
    auto* Material=Ground?Cast<UMaterialInstanceDynamic>(Ground->GetMaterial(0)):nullptr;
    if(!Material||Material->K2_GetScalarParameterValue(TEXT("Wetness"))<.07f)return;
    static const FName Slots[]={TEXT("RainforestStep0"),TEXT("RainforestStep1"),TEXT("RainforestStep2")};
    int32 Oldest=0;float Time=FLT_MAX;
    for(int32 I=0;I<UE_ARRAY_COUNT(Slots);++I)
    {
        const float Previous=Material->K2_GetVectorParameterValue(Slots[I]).B;
        if(Previous<Time){Oldest=I;Time=Previous;}
    }
    Material->SetVectorParameterValue(Slots[Oldest],FLinearColor(Foot.X,Foot.Y,Hills->GetWorld()->GetTimeSeconds(),1));
}
}

UFPSFootstepAudioComponent::UFPSFootstepAudioComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.TickInterval = 1.f / 30.f;
    PrimaryComponentTick.TickGroup = TG_PostPhysics;
}

bool UFPSFootstepAudioComponent::IsDedicatedServerAudioDisabled() const
{
    if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
    {
        return true;
    }
    if (const UWorld* World = GetWorld())
    {
        if (const UGameInstance* GI = World->GetGameInstance(); GI && GI->IsDedicatedServerInstance())
        {
            return true;
        }
    }
    return false;
}

void UFPSFootstepAudioComponent::RequestHeavyArmorFoleyAssets()
{
    if (ArmorFoleyLoadHandle.IsValid() || !ArmorBanks.IsEmpty())
    {
        return;
    }
    TArray<FSoftObjectPath> Paths;
    Paths.Reserve(20);
    for (const FArmorFoleyBankDef& Def : GArmorFoleyBankDefs)
    {
        for (int32 Index = 1; Index <= Def.Count; ++Index)
        {
            const FString AssetName = FString::Printf(TEXT("%s_%02d"), Def.Prefix, Index);
            Paths.Emplace(FString::Printf(TEXT("%s/%s.%s"), GArmorFoleyRoot, *AssetName, *AssetName));
        }
    }
    const FSoftObjectPath AttPath(FString::Printf(TEXT("%s/ATT_ArmorFoley_3D.ATT_ArmorFoley_3D"), GArmorFoleyRoot));
    const FSoftObjectPath ConPath(FString::Printf(TEXT("%s/CON_ArmorFoley.CON_ArmorFoley"), GArmorFoleyRoot));
    Paths.Add(AttPath);
    Paths.Add(ConPath);

    TWeakObjectPtr<UFPSFootstepAudioComponent> WeakSelf(this);
    ArmorFoleyLoadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(
        Paths,
        FStreamableDelegate::CreateLambda([WeakSelf, AttPath, ConPath]()
        {
            UFPSFootstepAudioComponent* Self = WeakSelf.Get();
            if (!Self || Self->IsDedicatedServerAudioDisabled())
            {
                return;
            }
            for (const FArmorFoleyBankDef& Def : GArmorFoleyBankDefs)
            {
                FFPSFootstepBank& Bank = Self->ArmorBanks.FindOrAdd(FName(Def.BankName));
                Bank.Sounds.Reset();
                for (int32 Index = 1; Index <= Def.Count; ++Index)
                {
                    const FString AssetName = FString::Printf(TEXT("%s_%02d"), Def.Prefix, Index);
                    const FSoftObjectPath WavePath(FString::Printf(TEXT("%s/%s.%s"), GArmorFoleyRoot, *AssetName, *AssetName));
                    if (USoundBase* Wave = Cast<USoundBase>(WavePath.ResolveObject()))
                    {
                        Bank.Sounds.Add(Wave);
                    }
                }
            }
            if (USoundAttenuation* LoadedAtt = Cast<USoundAttenuation>(AttPath.ResolveObject()))
            {
                Self->ArmorRemoteAttenuation = LoadedAtt;
            }
            if (USoundConcurrency* LoadedCon = Cast<USoundConcurrency>(ConPath.ResolveObject()))
            {
                Self->ArmorConcurrency = LoadedCon;
            }
        }));
}

void UFPSFootstepAudioComponent::BeginPlay()
{
    Super::BeginPlay();
    if (IsDedicatedServerAudioDisabled())
    {
        SetComponentTickEnabled(false);
        return;
    }
    RemoteAttenuation=NewObject<USoundAttenuation>(this);
    RemoteAttenuation->Attenuation.bAttenuate=true;
    RemoteAttenuation->Attenuation.bSpatialize=true;
    RemoteAttenuation->Attenuation.AttenuationShape=EAttenuationShape::Sphere;
    RemoteAttenuation->Attenuation.AttenuationShapeExtents=FVector(80.f);
    RemoteAttenuation->Attenuation.FalloffDistance=2000.f;
    Context = NewObject<UAutoFootstepEffectContext>(this);
    auto Add = [&](FName Name, std::initializer_list<const TCHAR*> Files)
    {
        FFPSFootstepBank& Bank = Banks.FindOrAdd(Name);
        if (!Bank.Sounds.IsEmpty()) return;
        for (const TCHAR* File : Files)
            if (USoundBase* Sound = LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/Audio/FreeFootsteps/S_%s"), File)))
                Bank.Sounds.Add(Sound);
    };
    Add(TEXT("Stone"), {TEXT("stone01")});
    Add(TEXT("Wood"), {TEXT("wood01"), TEXT("wood02"), TEXT("wood03")});
    Add(TEXT("Grass"), {TEXT("mud02")});
    Add(TEXT("Dirt"), {TEXT("mud02")});
    Add(TEXT("Gravel"), {TEXT("gravel")});
    Add(TEXT("Water"), {TEXT("splash1"), TEXT("splash2")});
    Add(TEXT("DeepWater"), {TEXT("splash1_deep"), TEXT("splash2_deep")});
    RequestHeavyArmorFoleyAssets();
}

void UFPSFootstepAudioComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    if (ArmorFoleyLoadHandle.IsValid())
    {
        ArmorFoleyLoadHandle->CancelHandle();
        ArmorFoleyLoadHandle.Reset();
    }
    if (UAudioComponent* Voice = ActiveArmorVoice.Get())
    {
        Voice->Stop();
    }
    ActiveArmorVoice.Reset();
    Super::EndPlay(EndPlayReason);
}

float UFPSFootstepAudioComponent::GetEquippedHeavyArmorWeight() const
{
    const AActor* Owner = GetOwner();
    if (!Owner) return 0.f;
    float Total = 0.f;
    if (const UFPSModularOutfitComponent* Outfit = Owner->FindComponentByClass<UFPSModularOutfitComponent>())
    {
        Total += HeavyArmorPieceWeight(7,  Outfit->EquippedOutfit(7));
        Total += HeavyArmorPieceWeight(15, Outfit->EquippedOutfit(15));
        Total += HeavyArmorPieceWeight(13, Outfit->EquippedOutfit(13));
        Total += HeavyArmorPieceWeight(3,  Outfit->EquippedOutfit(3));
    }
    if (const UFPSPlayerBodyComponent* Body = Owner->FindComponentByClass<UFPSPlayerBodyComponent>())
    {
        Total += HeavyArmorPieceWeight(1, Body->GetHeadEquipmentDefinition());
    }
    return FMath::Clamp(Total, 0.f, 1.f);
}

void UFPSFootstepAudioComponent::PlayHeavyArmorFoley(
    FName BankName, const ACharacter* Pawn, float ArmorWeight, float Gain, float PitchOffset, bool bInterruptible)
{
    if (!Pawn || ArmorWeight < 0.12f || Gain <= KINDA_SMALL_NUMBER || IsDedicatedServerAudioDisabled())
    {
        return;
    }
    const float CVarScale = FMath::Max(0.f, CVarArmorFoleyVolume.GetValueOnGameThread());
    if (CVarScale <= KINDA_SMALL_NUMBER || ArmorFoleyVolume <= KINDA_SMALL_NUMBER)
    {
        return;
    }
    FFPSFootstepBank* Bank = ArmorBanks.Find(BankName);
    if (!Bank || Bank->Sounds.IsEmpty())
    {
        return;
    }
    const UWorld* World = GetWorld();
    if (!World) return;
    const double Now = World->GetTimeSeconds();
    if (bInterruptible && (Now - LastArmorFoleyTime) < 0.09)
    {
        return;
    }
    LastArmorFoleyTime = Now;

    int32 Index = FMath::RandRange(0, Bank->Sounds.Num() - 1);
    if (Bank->Sounds.Num() > 1 && Index == Bank->Last)
    {
        Index = (Index + FMath::RandRange(1, Bank->Sounds.Num() - 1)) % Bank->Sounds.Num();
    }
    Bank->Last = Index;
    USoundBase* Sound = Bank->Sounds[Index].Get();
    if (!Sound) return;

    // Progressive armor weight curve: full Knight Plate = 1.00, partial plate scales naturally;
    // lighter partial loadouts sound slightly crisper/higher (+4%), full heavy plate sounds deeper & weightier!
    const float WeightGain = FMath::Lerp(0.38f, 1.00f, FMath::Clamp((ArmorWeight - 0.12f) / 0.88f, 0.f, 1.f));
    const float WeightPitch = FMath::Lerp(1.045f, 0.985f, ArmorWeight);
    const float FinalVolume = ArmorFoleyVolume * CVarScale * WeightGain * Gain * FMath::FRandRange(0.93f, 1.03f);
    const float FinalPitch = FMath::Clamp(WeightPitch + PitchOffset + FMath::FRandRange(-0.025f, 0.025f), 0.84f, 1.16f);

    if (UAudioComponent* Prev = ActiveArmorVoice.Get(); Prev && Prev->IsPlaying())
    {
        Prev->FadeOut(0.04f, 0.f);
    }

    UAudioComponent* NewVoice = nullptr;
    if (Pawn->IsLocallyControlled())
    {
        // Local 1P already enforces single-voice fade-out via ActiveArmorVoice;
        // do not share global ArmorConcurrency so nearby armored teammates never starve local 2D foley.
        NewVoice = UGameplayStatics::SpawnSound2D(
            this, Sound, FinalVolume, FinalPitch, 0.f, nullptr, false, false);
    }
    else
    {
        // Early distance cull beyond ATT_ArmorFoley_3D max falloff (2200 cm) to avoid spawning distant remote AudioComponents.
        constexpr float RemoteArmorFoleyMaxDistSq = 2350.f * 2350.f;
        if (const APlayerController* LocalPC = WaterLocalView::Controller(World))
        {
            const FVector ListenerLoc = LocalPC->PlayerCameraManager
                ? LocalPC->PlayerCameraManager->GetCameraLocation()
                : (LocalPC->GetPawn() ? LocalPC->GetPawn()->GetActorLocation() : Pawn->GetActorLocation());
            if (FVector::DistSquared(ListenerLoc, Pawn->GetActorLocation()) > RemoteArmorFoleyMaxDistSq)
            {
                return;
            }
        }
        USoundAttenuation* Att = ArmorRemoteAttenuation ? ArmorRemoteAttenuation.Get() : RemoteAttenuation.Get();
        NewVoice = UGameplayStatics::SpawnSoundAttached(
            Sound, Pawn->GetRootComponent(), NAME_None, FVector(0.f, 0.f, 15.f),
            EAttachLocation::KeepRelativeOffset, true, FinalVolume, FinalPitch, 0.f, Att, ArmorConcurrency.Get(), true);
    }
    ActiveArmorVoice = NewVoice;
}

void UFPSFootstepAudioComponent::Play(FName Name, const FVector& Position, float Gain)
{
    FFPSFootstepBank* Bank = Banks.Find(Name);
    if (!Bank || Bank->Sounds.IsEmpty() || !Context) return;
    int32 Index = FMath::RandRange(0, Bank->Sounds.Num()-1);
    if (Bank->Sounds.Num()>1 && Index==Bank->Last)
        Index=(Index+FMath::RandRange(1,Bank->Sounds.Num()-1))%Bank->Sounds.Num();
    Bank->Last=Index;
    // All samples are retained by Banks, so AutoFootstep takes its synchronous loaded path.
    FAutoFootstepEffect& Effect=Context->EffectsBySurfaceType.FindOrAdd(SurfaceType_Default);
    Effect.Sound=Bank->Sounds[Index].Get();
    FAutoFootstepSoundParams Params;
    Params.VolumeMultiplier=Volume*Gain*FMath::FRandRange(.94f,1.0f);
    Params.PitchMultiplier=FMath::FRandRange(.96f,1.04f);
    const auto* Pawn=Cast<APawn>(GetOwner());
    if(Pawn&&!Pawn->IsLocallyControlled())
    {
        UAutoFootstepEffectContext::OnFootstepPlayed.Broadcast(this,SurfaceType_Default,Position,FRotator::ZeroRotator);
        UGameplayStatics::PlaySoundAtLocation(this,Bank->Sounds[Index],Position,FRotator::ZeroRotator,
            Params.VolumeMultiplier,Params.PitchMultiplier,0.f,RemoteAttenuation);
    }
    else Context->PlayEffectBySurfaceType(this,SurfaceType_Default,Position,FRotator::ZeroRotator,FAutoFootstepNiagaraParams(),Params);
}

FName UFPSFootstepAudioComponent::GroundBank(const FHitResult& Hit) const
{
    if (Hit.PhysMaterial.IsValid())
    {
        for (const FPhysicalSurfaceName& Surface : UPhysicsSettings::Get()->PhysicalSurfaces)
            if (Surface.Type==Hit.PhysMaterial->SurfaceType && Banks.Contains(Surface.Name))
                return Surface.Name;
    }
    FString Name=Hit.PhysMaterial.IsValid()?Hit.PhysMaterial->GetName():TEXT("");
    if (const UPrimitiveComponent* C=Hit.GetComponent())
    {
        Name+=C->GetName();
        if (C->GetMaterial(0)) Name+=C->GetMaterial(0)->GetPathName();
        for (FName Tag:C->ComponentTags) Name+=Tag.ToString();
    }
    Name=Name.ToLower();
    if(Name.Contains(TEXT("wood"))||Name.Contains(TEXT("timber")))return TEXT("Wood");
    if(Name.Contains(TEXT("gravel"))||Name.Contains(TEXT("rock")))return TEXT("Gravel");
    if(Name.Contains(TEXT("mud"))||Name.Contains(TEXT("dirt"))||Name.Contains(TEXT("soil")))return TEXT("Dirt");
    if(Name.Contains(TEXT("grass"))||Name.Contains(TEXT("leaves"))||Hit.GetActor()==Hills.Get())return TEXT("Grass");
    return TEXT("Stone");
}

float UFPSFootstepAudioComponent::GetStepDistanceCm(const ACharacter* Pawn) const
{
    const float Speed = Pawn->GetVelocity().Size2D();
    return FMath::Max(1.f, Pawn->bIsCrouched ? CrouchStrideCm
        : FMath::Lerp(WalkStrideCm, RunStrideCm, FMath::Clamp((Speed - 300.f) / 350.f, 0.f, 1.f)));
}

float UFPSFootstepAudioComponent::GetStridePhaseRadians() const
{
    const ACharacter* Pawn = Cast<ACharacter>(GetOwner());
    if (!Pawn || !bInitialized) return 0.f;
    const float PendingTravel = FVector::Dist2D(Pawn->GetActorLocation(), Previous);
    if (PendingTravel > 500.f) return 0.f; // Same teleport boundary as the audio clock.
    const float Steps = (bAlternateStep ? 1.f : 0.f)
        + (Distance + PendingTravel) / GetStepDistanceCm(Pawn);
    return FMath::Fmod(PI * Steps, 2.f * PI);
}

void UFPSFootstepAudioComponent::TickComponent(float Dt,ELevelTick Type,FActorComponentTickFunction* Fn)
{
    Super::TickComponent(Dt,Type,Fn);
    ACharacter* Pawn=Cast<ACharacter>(GetOwner());
    if(!Pawn||IsDedicatedServerAudioDisabled())return;
    if(const auto* Health=Pawn->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())
    {bInitialized=false;return;}
    if(!Pawn->IsLocallyControlled())
    {
        const auto* PC=WaterLocalView::Controller(GetWorld());
        if(!PC||!PC->PlayerCameraManager||FVector::DistSquared(PC->PlayerCameraManager->GetCameraLocation(),Pawn->GetActorLocation())>FMath::Square(2400.f))
        {bInitialized=false;return;}
    }
    UCharacterMovementComponent* Move=Pawn->GetCharacterMovement();
    if(!Move)return;
    const auto* FPSMove=Cast<UFPSCharacterMovementComponent>(Move);
    const bool bDodging=FPSMove&&FPSMove->IsDodging();
    const bool bCrouched=Pawn->bIsCrouched;
    const FVector P=Pawn->GetActorLocation();
    const FVector Feet=P-FVector(0,0,Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
    FindWorldCountdown-=Dt;
    if(!Hills.IsValid()&&FindWorldCountdown<=0)
    {
        FindWorldCountdown=2.f;
        for(TActorIterator<ATemperateHillsWorld> It(GetWorld());It;++It){Hills=*It;break;}
    }
    auto* Water=GetWorld()->GetSubsystem<URiverPilotFXSubsystem>();
    FFluidWaterContact WaterContact;
    const bool Wet=Water&&Water->SampleWater(Feet,180.f,WaterContact);
    const float WaterDepth=Wet?WaterContact.Depth:0.f;
    const bool Grounded=Move->IsMovingOnGround();
    const float Travel=FVector::Dist2D(P,Previous);
    if(!bInitialized||Travel>500.f)
    {
        bInitialized=true;Previous=P;Distance=0;bWasWet=Wet;bWasGrounded=Grounded;
        bWasCrouched=bCrouched;bWasDodging=bDodging;bAlternateStep=false;
        LastVerticalSpeed=Move->Velocity.Z;return;
    }
    Previous=P;
    const float Speed=Move->Velocity.Size2D();
    const float ArmorWeight=GetEquippedHeavyArmorWeight();
    const float ArmorWaterDamp=(Move->IsSwimming()||WaterDepth>40.f)?.45f:1.f;
    if(Wet)Water->UpdateWake(Pawn,WaterContact,Move->Velocity,Pawn->GetSimpleCollisionRadius());
    const bool Landed=Grounded&&!bWasGrounded&&LastVerticalSpeed< -200.f;
    const bool Jumped=!Grounded&&bWasGrounded&&Move->Velocity.Z>120.f;
    const bool DodgeStarted=bDodging&&!bWasDodging;
    if(Wet!=bWasWet)Play(TEXT("Water"),Feet, Wet?.9f:.45f);
    if(Wet && (Landed||(!bWasWet&&Move->Velocity.Z<0)))
        Water->CharacterWater(WaterContact,Move->Velocity,FMath::Abs(LastVerticalSpeed),true);
    if(Landed)
    {
        if(!Wet)StampRainFilm(Hills.Get(),Move->CurrentFloor.HitResult,Feet);
        Play(Wet?FName(TEXT("Water")):GroundBank(Move->CurrentFloor.HitResult),Feet,1.15f);
        if(ArmorWeight>=0.12f)
        {
            const float LandGain=FMath::GetMappedRangeValueClamped(FVector2D(200.f,850.f),FVector2D(.85f,1.25f),FMath::Abs(LastVerticalSpeed));
            PlayHeavyArmorFoley(TEXT("ArmorLand"),Pawn,ArmorWeight,LandGain*ArmorWaterDamp,0.f,false);
        }
        Distance=0;
    }
    else
    {
        if(ArmorWeight>=0.12f)
        {
            if(DodgeStarted)
            {
                PlayHeavyArmorFoley(TEXT("ArmorDodge"),Pawn,ArmorWeight,.96f*ArmorWaterDamp,0.f,false);
            }
            else if(Jumped)
            {
                PlayHeavyArmorFoley(TEXT("ArmorDodge"),Pawn,ArmorWeight,.62f*ArmorWaterDamp,.04f,true);
            }
            else if(Grounded&&!bDodging&&bCrouched!=bWasCrouched)
            {
                const double Now=GetWorld()->GetTimeSeconds();
                if((Now-LastCrouchShiftFoleyTime)>=0.28)
                {
                    LastCrouchShiftFoleyTime=Now;
                    PlayHeavyArmorFoley(TEXT("ArmorCrouch"),Pawn,ArmorWeight,.52f*ArmorWaterDamp,bCrouched?-.02f:.02f,true);
                }
            }
        }
        if((Grounded||Move->IsSwimming()||Wet)&&Speed>15.f&&Travel>.1f)
        {
            Distance+=Travel;
            const float Stride=GetStepDistanceCm(Pawn);
            if(Distance>=Stride)
            {
                if (FMath::FloorToInt(Distance / Stride) % 2 != 0) bAlternateStep = !bAlternateStep;
                Distance=FMath::Fmod(Distance,Stride);
                if(Wet)
                {
                    FFluidWaterContact FootContact;
                    const FVector Foot=Feet+Pawn->GetActorRightVector()*(bAlternateStep?11.f:-11.f);
                    if(Water->SampleWater(Foot,180.f,FootContact))Water->CharacterWater(FootContact,Move->Velocity,0,true);
                }
                else if(Grounded)
                    StampRainFilm(Hills.Get(),Move->CurrentFloor.HitResult,Feet+Pawn->GetActorRightVector()*(bAlternateStep?11.f:-11.f));
                const float Gain=bCrouched?.42f:FMath::GetMappedRangeValueClamped(FVector2D(100,650),FVector2D(.65,1.15),Speed);
                if(Wet||Move->IsSwimming())
                {
                    Play(WaterDepth>40.f||Move->IsSwimming()?TEXT("DeepWater"):TEXT("Water"),Feet,Gain);
                    if(Grounded&&WaterDepth<25.f)Play(GroundBank(Move->CurrentFloor.HitResult),Feet,Gain*.25f);
                }
                else Play(GroundBank(Move->CurrentFloor.HitResult),Feet,Gain);

                if(ArmorWeight>=0.12f&&!bDodging)
                {
                    if(bCrouched)
                    {
                        PlayHeavyArmorFoley(TEXT("ArmorCrouch"),Pawn,ArmorWeight,.44f*ArmorWaterDamp,0.f,true);
                    }
                    else if(Speed>380.f)
                    {
                        const float RunGain=FMath::GetMappedRangeValueClamped(FVector2D(380.f,680.f),FVector2D(.86f,1.12f),Speed);
                        PlayHeavyArmorFoley(TEXT("ArmorRun"),Pawn,ArmorWeight,RunGain*ArmorWaterDamp,0.f,true);
                    }
                    else
                    {
                        const float WalkGain=FMath::GetMappedRangeValueClamped(FVector2D(100.f,380.f),FVector2D(.62f,.84f),Speed);
                        PlayHeavyArmorFoley(TEXT("ArmorWalk"),Pawn,ArmorWeight,WalkGain*ArmorWaterDamp,0.f,true);
                    }
                }
            }
        }
        else Distance=0;
    }
    bWasWet=Wet;bWasGrounded=Grounded;bWasCrouched=bCrouched;bWasDodging=bDodging;LastVerticalSpeed=Move->Velocity.Z;
}
