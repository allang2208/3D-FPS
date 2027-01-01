#include "G18WeaponAssets.h"
#include "../Combat/FPSAttackQuery.h"
#include "../Monsters/ShadowPlate.h"
#include "../Monsters/DrownedNunShield.h"
#include "../Skills/LightningHasteSpeed.h"
#include "../Combat/RangedAttackQuery.h"
#include "RSH12WeaponAssets.h"
#include "PitViper2011WeaponAssets.h"
#include "PistolDualWieldComponent.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "DualPistolReloadTiming.h"
#include "DualAkimboMW19Assets.h"
#include "../FPSGAMECharacter.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "ColdSteelEnchantmentCombat.h"
#include "FPSWeaponFXComponent.h"
#include "FPSBallisticsComponent.h"
#include "DanWesson715WeaponAssets.h"
#include "RevolverActionAudio.h"
#include "RevolverCaseSubsystem.h"
#include "WeaponReloadStages.h"
#include "WeaponMagazineDrop.h"
#include "GunsmithSystem.h"
#include "WeaponDamageFalloff.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Camera/CameraComponent.h"
#include "Animation/AnimSequence.h"
#include "Components/AudioComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "FPSGunplayAnimInstance.h"
#include "Engine/GameInstance.h"
#include "Kismet/GameplayStatics.h"
#include "Perception/AISense_Hearing.h"

// One source of truth for a dual hand's hip cone. Constants live in
// DualPistolSpread (PistolDualWieldComponent.h); the shared reticle reads the
// averaged cone through AFPSGAMECharacter::GetHipSpread().
float UPistolDualWieldComponent::HandConeSpread(int32 Index) const
{
    using namespace DualPistolSpread;
    if(!Player||!Hands.IsValidIndex(Index))return BaseHipSpread*BaseScale;
    const auto& H=Hands[Index];
    return (BaseHipSpread+H.Bloom+Player->MoveSpread+Player->AirSpread)*BaseScale*float(H.Stats.Spread);
}

float UPistolDualWieldComponent::SharedConeSpread() const
{
    if(bOffhandOnly)return HandConeSpread(1);
    if(Hands.Num()<2)return HandConeSpread(0);
    return .5f*(HandConeSpread(0)+HandConeSpread(1));
}

