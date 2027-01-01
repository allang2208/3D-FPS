#include "FPSThunderJudgmentComponent.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "FPSThunderJudgmentZone.h"
#include "PlayerSkillPreparation.h"
#include "BlizzardEnvironment.h"
#include "FPSFireballComponent.h"
#include "NetCastUtils.h"
#include "../FPSGAMECharacter.h"
#include "../FPSGAMEPlayerController.h"
#include "../Building/VoxelBuildComponent.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Monsters/BoundCongregateCaptureComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Production/ProductionToolComponent.h"
#include "../Production/ThunderHammerThrown.h"
#include "../Production/ThunderHammerRunes.h"
#include "../Production/ThunderHammerTuning.h"
#include "../UI/ColdSteelItemReadCache.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Weapons/RuneSwordComponent.h"
#include "../Weapons/Staff/StaffWeaponComponent.h"
#include "../Weapons/Staff/StaffChargeFlow.h"
#include "Camera/CameraComponent.h"
#include "Components/DecalComponent.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Sound/SoundBase.h"

namespace
{
constexpr int32 MaxActiveJudgmentZones=2;

void ApplyAnchorHammerBonuses(FThunderJudgmentCast& Spell,const AThunderHammerThrown* Hammer)
{
    if(!Hammer)return;
    Spell.bGuanLeiAnchor=true;
    Spell.Radius*=1.f+Spell.GuanLeiRadiusBonus;
    Spell.InnerRadius=FThunderJudgmentCast::ComputeScaledInnerRadius(Spell.Radius);
    Spell.BarrageDamage=FMath::FloorToFloat(Spell.BarrageDamage*(1.f+Spell.GuanLeiBarrageBonus));
    // Inherit thrown hammer's runes even if caster swapped to a staff before dropping Judgment.
    const FColdSteelItem& Item=Hammer->WeaponItem();
    if(Item.Definition==ThunderHammer::Definition)
    {
        const auto Data=ColdSteelItemData::Read(Item.Data);
        const TSharedPtr<FJsonObject>* Parts=nullptr;
        FString Rune;
        if(Data&&Data->TryGetObjectField(TEXT("gunsmith_parts"),Parts)&&(*Parts)->TryGetStringField(TEXT("rune"),Rune))
        {
            if(Rune==TEXT("conduction_rune"))Spell.bHammerConductionRune=true;
            if(Rune==ThunderHammerRunes::Thunder)Spell.RuneElectrifyChance=FMath::Max(Spell.RuneElectrifyChance,.5f);
            if(Rune==ThunderHammerRunes::Echo&&!Spell.bEchoRune)
            {
                Spell.bEchoRune=true;
                Spell.OverloadStun+=.25f;
                Spell.OverloadRetainedStacks=FMath::Max(Spell.OverloadRetainedStacks,2);
            }
        }
    }
}
}

UFPSThunderJudgmentComponent::UFPSThunderJudgmentComponent()
{
    PrimaryComponentTick.bCanEverTick=true;
    PrimaryComponentTick.TickGroup=TG_PostUpdateWork;
}

void UFPSThunderJudgmentComponent::BeginPlay()
{
    Super::BeginPlay();
    AddTickPrerequisiteActor(GetOwner());
    if(auto* Sword=GetOwner()->FindComponentByClass<URuneSwordComponent>())AddTickPrerequisiteComponent(Sword);
    if(GetNetMode()==NM_DedicatedServer)
    {
        bAssetsReady=true;
        return;
    }
    const TCHAR* const* Paths=AFPSThunderJudgmentZone::AssetPaths();
    TArray<FSoftObjectPath> Requests;
    for(int32 I=0;I<AFPSThunderJudgmentZone::AssetCount;++I)Requests.Emplace(Paths[I]);
    PlayerSkillAssets::Defer(GetOwner(),TEXT("thunderJudgment"),FSimpleDelegate::CreateWeakLambda(this,[this,Requests]()
    {
        Assets.Reset();
        for(const auto& Path:Requests)Assets.Add(Path.ResolveObject());
        bAssetsReady=AFPSThunderJudgmentZone::HasBasicAssets(Assets)
            &&Assets.IsValidIndex(AFPSThunderJudgmentZone::IdxHandGatherFX)&&Assets[AFPSThunderJudgmentZone::IdxHandGatherFX]
            &&Assets.IsValidIndex(AFPSThunderJudgmentZone::IdxAimDecalMat)&&Assets[AFPSThunderJudgmentZone::IdxAimDecalMat];
    }),Requests);
}