void UPistolDualWieldComponent::TryFire(int32 Index)
{
    if(Index==1&&IsMeleePairBlocked())return;
    auto& H=Hands[Index];const double Now=GetWorld()->GetTimeSeconds();
    if(GetNetMode()==NM_Client)
        if(const auto* PS=Player->GetPlayerState<AColdSteelPlayerState>();!PS||!PS->IsPistolServerReady(H.Item.InstanceId)||PS->IsPistolReloadPending(H.Item.InstanceId))return;
    if((!H.Pending && !H.Automatic) || !H.Held || !InputAvailable() || (IsEquipping() && H.Item.Definition!=G18WeaponAssets::Definition && H.Item.Definition!=PitViper2011WeaponAssets::Definition) || Player->IsAmmoWheelOpen() || H.Reloading || Player->IsSprinting()
        || Now<Player->SprintFireUnlockTime || Now<H.NextShot || (Index==1 && Player->IsCastBlockingLeftHandAction()))return;
    H.Pending=false;
    if(WeaponReloadStages::NeedsCycle(H.Item)){BeginReload(Index);return;}
    if(H.Rounds<=0)
    {
        if(Reserve(Index)>0 || InfiniteReserve(Index))BeginReload(Index);
        else { if(auto* Sound=H.Sounds.FindRef(TEXT("DryClick")).Get())UGameplayStatics::PlaySound2D(this,Sound,.65f); H.Held=false; }
        return;
    }
    const FVector Eye=Player->FirstPersonCamera->GetComponentLocation();
    // Both hands shoot the averaged akimbo cone, the same value the reticle shows.
    const float Spread=SharedConeSpread();
    const FVector Direction=Player->IsLoneLeftHandRig()?Player->ComputeShotDirection():FMath::VRandCone(SightDirection(),Spread);
    const FTransform ShotMuzzle=H.FX->ShotTransform();
    const FVector Muzzle=ShotMuzzle.GetLocation()+ShotMuzzle.GetRotation().GetAxisX()*2.f;
    const float Range=FMath::Max(10000.f,float(H.Stats.Range)*300.f);
    FFPSAttackQuery Query(SCENE_QUERY_STAT(DualPistolShot),true,Player);Query.bReturnPhysicalMaterial=true;Query.bReturnFaceIndex=true;
    FHitResult Sight,Blocked;
    const bool AimHit=RangedAttackQuery::LineTraceSingle(GetWorld(), GetOwner(), Sight,Eye,Eye+Direction*Range,ECC_Visibility,Query);
    const FVector Target=AimHit?Sight.ImpactPoint:Eye+Direction*Range;
    const bool MuzzleBlocked=DNWard::Trace(GetWorld(), GetOwner(), Blocked,Eye,Muzzle,ECC_Visibility,Query);
    --H.Rounds;H.Item.Magazine=H.Rounds;
    const float ActionSpeed=LightningHaste::ActionSpeed(GetOwner());
    const double ShotInterval=FMath::Max(.001,H.Stats.Interval)/ActionSpeed;
    H.NextShot=H.Automatic
        ? (Now-H.NextShot>.15?Now:H.NextShot)+ShotInterval : Now+ShotInterval;
    H.Pattern=Now-H.LastShot>.4?0:FMath::Min(H.Pattern+1,FWeaponHandling::PatternCount-1);H.LastShot=Now;
    const float FireRate=H.Item.Definition==RSH12WeaponAssets::Definition && H.Clips.FindRef(TEXT("fire"))
        ?H.Clips.FindRef(TEXT("fire"))->GetPlayLength()/float(ShotInterval):ActionSpeed;
    StartAction(Index,!H.Revolver && H.Rounds==0?TEXT("fire_last"):TEXT("fire"),FireRate);
    if(H.Item.Definition==RSH12WeaponAssets::Definition && H.Action)
        H.NextShot=Now+FMath::Max(ShotInterval,double(H.Action->GetPlayLength()/FireRate));
    if(!bOffhandOnly || Player->IsLoneLeftHandRig())
    {const auto& Active=Hands[bOffhandOnly?1:0];Player->MagazineAmmo=Active.Rounds;Player->RevolverCaseCount=Active.Cases;}
    // Lightweight magazine counter sync only — never run full food-spoilage + world pickup
    // TActorIterator scans inside the 1200+ RPM dual-G18 firing hot path!
    Profile->SyncDualPistolAmmoOnly();
    ++Player->ShotsFired;Player->LastShotWorldTime=Now;
    if(!Player->HasAuthority())if(auto* PS=Player->GetPlayerState<AColdSteelPlayerState>())
        PS->RequestPistolShot(uint32(Player->ShotsFired),H.Item.InstanceId,Profile->ProfileView().ActiveWeaponSlot,1);
    auto Shot=ColdSteelSkills::Snapshot(Player,&H.Item,true);
    const auto Effects=ColdSteelCombat::Snapshot(Player,&H.Item);
    if(MuzzleBlocked)
    {
        bool bStoppedByPlate=false;
        if(Blocked.GetActor())
        {
            const float Damage=float(H.Stats.Damage)*WeaponDamageFalloff::Multiplier(FVector::Distance(Muzzle,Blocked.ImpactPoint),float(H.Stats.Range)*100.f);
            FWeaponDamageResult DamageResult;
            Shot.FireSequence=uint32(Player->ShotsFired);
            Shot.FiredRounds=1;
            Shot.BulletSource=H.Ballistics;
            Shot.BulletFX=H.FX;
            bStoppedByPlate=DNWard::Stop(Blocked,Player,Damage,Direction,Shot)||ShadowPlate::Intercept(Blocked,Player,(Muzzle-Eye).GetSafeNormal(UE_SMALL_NUMBER,Direction),
                Damage,ShadowPlate::EKind::Bullet,float(H.Stats.Speed)*100.f);
            if(!bStoppedByPlate)
            {
                const float Applied=ColdSteelSkills::ApplyHit(Player,Blocked,Damage,Direction,Shot,&DamageResult);
                DNWard::Landed(Blocked,Player,Applied,Shot);
                bStoppedByPlate=!Player->HasAuthority()&&ShadowPlate::PredictStop(Blocked);
                if(!bStoppedByPlate)
                {
                    Player->NotifyConfirmedWeaponHit(Blocked.GetActor(),Applied,&DamageResult,true);
                    ColdSteelCombat::OnHit(Blocked,Player,Effects.Poison);
                }
            }
        }
        if(!bStoppedByPlate)H.FX->OnImpact(Blocked);
    }
    else H.Ballistics->Launch(Muzzle,(Target-Muzzle).GetSafeNormal(),float(H.Stats.Speed)*100.f,Range,float(H.Stats.Damage),H.FX,Player->CriticalHitSound,float(H.Stats.Range)*100.f,&H.Item,false,false,uint32(Player->ShotsFired),1,0,1.f,true,&Shot,&Effects);
    H.FX->OnShotAtMuzzle(false,ShotMuzzle);
    USoundBase* Sound=H.Suppressed?H.Sounds.FindRef(TEXT("Suppressed")):nullptr;
    if(!Sound)Sound=H.Sounds.FindRef(TEXT("Fire"));
        if(H.Revolver && (SoundKey==TEXT("SingleOpen") || SoundKey.StartsWith(TEXT("Cylinder"))))
        {
            // These cues are scheduled in real seconds, not source frames.
            Offset=FMath::Max(0.f,Now-At);
            if(Offset>=Sound->GetDuration())return;
        }
        else if(H.Item.Definition==G18WeaponAssets::Definition)
        {
        if(!H.Suppressed)
        {
            static const FString FireKeys[4] = {TEXT("Fire_01"), TEXT("Fire_02"), TEXT("Fire_03"), TEXT("Fire_04")};
            static const FString PrevKey(TEXT("PreviousFireVariant"));
            int32 Choice=FMath::RandRange(0,3);
            auto* Variant=H.Sounds.FindRef(FireKeys[Choice]).Get();
            if(Variant && Variant==H.Sounds.FindRef(PrevKey).Get())
            {
                Choice=(Choice+FMath::RandRange(1,3))%4;
                Variant=H.Sounds.FindRef(FireKeys[Choice]).Get();
            }
            if(Variant)Sound=Variant;
            H.Sounds.Add(PrevKey,Sound);
        }
        if(Sound)Player->PlayFireVoice(Sound,H.Suppressed?.7f:1.5f);
    }
    else if(Sound)UGameplayStatics::PlaySound2D(this,Sound,H.Item.Definition==RSH12WeaponAssets::Definition?.9f:H.Suppressed?.7f:1.5f,1.f);
    if(auto* Body=Player->FindComponentByClass<UFPSPlayerBodyComponent>())
        Body->ReportGunShot(Index,Sound,H.Item.Definition==RSH12WeaponAssets::Definition?.9f:H.Suppressed?.7f:1.5f,1.f,false);
    UAISense_Hearing::ReportNoiseEvent(this,Player->GetActorLocation(),1.f,Player,H.Suppressed?1000.f:3600.f,
        H.Suppressed?TEXT("GunshotSuppressed"):TEXT("Gunshot"));
    const auto FeedbackHandling=ColdSteelCombat::ComposureHandling(Player,H.Stats.Handling);
    const auto Pattern=FWeaponHandling::Pattern(H.Pattern);
    if(auto* Controller=Player->GetController())
    {
        auto Aim=Controller->GetControlRotation();
        const float Scale=FWeaponHandling::ReferenceBallisticScale*FeedbackHandling.RecoilScale;
        Aim.Pitch=FMath::Clamp(FRotator::NormalizeAxis(Aim.Pitch)+FMath::RadiansToDegrees(Pattern.X)*Scale,-85.f,85.f);
        Aim.Yaw+=FMath::RadiansToDegrees(Pattern.Y)*Scale*(Index?-1.f:1.f);Controller->SetControlRotation(Aim);
    }
    // Presentation layers the single-weapon path receives from
    // ApplyShotFeedback(): this hand's viewmodel kick plus the shared camera
    // kick, jitter, trauma and FOV punch. The recoil load uses this hand's own
    // bloom, the same input its spread used for this shot.
    const float DualRecoilLoad=1.f+FMath::Clamp((H.Bloom+Player->MoveSpread+Player->AirSpread)/DualPistolSpread::RecoilLoadScale,0.f,2.f)*.7f;
    Player->ApplyDualWieldShotFeedback(Index,H.Revolver,FeedbackHandling,H.Pattern,float(H.Stats.Interval),DualRecoilLoad);
    const bool Lone=Player->IsLoneLeftHandRig();
    H.Bloom=FMath::Min(Lone?.018f:DualPistolSpread::BloomMax,H.Bloom+(Lone?.003f:DualPistolSpread::BloomPerShot));
    if(H.Rounds==0 && (InfiniteReserve(Index)||Reserve(Index)>0))H.ReloadQueued=true;
}

void UPistolDualWieldComponent::Reload()
{
    if(!bActive || !InputAvailable())return;
    for(int32 Index=FirstHand();Index<2;++Index)BeginReload(Index);
}
bool UPistolDualWieldComponent::SwitchAmmo(const FString& WeaponId,const FString& AmmoType)
{
    if(!bActive||!InputAvailable()||!Profile->CanSwitchAmmo(WeaponId,AmmoType))return false;
    for(int32 Index=FirstHand();Index<Hands.Num();++Index)if(Hands[Index].Item.InstanceId==WeaponId)
    {
        auto& H=Hands[Index];if(H.Reloading || (H.Item.Definition==RSH12WeaponAssets::Definition && H.Action && H.Action==H.Clips.FindRef(TEXT("fire"))) || (Index==1&&Player->IsCastBlockingLeftHandAction()))return false;
        CancelInputs();StopAction(Index);H.PendingAmmoType=AmmoType;BeginReload(Index);
        const bool Deferred=IsMeleePair()&&H.ReloadQueued;
        if(!H.Reloading&&!Deferred)H.PendingAmmoType.Reset();return H.Reloading||Deferred;
    }
    return false;
}
void UPistolDualWieldComponent::BeginReload(int32 Index)
{
    auto& H=Hands[Index];
    if(Index==1&&IsMeleePairBlocked()){H.ReloadQueued=true;return;}
    if(GetNetMode()==NM_Client)
        if(const auto* PS=Player->GetPlayerState<AColdSteelPlayerState>();!PS||!PS->IsPistolServerReady(H.Item.InstanceId)||PS->IsPistolReloadPending(H.Item.InstanceId))return;
    if(!InputAvailable()){H.ReloadQueued=true;return;}
    const bool Switching=!H.PendingAmmoType.IsEmpty();
    const bool ResumeCycle=!Switching && WeaponReloadStages::NeedsCycle(H.Item);
    if(H.Reloading)return;
    if(!ResumeCycle && !Switching && (H.Rounds>=H.Stats.Capacity || (!InfiniteReserve(Index) && Reserve(Index)<=0)))
    {H.ReloadQueued=false;return;}
    if(Index==1 && Player->IsCastBlockingLeftHandAction()){H.ReloadQueued=true;return;}
    if(H.Action){H.ReloadQueued=true;return;}
    H.ReloadQueued=false;H.ReloadStart=Switching||ResumeCycle?0:H.Rounds;
    H.ReloadSpeedloader=H.Speedloader;
    const int32 Available=Switching&&Player->HasInfiniteReserveAmmoFor(H.PendingAmmoType)?H.Stats.Capacity:Switching?int32(FMath::Min<int64>(H.Stats.Capacity,Profile->PouchCount(H.PendingAmmoType))):InfiniteReserve(Index)?H.Stats.Capacity:Reserve(Index);
    H.ReloadCount=FMath::Min(H.Stats.Capacity-H.ReloadStart,Available);
    if(ResumeCycle)H.ReloadCount=1;
    // A partly loaded DW715 still contains spent cases. Do not pre-mark them
    // cleared: that skips the ejection transaction before the first new round.
    H.Seated=0;H.CasesCleared=Switching||ResumeCycle||!H.Revolver;
    H.ReloadCasesReleased=ResumeCycle || !H.Revolver;
    H.MagazineDropped=ResumeCycle || H.Revolver;
    if(H.Item.Definition==RSH12WeaponAssets::Definition && !Switching && !ResumeCycle)
        H.CasesCleared=false;
    const bool Empty=Switching||ResumeCycle||H.Rounds==0;
    FString Clip;
    if(!H.Revolver){Clip=Empty?TEXT("reload_empty"):TEXT("reload");H.SourceLength=Empty?2.25f:1.75f;}
    else if(H.Speedloader){Clip=TEXT("speed_0");H.SourceLength=3.85f;H.ReloadCount=FMath::Min(H.Stats.Capacity,Available);}
    else{Clip=FString::Printf(TEXT("single_%d_%d"),H.ReloadStart,H.ReloadCount);H.SourceLength=DanWesson715WeaponAssets::SingleDuration(H.ReloadCount,Empty);}
    const auto* W=Player->GetGameInstance()->GetSubsystem<UGunsmithSystem>()->Weapon(H.Item.Definition);
    const bool UseEmpty=Empty || (H.Revolver && H.Speedloader);
    const float Base=H.ReloadSpeedloader && H.Item.Definition==RSH12WeaponAssets::Definition?DanWesson715WeaponAssets::EmptyReload:
        W?float(UseEmpty?W->Base.EmptyReload:W->Base.Reload):H.SourceLength;
    const float Modified=float(UseEmpty?H.Stats.EmptyReload:H.Stats.Reload);
    // Preserve the +33% total cost. SampleActionTime shapes only the opening
    // throw; mechanics, cues and ammo commits all consume its source time.
    const float Duration=FMath::Max(.05f,Modified)*(Player->IsLoneLeftHandRig()?1.f:DualPistolReload::TimeScale);
    // The server already resolves the two hands against MW19. Single-round
    // revolvers retain their authored per-round rate, even with a short cylinder.
    const bool bMW19SingleRev=H.bMW19Akimbo && H.Revolver && !H.ReloadSpeedloader;
    if(H.bMW19Akimbo)
        H.SourceLength=H.Revolver
            ?DualAkimboMW19Assets::RevolverReloadSourceLength(H.ReloadSpeedloader,H.ReloadCount)
            :DualAkimboMW19Assets::ReloadSourceLength(Empty);
    StartAction(Index,Clip,((H.bMW19Akimbo&&!bMW19SingleRev)?H.SourceLength:Base)/Duration);
    H.Reloading=H.Action!=nullptr;
    H.ReloadCameraBegin=0.f;
    H.Pending=false;
    if(ResumeCycle && H.Action)
    {
        H.Seated=FMath::Max(1,H.ReloadCount);
        const auto Stages=H.bMW19Akimbo
        ?(H.Revolver?DualAkimboMW19Assets::RevolverReloadStages(Index,H.ReloadSpeedloader,H.ReloadCount)
            :DualAkimboMW19Assets::ReloadStages(Index,UseEmpty))
        :WeaponReloadStages::ForWeapon(H.Item.Definition,UseEmpty,false,H.Revolver&&!H.ReloadSpeedloader,H.ReloadCount);
        H.ActionTime=Stages.CycleBegin/H.SourceLength*H.Action->GetPlayLength();
        H.ReloadCameraBegin=Stages.CycleBegin;
        H.ActionStarted-=ReloadSecondsAtSource(Index,Stages.CycleBegin);
    }
    if(H.Reloading&&GetNetMode()==NM_Client)
        if(auto* PS=Player->GetPlayerState<AColdSteelPlayerState>();!PS||!PS->RequestPistolReload(H.Item.InstanceId,H.PendingAmmoType))StopAction(Index,false);
}