UColdSteelStatusModel* UFPSThunderJudgmentComponent::Model() const { return NetCast::LocalModel(*this); }
UFPSFireballComponent* UFPSThunderJudgmentComponent::Hands() const { return GetOwner()->FindComponentByClass<UFPSFireballComponent>(); }

bool UFPSThunderJudgmentComponent::HasCastWeapon(const UColdSteelStatusModel* M) const
{
    if(!M)return false;
    const auto& T=M->ThunderJudgmentDefinition().ThunderJudgment;
    if(!T.bRequiresStaff)return true;
    return M->HasEquippedStaff()||(T.bAllowsThunderHammer&&M->HasEquippedThunderHammer());
}

bool UFPSThunderJudgmentComponent::InputAvailable(bool bContinuing) const
{
    const auto* P=Cast<AFPSGAMECharacter>(GetOwner());
    const auto* PC=P?Cast<APlayerController>(P->GetController()):nullptr;
    if(!PC||P->IsChoosingAmmo()||(bContinuing?AFPSGAMEPlayerController::BlocksActionContinuation(PC):
        (PC->bShowMouseCursor||AFPSGAMEPlayerController::BlocksOngoingActions(PC))))return false;
    const auto* Builder=PC->FindComponentByClass<UVoxelBuildComponent>();
    return !Builder||!Builder->IsBuilding();
}

void UFPSThunderJudgmentComponent::Feedback(const FString& Text)
{
    Message=Text;
    MessageUntil=GetWorld()?GetWorld()->GetTimeSeconds()+1.8:0.;
}

bool UFPSThunderJudgmentComponent::IsHandOccupiedNotice() const
{
    const auto* P=Cast<AFPSGAMECharacter>(GetOwner());
    const auto* M=Model();
    if(M&&M->HasEquippedThunderHammer())return false;
    return P&&P->IsSpellHandHeld()&&GetWorld()&&HandNotice.Active(GetWorld()->GetTimeSeconds());
}
float UFPSThunderJudgmentComponent::HandNoticeAlpha() const { return GetWorld()?HandNotice.Alpha(GetWorld()->GetTimeSeconds()):0.f; }
float UFPSThunderJudgmentComponent::HandNoticeRise() const { return GetWorld()?HandNotice.Rise(GetWorld()->GetTimeSeconds()):0.f; }

float UFPSThunderJudgmentComponent::CooldownFraction() const
{
    const auto* M=Model();
    return M&&!bCommitted?FMath::Clamp(M->ThunderJudgmentCooldown()/FMath::Max(.1f,M->ThunderJudgmentCooldownDuration()),0.f,1.f):0.f;
}

FString UFPSThunderJudgmentComponent::StatusText() const
{
    if(IsHandOccupiedNotice())return TEXT("左手占用");
    if(GetWorld()&&GetWorld()->GetTimeSeconds()<MessageUntil)return Message;
    if(bCommitted)
    {
        if(!bGathered)return TEXT("凝聚");
        if(bReleaseRequested)return TEXT("降雷");
        if(bAimPreview)
        {
            if(!bPreviewValid)return PreviewFailure;
            return bPreviewSnappedToHammer?TEXT("雷锚锁定"):TEXT("选择落点");
        }
        return TEXT("待降雷");
    }
    if(bQueued)return TEXT("等待施法");
    if(const auto* M=Model();M&&M->ThunderJudgmentCooldown()>0.f)
        return FString::Printf(TEXT("%.1f"),M->ThunderJudgmentCooldown());
    return TEXT("");
}