bool UPistolDualWieldComponent::CommitReloadInsertion(int32 Index,int32 Count,bool Completed)
{
    auto& H=Hands[Index];
    // The owner keeps the authored contact clock. Inventory changes arrive
    // through the authority receipt, never a second local pouch transaction.
    if(GetNetMode()==NM_Client){H.PendingAmmoType.Reset();H.CasesCleared=true;return true;}
    const bool NeedsCycle=H.Revolver || H.ReloadStart==0;
    const bool Inserted=!H.PendingAmmoType.IsEmpty()
        ? Profile->CommitAmmoSwitch(H.Item.InstanceId,H.PendingAmmoType,H.Stats.Capacity,NeedsCycle,Count,Completed)
        : Profile->ReloadDualPistol(H.Item.InstanceId,Count,H.Stats.Capacity,Completed,NeedsCycle)>0;
    if(Inserted){H.PendingAmmoType.Reset();H.CasesCleared=true;}
    return Inserted;
}

bool UPistolDualWieldComponent::CompleteReloadMechanism(int32 Index,float Source)
{
    if(GetNetMode()==NM_Client)return true;
    auto& H=Hands[Index];
    const auto Stages=H.bMW19Akimbo
        ?(H.Revolver?DualAkimboMW19Assets::RevolverReloadStages(Index,H.ReloadSpeedloader,H.ReloadCount)
            :DualAkimboMW19Assets::ReloadStages(Index,H.ReloadStart==0))
        :WeaponReloadStages::ForWeapon(H.Item.Definition,H.ReloadStart==0 || H.ReloadSpeedloader,
        false,H.Revolver&&!H.ReloadSpeedloader,H.ReloadCount);
    if(H.Seated>0 && Source+1.e-6f>=Stages.Ready && WeaponReloadStages::NeedsCycle(H.Item))
        if(!Profile->CompleteWeaponReloadCycle(H.Item.InstanceId)){StopAction(Index);return false;}
    return true;
}