AThunderHammerThrown* UFPSThunderJudgmentComponent::FindGroundedAnchorHammer(APawn* Caster,const FVector& Point,float SnapRadius,FVector* OutFloorPoint,FVector* OutFloorNormal)
{
    if(!Caster||!Caster->GetWorld()||SnapRadius<=0.f)return nullptr;
    AThunderHammerThrown* Best=nullptr;
    float BestDistSq=FMath::Square(SnapRadius);
    for(TActorIterator<AThunderHammerThrown> It(Caster->GetWorld());It;++It)
    {
        AThunderHammerThrown* Hammer=*It;
        if(!IsValid(Hammer)||Hammer->GetOwner()!=Caster||!Hammer->IsGrounded())continue;
        const FVector Loc=Hammer->GetActorLocation();
        if(FMath::Abs(Loc.Z-Point.Z)>260.f)continue;
        const float D2=FVector::DistSquared2D(Loc,Point);
        if(D2<=BestDistSq)
        {
            BestDistSq=D2;
            Best=Hammer;
        }
    }
    if(Best&&(OutFloorPoint||OutFloorNormal))
    {
        FVector Floor=Best->GetActorLocation();
        FVector FloorN=FVector::UpVector;
        FHitResult Hit;
        FCollisionQueryParams Q(SCENE_QUERY_STAT(ThunderJudgmentAnchorFloor),false,Best);
        Q.AddIgnoredActor(Caster);
        if(Caster->GetWorld()->LineTraceSingleByChannel(Hit,Floor+FVector(0,0,80.f),Floor-FVector(0,0,180.f),ECC_Visibility,Q))
        {
            Floor=Hit.ImpactPoint;
            if(!Hit.ImpactNormal.IsNearlyZero())FloorN=Hit.ImpactNormal.GetSafeNormal();
        }
        if(OutFloorPoint)*OutFloorPoint=Floor;
        if(OutFloorNormal)*OutFloorNormal=FloorN;
    }
    return Best;
}

bool UFPSThunderJudgmentComponent::Allowed(const FThunderJudgmentCast& Spell,FString& Failure) const
{
    const auto* M=Model();
    if(!M)return false;
    if(!HasCastWeapon(M)){Failure=TEXT("需要法杖或雷神之锤");return false;}
    if(M->ThunderJudgmentCooldown()>0.f){Failure=TEXT("冷却");return false;}
    if(!M->CanSpendMana(Spell.ManaCost)){Failure=TEXT("缺蓝");return false;}
    if(!bAssetsReady){Failure=Assets.Num()==AFPSThunderJudgmentZone::AssetCount?TEXT("雷电素材不可用"):TEXT("雷电素材加载中");return false;}
    if(GetWorld()->GetNetMode()==NM_Client&&!NetCast::StateFor(Cast<APawn>(GetOwner())))
    {Failure=TEXT("等待联机角色就绪");return false;}
    int32 ActiveGameplayZones=0;
    for(const auto& Z:Zones)if(Z.IsValid()&&!Z->IsGameplayFinished())++ActiveGameplayZones;
    if(ActiveGameplayZones>=MaxActiveJudgmentZones){Failure=TEXT("天罚神雷数量上限");return false;}
    return true;
}

bool UFPSThunderJudgmentComponent::SelectGround(const FThunderJudgmentCast& Spell,FString& Failure,AThunderHammerThrown** OutAnchor)
{
    if(OutAnchor)*OutAnchor=nullptr;
    const auto* Camera=GetOwner()->FindComponentByClass<UCameraComponent>();
    auto* P=Cast<APawn>(GetOwner());
    if(!Camera||!P)return false;
    LockedAxis=Camera->GetRightVector();
    if(!BlizzardEnvironment::Select(P,Spell.Range,P->GetPawnViewLocation(),P->GetViewRotation().Vector(),LockedPoint,LockedNormal,LockedAxis,Failure))
        return false;
    FVector SnapPoint,SnapNormal;
    if(auto* Anchor=FindGroundedAnchorHammer(P,LockedPoint,Spell.GuanLeiSnapRadius,&SnapPoint,&SnapNormal))
    {
        LockedPoint=SnapPoint;
        LockedNormal=SnapNormal;
        if(OutAnchor)*OutAnchor=Anchor;
    }
    return true;
}

bool UFPSThunderJudgmentComponent::ValidateGround(APawn* Caster,const FThunderJudgmentCast& Spell,FVector& Point,FVector& Normal,FVector& Axis,FString& Failure,AThunderHammerThrown** OutAnchor) const
{
    if(OutAnchor)*OutAnchor=nullptr;
    FVector SnapPoint,SnapNormal;
    if(auto* Anchor=FindGroundedAnchorHammer(Caster,Point,Spell.GuanLeiSnapRadius,&SnapPoint,&SnapNormal))
    {
        if(FVector::Dist2D(Caster->GetActorLocation(),SnapPoint)<=Spell.Range+Spell.GuanLeiSnapRadius+60.f)
        {
            Point=SnapPoint;
            Normal=SnapNormal;
            if(OutAnchor)*OutAnchor=Anchor;
            return true;
        }
    }
    return BlizzardEnvironment::Validate(Caster,Spell.Range+2.f,Point,Normal,Axis,Failure);
}