void UPistolDualWieldComponent::Cue(int32 Index,const FString& Name,float At,float Previous,float Now,float Gain)
{
    auto& H=Hands[Index];
    if(Now<At || Previous>At || H.PlayedCues.Contains(Name))return;
    H.PlayedCues.Add(Name);
    FString SoundKey=Name;int32 Separator=INDEX_NONE;if(SoundKey.FindChar(TCHAR(':'),Separator))SoundKey.LeftInline(Separator);
    if(auto* Sound=H.Sounds.FindRef(SoundKey).Get())
    {
        if(auto* Voice=UGameplayStatics::SpawnSound2D(this,Sound,Gain,1.f,0.f,nullptr,false,true))H.Voices.Add(Voice);
        if(auto* Body=Player->FindComponentByClass<UFPSPlayerBodyComponent>())Body->ReportGunMechanical(Index,Sound,Gain);
    }
}

float UPistolDualWieldComponent::ReloadSecondsAtSource(int32 Index,float Source) const
{
    const auto& H=Hands[Index];
    const float Linear=(bTwoHandedLone||H.bMW19Akimbo)?Source:DualPistolReloadTiming::LinearSourceTime(Source,H.Revolver,H.ReloadSpeedloader);
    return Linear/FMath::Max(.001f,H.SourceLength)*H.Action->GetPlayLength()/FMath::Max(.001f,H.ActionRate);
}

void UPistolDualWieldComponent::AdvanceReload(int32 Index,float Previous)
{
    auto& H=Hands[Index];
    const float Source=H.ActionTime/FMath::Max(.001f,H.Action->GetPlayLength())*H.SourceLength;
    if(!H.Revolver)
    {
        const bool EmptyStart=H.ReloadStart==0;
        const float SeatAt=H.bMW19Akimbo?DualAkimboMW19Assets::ReloadStages(Index,EmptyStart).Insert:1.05f;
        if(H.bMW19Akimbo)
        {
            const auto Events=DualAkimboMW19Assets::ReloadCues(*H.Item.Definition,Index,EmptyStart);
            for(int32 N=0;N<Events.Num();++N)
                Cue(Index,FString::Printf(TEXT("%s:%d"),Events[N].Key,N),Events[N].Time,Previous,Source,Events[N].Gain);
        }
        else
        {
            Cue(Index,TEXT("MagOut"),.3167f,Previous,Source);
            Cue(Index,TEXT("MagInsert"),1.05f,Previous,Source);
            Cue(Index,TEXT("MagSeat"),1.0667f,Previous,Source);
            if(H.ReloadStart==0)Cue(Index,TEXT("BoltRelease"),1.6f,Previous,Source);
        }
        if(!H.MagazineDropped && Player && Player->IsLocallyControlled() && GetNetMode()!=NM_DedicatedServer && H.Mesh)
        {
            const auto* Body=Player->FindComponentByClass<UFPSPlayerBodyComponent>();
            if(!Body || !Body->IsThirdPersonViewEnabled())
            {
                const UGunsmithSystem* Gunsmith=Player->GetGameInstance()?Player->GetGameInstance()->GetSubsystem<UGunsmithSystem>():nullptr;
                const FString MagOpt=Gunsmith?Gunsmith->Installed(H.Item).FindRef(TEXT("magazine")):FString();
                const auto Prof=WeaponMagazineDrop::ResolveProfile(
                    H.Item.Definition, MagOpt, H.ReloadStart==0, false, false, false, false, false,
                    H.SourceLength, !bTwoHandedLone, Index);
                if(Prof.bSupported && Source>=(H.bMW19Akimbo?DualAkimboMW19Assets::MagDropReleaseSource(Index):Prof.ReleaseSourceSeconds))
                {
                    H.MagazineDropped=true;
                    if(UStaticMeshComponent* AttachedMag=WeaponMagazineDrop::FindAttachedMagazineMesh(H.Mesh))
                    {
                        Player->SpawnDroppedMagazineFromComponent(
                            AttachedMag->GetStaticMesh(), AttachedMag->GetComponentTransform(),
                            AttachedMag, false, Prof.MassKg, Prof.CameraLinearVel, Prof.CameraAngularDeg);
                    }
                    else if(const TCHAR* FactoryPath=WeaponMagazineDrop::FactoryDropMeshPath(H.Item.Definition, false))
                    {
                        if(UStaticMesh* DropMesh=LoadObject<UStaticMesh>(nullptr, FactoryPath))
                        {
                            const FTransform BoneWorld=H.Mesh->GetSocketTransform(WeaponMagazineDrop::FactoryDropBoneName(H.Item.Definition, false), RTS_World);
                            Player->SpawnDroppedMagazineFromComponent(
                                DropMesh, FTransform(BoneWorld.GetRotation(), BoneWorld.GetLocation(), FVector::OneVector),
                                H.Mesh, true, Prof.MassKg, Prof.CameraLinearVel, Prof.CameraAngularDeg);
                        }
                    }
                }
            }
        }
        if(!H.Seated && Source>=SeatAt)
        {
            if(!CommitReloadInsertion(Index,H.ReloadCount,true)){StopAction(Index);return;}
            H.Seated=1;
        }
        CompleteReloadMechanism(Index,Source);
        return;
    }
    if(H.bMW19Akimbo)
    {
        const float EjectAt=DualAkimboMW19Assets::RevolverEjectSource(Index);
        const float ReleaseAt=DualAkimboMW19Assets::RevolverReleaseSource(Index);
        if(!H.ReloadCasesReleased && Source>=ReleaseAt)
        {
            if(!ReleaseReloadCases(Index,ReleaseAt)){StopAction(Index);return;}
        }
        if(!H.CasesCleared && Source>=EjectAt)
        {
            if(GetNetMode()!=NM_Client && !Profile->EjectDualPistolCases(H.Item.InstanceId,H.ReloadSpeedloader)){StopAction(Index);return;}
            H.CasesCleared=true;
        }
        const auto Events=DualAkimboMW19Assets::RevolverReloadCues(Index,H.ReloadSpeedloader,H.ReloadCount);
        for(int32 i=0;i<Events.Num();++i)
            Cue(Index,FString::Printf(TEXT("%s:%d"),Events[i].Key,i),Events[i].Time,Previous,Source,Events[i].Gain);
        if(H.ReloadSpeedloader)
        {
            if(!H.Seated && Source>=DualAkimboMW19Assets::RevolverSpeedSeatSource)
            {
                if(!CommitReloadInsertion(Index,H.ReloadCount,true)){StopAction(Index);return;}
                H.Seated=1;
            }
        }
        else
        {
            const TCHAR* SeatKey=H.Sounds.Contains(TEXT("DW715Seat"))?TEXT("DW715Seat"):TEXT("MagSeat");
            for(int32 Round=0;Round<H.ReloadCount;++Round)
            {
                const float Contact=DualAkimboMW19Assets::RevolverSingleSeatSource(Index,Round);
                Cue(Index,FString::Printf(TEXT("%s:%d"),SeatKey,Round),Contact,Previous,Source);
                if(H.Seated==Round && Source>=Contact)
                {
                    if(!CommitReloadInsertion(Index,1,H.Seated+1==H.ReloadCount)){StopAction(Index);return;}
                    ++H.Seated;
                }
            }
        }
        CompleteReloadMechanism(Index,Source);
        return;
    }
    using namespace DanWesson715WeaponAssets;
    const bool RSH=H.Item.Definition==RSH12WeaponAssets::Definition;
    const float EjectAt=H.ReloadSpeedloader?Eject/NormalReload*3.85f:
        H.ReloadStart==0?(RSH?Eject:EmptyCaseClear):Open+.06f;
    const float ReleaseAt=RevolverCases::ReleaseTime(H.ReloadSpeedloader,H.ReloadStart==0);
    if(!H.ReloadCasesReleased && Source>=ReleaseAt)
    {
        if(!ReleaseReloadCases(Index,ReleaseAt)){StopAction(Index);return;}
    }
    // The visual handoff does not move the inventory or authority deadline.
    if(!H.CasesCleared && Source>=EjectAt)
    {
        if(GetNetMode()!=NM_Client&&!Profile->EjectDualPistolCases(H.Item.InstanceId,H.ReloadSpeedloader)){StopAction(Index);return;}
        H.CasesCleared=true;
    }
    // Schedule real-time samples against the inverse of this hand's
    // authored clock. An interrupted hand discards its own pending events.
    const bool NewOpen=IsPair() && H.Sounds.Contains(TEXT("CylinderLatch")) && H.Sounds.Contains(TEXT("CylinderOpen"));
    const bool NewClose=IsPair() && H.Sounds.Contains(TEXT("CylinderClose"));
    if(NewOpen || NewClose)
    {
        const float PrevReal=ReloadSecondsAtSource(Index,Previous);
        const float Real=ReloadSecondsAtSource(Index,Source);
        const float Scale=H.ReloadSpeedloader?EmptyReload/NormalReload:1.f;
        const auto& Peer=Hands[1-Index];
        const bool Together=Peer.Revolver && Peer.Reloading && Peer.Action && Peer.SourceLength>0.f;
        const float PeerScale=Peer.ReloadSpeedloader?EmptyReload/NormalReload:1.f;
        auto At=[&](const TCHAR* Key,float Contact,float OtherContact,float Lead)
        {
            const float Local=ReloadSecondsAtSource(Index,Contact);
            const float Start=FMath::Max(0.f,Local-Lead);
            // Different counts or attachments can share a latch but not a
            // close. Reduce gain only at genuinely coincident transients.
            const bool Coincident=Together && FMath::Abs(
                (Peer.ActionStarted-H.ActionStarted)+ReloadSecondsAtSource(1-Index,OtherContact)-Local)<.04;
            Cue(Index,Key,Start,PrevReal,Real,Coincident?.61f:.98f);
        };
        if(NewOpen)
        {
            At(TEXT("CylinderLatch"),.25f*Scale,.25f*PeerScale,RevolverActionAudio::LatchLead);
            At(TEXT("CylinderOpen"),Open*Scale,Open*PeerScale,RevolverActionAudio::OpenLead);
        }
        if(NewClose)
        {
            const float Closed=H.ReloadSpeedloader?Close*Scale:H.SourceLength-SingleCloseTail+SingleCloseContact;
            const float PeerClosed=Peer.ReloadSpeedloader?Close*PeerScale:Peer.SourceLength-SingleCloseTail+SingleCloseContact;
            At(TEXT("CylinderClose"),Closed,PeerClosed,RevolverActionAudio::CloseLead);
        }
    }
    if(H.ReloadSpeedloader)
    {
        // Recorded clips contain real-time pre-roll. Subtract that lead AFTER
        // inverting the new pose clock, so the audible impact still meets metal.
        const float PreviousSeconds=ReloadSecondsAtSource(Index,Previous);
        const float CurrentSeconds=ReloadSecondsAtSource(Index,Source);
        for(const auto& C:SpeedloaderSoundCues)
        {
            if(C.Contact==Eject || (NewOpen && C.Contact==Open) || (NewClose && C.Contact==Close))continue;
            Cue(Index,C.Name,FMath::Max(0.f,ReloadSecondsAtSource(Index,C.Contact/NormalReload*3.85f)-C.LeadSeconds),PreviousSeconds,CurrentSeconds);
        }
        if(!H.Seated && Source>=Seat/NormalReload*3.85f)
        {
            if(!CommitReloadInsertion(Index,H.ReloadCount,true)){StopAction(Index);return;}
            H.Seated=1;
        }
    }
    else
    {
        // Recorded pre-roll runs in real seconds. Invert this hand's
        // animation warp before subtracting it, including haste/dual penalties.
        const float OpenAt=FMath::Max(0.f,ReloadSecondsAtSource(Index,Open)-SpeedloaderSoundCues[0].LeadSeconds);
        if(!NewOpen)Cue(Index,TEXT("SingleOpen"),OpenAt,ReloadSecondsAtSource(Index,Previous),ReloadSecondsAtSource(Index,Source));
        const float Begin=SingleLoopBegin(H.ReloadStart==0);
        for(int32 Round=0;Round<H.ReloadCount;++Round)
        {
            const float Contact=SingleSeatTime(Round,H.ReloadStart==0);
            const TCHAR* SeatKey=H.Sounds.Contains(TEXT("DW715Seat"))?TEXT("DW715Seat"):TEXT("MagSeat");
            Cue(Index,FString::Printf(TEXT("%s:%d"),SeatKey,Round),Contact,Previous,Source);
            if(H.Seated==Round && Source>=Contact)
            {
                const bool Inserted=CommitReloadInsertion(Index,1,H.Seated+1==H.ReloadCount);
                if(!Inserted)
                {
                    // Previously seated rounds remain saved, including when the
                    // other hand exhausted the shared pouch. Resume with closure.
                    StopAction(Index);return;
                }
                ++H.Seated;
            }
        }
        if(!NewClose)Cue(Index,TEXT("SingleClose"),Begin+SingleStep*H.ReloadCount+SingleCloseContact,Previous,Source);
    }
    CompleteReloadMechanism(Index,Source);
}