void UFPSThunderJudgmentComponent::Trigger()
{
    if(bNetAwaitingRelease||bNetAwaitingCancel)return;
    if(UBoundCongregateCaptureComponent::IsCaptured(GetOwner()))return;
    auto* P=Cast<AFPSGAMECharacter>(GetOwner());
    auto* M=Model();
    if(!P||!M||!P->IsLocallyControlled()||!InputAvailable())return;
    if(const auto* Health=P->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())return;
    if(!HasCastWeapon(M)){CancelPending();Feedback(TEXT("需要法杖或雷神之锤"));return;}
    if(const auto* H=Hands();H&&H->HasOtherPreparedSpell(this))
    {bQueued=false;Feedback(TEXT("先释放已积蓄魔法"));return;}
    const bool bUsingHammer=M->HasEquippedThunderHammer()&&!M->HasEquippedStaff();
    if(!bUsingHammer&&P->IsSpellHandHeld()){bQueued=false;HandNotice.Show(GetWorld()->GetTimeSeconds());return;}
    if(bCommitted)
    {
        if(bReleaseRequested)return;
        FString Failure;
        AThunderHammerThrown* Anchor=nullptr;
        if(!SelectGround(CastSnapshot,Failure,&Anchor)){Feedback(Failure);return;}
        PreviewAnchorHammer=Anchor;
        bReleaseRequested=true;
        SetAimPreview(false);
        ServiceQueue();
        return;
    }
    FString Failure;
    if(!Allowed(M->ThunderJudgmentStats(),Failure)){Feedback(Failure);return;}
    if(auto* Sword=P->FindComponentByClass<URuneSwordComponent>();Sword&&Sword->IsGuarding())Sword->ReleaseGuard();
    bQueued=true;
    MessageUntil=0.;
    ServiceQueue();
}

void UFPSThunderJudgmentComponent::ServiceQueue()
{
    if(bNetAwaitingRelease||bNetAwaitingCancel)return;
    if(!bQueued&&!bReleaseRequested)return;
    auto* P=Cast<AFPSGAMECharacter>(GetOwner());
    auto* M=Model();
    auto* H=Hands();
    if(!P||!M||!H)return;
    if(!HasCastWeapon(M)){CancelPending();Feedback(TEXT("需要法杖或雷神之锤"));return;}
    if(H->HasOtherPreparedSpell(this)){bQueued=bReleaseRequested=false;Feedback(TEXT("先释放已积蓄魔法"));return;}
    if(!InputAvailable()){SuspendPreview();return;}

    const bool bUsingHammer=bCommitted?bHammerCast:(M->HasEquippedThunderHammer()&&!M->HasEquippedStaff());
    if(!bUsingHammer)
    {
        if(P->IsSpellHandHeld()){bQueued=bReleaseRequested=false;HandNotice.Show(GetWorld()->GetTimeSeconds());return;}
        if(H->BlocksNewLeftHandAction()||P->IsSpellHandBusy())return;
    }
    else
    {
        const auto* Tools=P->FindComponentByClass<UProductionToolComponent>();
        if(P->IsTraversing()||(Tools&&Tools->IsBusy()))return;
    }

    if(bQueued)
    {
        const auto Spell=M->ThunderJudgmentStats();
        FString Failure;
        if(!Allowed(Spell,Failure)){bQueued=false;Feedback(Failure);return;}
        if(!bUsingHammer)
        {
            if(!H->TryBeginSpellGesture(this,false,Spell.CastSpeed,FSimpleDelegate::CreateUObject(this,&ThisClass::Gathered)))return;
        }
        bQueued=false;
        const float Before=M->Snapshot().Mana;
        if(!M->BeginThunderJudgmentCast(Spell))
        {
            if(!bUsingHammer)H->CancelSpellGesture(this);
            return;
        }
        CastSnapshot=Spell;
        bHammerCast=bUsingHammer;
        bCommitted=true;
        bGathered=bUsingHammer; // Hammer conduits enter ready aim-preview immediately!
        bReleaseRequested=false;
        PaidMana=FMath::Max(0.f,Before-M->Snapshot().Mana);
        PreparedAge=0.f;
        MessageUntil=0.;

        if(GetWorld()&&GetWorld()->GetNetMode()!=NM_DedicatedServer)
        if(auto* GatherSys=Cast<UNiagaraSystem>(Assets.IsValidIndex(AFPSThunderJudgmentZone::IdxHandGatherFX)?Assets[AFPSThunderJudgmentZone::IdxHandGatherFX].Get():nullptr))
        {
            GatherFX=UNiagaraFunctionLibrary::SpawnSystemAtLocation(GetWorld(),GatherSys,GatherOrigin(),FRotator::ZeroRotator,FVector(.38f),false,false);
            if(GatherFX)
            {
                GatherFX->AddTickPrerequisiteComponent(this);
                GatherFX->SetTickBehavior(ENiagaraTickBehavior::UsePrereqs);
                GatherFX->SetCastShadow(false);
                GatherFX->SetVariableFloat(TEXT("User.Charge"),bUsingHammer?.9f:.45f);
                GatherFX->Activate(true);
            }
        }
        if(auto* Status=P->FindComponentByClass<UCombatStatusFormula>())Status->ConsumeChainSpell();
        if(GetWorld()->GetNetMode()==NM_Client)
        {
            bNetPaid=true;
            bNetPrepared=false;
            NetCast::Send(P,TEXT("thunderJudgment"),0);
        }
        return;
    }

    if(bReleaseRequested&&bCommitted&&bGathered&&(GetWorld()->GetNetMode()!=NM_Client||bNetPrepared))
    {
        if(bHammerCast)
        {
            ReleaseAtContact();
        }
        else if(!H->IsSpellGesture(this))
        {
            H->TryBeginSpellGesture(this,true,CastSnapshot.CastSpeed,FSimpleDelegate::CreateUObject(this,&ThisClass::ReleaseAtContact));
        }
    }
}

void UFPSThunderJudgmentComponent::Gathered()
{
    if(bCommitted)
    {
        bGathered=true;
        PreparedAge=0.f;
    }
}

void UFPSThunderJudgmentComponent::ApplyReleaseCastBuffs(APawn* Caster,const FThunderJudgmentCast& Spell)
{
    if(!Caster)return;
    if(auto* Status=UCombatStatusFormula::GetOrAdd(Caster))
    {
        if(Spell.bGrantChain)Status->AddChainSpell();
        if(Spell.CastHasteStacks>0)Status->AddHaste(Spell.CastHasteStacks,Spell.CastHasteDuration);
        if(Spell.WardSeconds>0.f&&Spell.WardReduction>0.f)
            Status->AddThunderJudgmentWard(Spell.WardReduction,Spell.WardSeconds);
        if(Spell.bJiLeiSynergy&&Spell.JiLeiResonanceSeconds>0.f)
            Status->AddThunderJudgmentResonance(Spell.JiLeiResonanceSeconds,Spell.JiLeiChargeSpeedBonus,Spell.JiLeiCallRadiusCM);
    }
}

void UFPSThunderJudgmentComponent::ReleaseAtContact()
{
    if(!bCommitted||!bGathered||!bReleaseRequested||bNetAwaitingRelease)return;
    auto* P=Cast<APawn>(GetOwner());
    auto* M=Model();
    if(!P||!M||!HasCastWeapon(M)){CancelPending();Feedback(TEXT("需要法杖或雷神之锤"));return;}
    if(!InputAvailable(true)){bReleaseRequested=false;Feedback(TEXT("当前无法施法"));return;}

    FString Failure;
    AThunderHammerThrown* Anchor=nullptr;
    if(!ValidateGround(P,CastSnapshot,LockedPoint,LockedNormal,LockedAxis,Failure,&Anchor))
    {bReleaseRequested=false;Feedback(Failure);return;}

    // Play Thunder God Hammer CallRelease animation when casting via Thunder Hammer!
    if(bHammerCast)
        if(auto* Tools=P->FindComponentByClass<UProductionToolComponent>())
            Tools->TriggerJudgmentCallPose();

    if(GetWorld()->GetNetMode()==NM_Client)
    {
        bNetAwaitingRelease=true;
        SetAimPreview(false);
        if(GatherFX)GatherFX->SetVisibility(false);
        NetCast::Send(P,TEXT("thunderJudgment"),1,LockedPoint,LockedNormal,0,Anchor,0.f,LockedAxis);
        return;
    }

    Zones.RemoveAll([](const auto& Z){return !Z.IsValid();});
    int32 ActiveGameplayZones=0;
    for(const auto& Z:Zones)if(Z.IsValid()&&!Z->IsGameplayFinished())++ActiveGameplayZones;
    if(ActiveGameplayZones>=MaxActiveJudgmentZones){bReleaseRequested=false;Feedback(TEXT("天罚神雷数量上限"));return;}

    FThunderJudgmentCast FinalSpell=CastSnapshot;
    if(Anchor)ApplyAnchorHammerBonuses(FinalSpell,Anchor);

    FActorSpawnParameters Params;
    Params.Owner=P;
    Params.Instigator=P;
    Params.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Zone=GetWorld()->SpawnActor<AFPSThunderJudgmentZone>(LockedPoint,FRotator::ZeroRotator,Params);
    if(!Zone||!Zone->InitializeZone(P,FinalSpell,LockedPoint,LockedNormal,Anchor,Assets)||!M->CommitThunderJudgmentRelease())
    {
        if(Zone)Zone->Destroy();
        CancelPending();
        Feedback(TEXT("天罚神雷释放失败"));
        return;
    }
    Zones.Add(Zone);
    Zone->ActivateZone();
    CompleteRelease();
}