bool UPistolDualWieldComponent::ReleaseReloadCases(int32 Index,float ReleaseSource)
{
    auto& H=Hands[Index];
    const bool DiscardLive=H.ReloadSpeedloader || !H.PendingAmmoType.IsEmpty();
    const int32 First=DiscardLive?0:H.Rounds;
    const int32 Count=FMath::Clamp(H.Cases,0,H.ReloadCaseMeshes.Num());
    const int32 Live=H.Rounds;
    const float Now=H.ActionTime;
    const float ReleaseTime=ReleaseSource/H.SourceLength*H.Action->GetPlayLength();
    const float NowSource=Now/H.Action->GetPlayLength()*H.SourceLength;
    const float Age=FMath::Max(0.f,ReloadSecondsAtSource(Index,NowSource)-ReloadSecondsAtSource(Index,ReleaseSource));
    // Resolve the actual release pose before the inventory transaction masks
    // its case bones. Sampling the previous rendered frame causes a visible gap.
    H.ActionTime=ReleaseTime;
    Pose(Index,0.f);
    H.Mesh->TickAnimation(0.f,false);
    H.Mesh->RefreshBoneTransforms();
    TArray<FTransform,TInlineAllocator<6>> Frames;
    for(int32 Chamber=First;Chamber<Count;++Chamber)
    {
        FTransform Frame=H.Mesh->GetSocketTransform(*FString::Printf(TEXT("WPN_Case_%d"),Chamber),RTS_World);
        // The shared native rig carries a 100x root; exported static geometry
        // is already centimetres. Preserve the posed frame without scaling twice.
        Frame.SetScale3D(FVector::OneVector);
        Frames.Add(Frame);
    }
    H.ActionTime=Now;
    H.ReloadCasesReleased=true;
    for(int32 Chamber=First;Chamber<Count;++Chamber)
    {
        const auto& Meshes=Chamber<Live?H.ReloadLiveMeshes:H.ReloadCaseMeshes;
        if(Meshes.IsValidIndex(Chamber) && Meshes[Chamber] && H.FX)
        {
            const FVector Exit=Frames[Chamber-First].GetRotation().RotateVector(FVector(-.0871535,0.,.9961948));
            const FVector Velocity=Player->GetVelocity()+Exit*FMath::FRandRange(76.f,112.f)
                +FVector(0.,Index?-11.:11.,-15.)+FMath::VRand()*14.;
            auto* Body=Player->FindComponentByClass<UFPSPlayerBodyComponent>();
            const FTransform& Frame=Frames[Chamber-First];
            if(!Body || !Body->IsThirdPersonViewEnabled())
                H.FX->OnReloadCartridge(Meshes[Chamber],Frame,Velocity,Age);
            else if(!Player->IsDualWieldingPistols())
            {
                // A lone left pistol has an independent viewmodel but no
                // stable twin-gun world drop. Rebase it at the visible hand.
                FTransform WorldFrame;
                if(Body->ResolveWorldWeaponFrame(H.Mesh,H.Mesh,Frame,WorldFrame))
                {
                    const FVector V=Frame.InverseTransformVectorNoScale(Velocity-Player->GetVelocity());
                    H.FX->OnReloadCartridge(Meshes[Chamber],WorldFrame,WorldFrame.TransformVectorNoScale(V)+Player->GetVelocity(),Age);
                }
            }
            if(Body)Body->ReportGunCartridge(Index,Meshes[Chamber],Frame,Velocity,Age);
        }
    }
    Pose(Index,0.f);
    H.Mesh->TickAnimation(0.f,false);
    H.Mesh->RefreshBoneTransforms();
    return true;
}

bool UPistolDualWieldComponent::ClaimWorldMagazineDrop(int32 Index,const FString& Instance)
{
    if(!bActive || Index<FirstHand() || !Hands.IsValidIndex(Index))return false;
    auto& H=Hands[Index];
    if(!H.Reloading || H.MagazineDropped || H.Item.InstanceId!=Instance)return false;
    H.MagazineDropped=true;
    return true;
}