void UFPSThunderJudgmentComponent::CompleteRelease()
{
    const FThunderJudgmentCast ReleasedSpell=CastSnapshot;
    bCommitted=bGathered=bReleaseRequested=bNetPaid=bNetPrepared=bNetAwaitingRelease=bHammerCast=false;
    PaidMana=0.f;
    PreparedAge=0.f;
    PreviewAnchorHammer.Reset();
    SetAimPreview(false);
    if(GatherFX){GatherFX->DestroyComponent();GatherFX=nullptr;}
    auto* P=Cast<APawn>(GetOwner());
    if(!P)return;
    if(GetWorld()&&GetWorld()->GetNetMode()!=NM_DedicatedServer)
        if(auto* Sfx=Cast<USoundBase>(Assets.IsValidIndex(AFPSThunderJudgmentZone::IdxCastConfirmSfx)?Assets[AFPSThunderJudgmentZone::IdxCastConfirmSfx].Get():nullptr))
            ColdSteelSpatialAudio::PlayAtLocation(this, Sfx, P->GetActorLocation(), EColdSteelAudioTier::HeavyDefense, .45f, 1.22f);
    ApplyReleaseCastBuffs(P,ReleasedSpell);
}

void UFPSThunderJudgmentComponent::CancelPending()
{
    bQueued=bAimPreview=bPreviewValid=bPreviewSnappedToHammer=bReleaseRequested=bGathered=false;
    PreviewAnchorHammer.Reset();
    if(AimDecal)AimDecal->SetHiddenInGame(true);
    if(GatherFX){GatherFX->DestroyComponent();GatherFX=nullptr;}
    if(auto* H=Hands())H->CancelSpellGesture(this);
    if(bNetAwaitingRelease)return;
    if(bCommitted)
    {
        bCommitted=false;
        bHammerCast=false;
        if(auto* M=Model())M->RefundUnreleasedCast(PaidMana,TEXT("thunderJudgment"));
        if(GetWorld()&&GetWorld()->GetNetMode()==NM_Client&&bNetPaid)
        {
            bNetAwaitingCancel=true;
            NetCast::Send(GetOwner(),TEXT("thunderJudgment"),2);
        }
    }
    bNetPaid=bNetPrepared=false;
    PaidMana=0.f;
    PreparedAge=0.f;
}

bool UFPSThunderJudgmentComponent::NetCommitZone(APawn* Caster,const FColdSteelNetCastRequest& Req,UColdSteelStatusModel* Shadow,const FThunderJudgmentCast& Spell)
{
    Zones.RemoveAll([](const auto& Z){return !Z.IsValid();});
    int32 ActiveGameplayZones=0;
    for(const auto& Z:Zones)if(Z.IsValid()&&!Z->IsGameplayFinished())++ActiveGameplayZones;
    const bool bWeaponOk=Shadow&&(!Spell.bRequiresStaff||Shadow->HasEquippedStaff()||(Spell.bAllowsThunderHammer&&Shadow->HasEquippedThunderHammer()));
    if(!Caster||!Caster->HasAuthority()||!Shadow||!bAssetsReady||ActiveGameplayZones>=MaxActiveJudgmentZones||!bWeaponOk)return false;

    FVector Point=Req.AimPoint,Normal=Req.AimNormal,Axis=Req.AimAxis;
    FString Failure;
    AThunderHammerThrown* Anchor=nullptr;
    if(!ValidateGround(Caster,Spell,Point,Normal,Axis,Failure,&Anchor))return false;

    FThunderJudgmentCast FinalSpell=Spell;
    if(Anchor)ApplyAnchorHammerBonuses(FinalSpell,Anchor);

    FActorSpawnParameters Params;
    Params.Owner=Caster;
    Params.Instigator=Caster;
    Params.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Zone=GetWorld()->SpawnActor<AFPSThunderJudgmentZone>(Point,FRotator::ZeroRotator,Params);
    if(!Zone||!Zone->InitializeZone(Caster,FinalSpell,Point,Normal,Anchor,Assets)||!Shadow->CommitThunderJudgmentRelease())
    {
        if(Zone)Zone->Destroy();
        return false;
    }
    Zones.Add(Zone);
    Zone->ActivateZone();
    ApplyReleaseCastBuffs(Caster,FinalSpell);
    return true;
}

void UFPSThunderJudgmentComponent::NetCastAccepted(uint8 Phase)
{
    if(Phase==0){if(bNetPaid&&!bNetAwaitingCancel)bNetPrepared=true;return;}
    if(Phase!=1||!bNetAwaitingRelease)return;
    if(auto* M=Model();M&&M->Snapshot().bThunderJudgmentReserved)M->CommitThunderJudgmentRelease();
    CompleteRelease();
}

void UFPSThunderJudgmentComponent::NetCastRejected(uint8 Phase,uint8 /*Code*/)
{
    if(bNetAwaitingCancel&&Phase<2)return;
    if(!bNetPaid&&!bNetAwaitingRelease&&!bNetAwaitingCancel)return;
    bNetPaid=bNetAwaitingRelease=bNetAwaitingCancel=false;
    CancelPending();
    Feedback(TEXT("施法失败，已退还消耗"));
}

void UFPSThunderJudgmentComponent::NetCastCancelled(uint8 /*Phase*/)
{
    bNetAwaitingCancel=false;
}

void UFPSThunderJudgmentComponent::InterruptPending(bool bCancelPrepared)
{
    if(bCancelPrepared||(bCommitted&&!bGathered))CancelPending();
    else SuspendPreview();
}

void UFPSThunderJudgmentComponent::SuspendPreview()
{
    if(bNetAwaitingRelease){SetAimPreview(false);return;}
    bQueued=bReleaseRequested=false;
    SetAimPreview(false);
    if(bCommitted&&!bGathered){CancelPending();return;}
    if(auto* H=Hands();H&&H->IsSpellGesture(this))H->CancelSpellGesture(this);
}

void UFPSThunderJudgmentComponent::SetAimPreview(bool bActive)
{
    if(bActive&&(!IsPrepared()||!InputAvailable()))return;
    bAimPreview=bActive;
    if(!bActive)
    {
        bPreviewValid=false;
        bPreviewSnappedToHammer=false;
        PreviewAnchorHammer.Reset();
        if(AimDecal)AimDecal->SetHiddenInGame(true);
        return;
    }
    MessageUntil=0.;
    RefreshPreview();
}

void UFPSThunderJudgmentComponent::RefreshPreview()
{
    if(!bAimPreview||!IsPrepared())return;
    PreviewFailure.Reset();
    AThunderHammerThrown* Anchor=nullptr;
    bPreviewValid=SelectGround(CastSnapshot,PreviewFailure,&Anchor);
    PreviewAnchorHammer=Anchor;
    bPreviewSnappedToHammer=Anchor!=nullptr;
    if(!bPreviewValid){if(AimDecal)AimDecal->SetHiddenInGame(true);return;}

    const float DisplayRadius=CastSnapshot.Radius*(bPreviewSnappedToHammer?(1.f+CastSnapshot.GuanLeiRadiusBonus):1.f);
    if(!AimDecal)
    {
        auto* Material=Cast<UMaterialInterface>(Assets.IsValidIndex(AFPSThunderJudgmentZone::IdxAimDecalMat)?Assets[AFPSThunderJudgmentZone::IdxAimDecalMat].Get():nullptr);
        if(!Material)return;
        AimDecal=NewObject<UDecalComponent>(GetOwner(),TEXT("ThunderJudgmentAimDecal"));
        GetOwner()->AddInstanceComponent(AimDecal);
        AimDecal->SetDecalMaterial(Material);
        AimDecal->SetFadeScreenSize(0.f);
        AimDecal->RegisterComponent();
        AimMID=AimDecal->CreateDynamicMaterialInstance();
    }
    AimDecal->SetWorldLocationAndRotation(LockedPoint+LockedNormal*6.f,FRotationMatrix::MakeFromX(-LockedNormal).Rotator());
    const FVector Size(220.f,DisplayRadius+24.f,DisplayRadius+24.f);
    if(AimDecal->DecalSize!=Size){AimDecal->DecalSize=Size;AimDecal->MarkRenderStateDirty();}
    AimDecal->SetHiddenInGame(false);
    if(AimMID)
    {
        AimMID->SetScalarParameterValue(TEXT("ImpactRadius"),DisplayRadius);
        AimMID->SetScalarParameterValue(TEXT("FieldRadius"),DisplayRadius);
        AimMID->SetVectorParameterValue(TEXT("Center"),FLinearColor(LockedPoint));
        AimMID->SetVectorParameterValue(TEXT("SurfaceNormal"),FLinearColor(LockedNormal));
    }
}

void UFPSThunderJudgmentComponent::ReleaseAimPreview()
{
    if(!bAimPreview||!IsPrepared())return;
    const bool Valid=bPreviewValid;
    const FString Failure=PreviewFailure;
    SetAimPreview(false);
    if(!Valid){Feedback(Failure);return;}
    bReleaseRequested=true;
    ServiceQueue();
}

FVector UFPSThunderJudgmentComponent::GatherOrigin() const
{
    const auto* Camera=GetOwner()->FindComponentByClass<UCameraComponent>();
    const auto* H=Hands();
    if(!Camera)return GetOwner()->GetActorLocation();
    if(!bHammerCast)
    {
        const auto* Staff=GetOwner()->FindComponentByClass<UStaffWeaponComponent>();
        if(Staff&&Staff->IsEquipped())
        {
            FVector Focus=StaffCastMotion::Focus(StaffChargeFlow::Settled(*Staff));
            if(!bGathered&&H&&H->IsSpellGesture(this)&&H->IsStaffCasting())
                Focus=StaffCastMotion::Focus(H->SampleStaffMotion(Staff->CarryPoseInCamera()));
            return Camera->GetComponentTransform().TransformPosition(Focus);
        }
    }
    return Camera->GetComponentLocation()+Camera->GetForwardVector()*76.f+Camera->GetRightVector()*18.f-Camera->GetUpVector()*14.f;
}

void UFPSThunderJudgmentComponent::UpdateGatherFX()
{
    if(!GatherFX)return;
    GatherFX->SetWorldLocation(GatherOrigin());
}

void UFPSThunderJudgmentComponent::ClearZones()
{
    for(auto& Z:Zones)if(Z.IsValid())Z->Destroy();
    Zones.Reset();
}

void UFPSThunderJudgmentComponent::FinishZonesForRemoval()
{
    if(!GetOwner()->HasAuthority())return;
    for(auto& Z:Zones)if(Z.IsValid())Z->FinishForRemoval();
    ClearZones();
}

void UFPSThunderJudgmentComponent::TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Tick)
{
    Super::TickComponent(Delta,Type,Tick);
    Zones.RemoveAll([](const auto& Z){return !Z.IsValid();});
    const auto* Health=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();
    if(Health&&Health->IsDead()){CancelPending();ClearZones();return;}
    if((bQueued||bCommitted)&&!bNetAwaitingRelease)
        if(const auto* M=Model();M&&(!HasCastWeapon(M)||(bCommitted&&bHammerCast&&!M->HasEquippedThunderHammer())))
        {CancelPending();Feedback(TEXT("需要法杖或雷神之锤"));return;}
    if(bCommitted&&!bGathered&&!bHammerCast&&!bNetAwaitingRelease&&(!Hands()||!Hands()->IsSpellGesture(this)))
    {CancelPending();return;}
    if(!InputAvailable(true))SuspendPreview();
    else if(InputAvailable())ServiceQueue();
    else {bQueued=false;SetAimPreview(false);}
    if(bCommitted&&!bNetAwaitingRelease)
    {
        UpdateGatherFX();
        if(bGathered)
        {
            PreparedAge+=Delta;
            if(PreparedAge>=30.f){CancelPending();Feedback(TEXT("凝聚到期"));return;}
        }
        if(bAimPreview)RefreshPreview();
    }
}

void UFPSThunderJudgmentComponent::EndPlay(EEndPlayReason::Type Reason)
{
    FinishZonesForRemoval();
    if(bNetAwaitingRelease)
    {
        if(auto* M=Model();M&&M->Snapshot().bThunderJudgmentReserved)M->CommitThunderJudgmentRelease();
        bCommitted=bNetPaid=bNetAwaitingRelease=false;
    }
    CancelPending();
    ClearZones();
    if(AimDecal){AimDecal->DestroyComponent();AimDecal=nullptr;AimMID=nullptr;}
    if(AssetLoad)AssetLoad->CancelHandle();
    AssetLoad.Reset();
    Assets.Reset();
    Super::EndPlay(Reason);
}
