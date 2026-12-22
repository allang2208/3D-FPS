#include "DrownedNunShield.h"
#include "DrownedNunLord.h"
#include "DrownedNunWater.h"
#include "DrownedNunTuning.h"
#include "MonsterCombatComponent.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../FPSGAMECharacter.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Skills/ColdSteelSkillTypes.h"
#include "../UI/ColdSteelDamageNumberSubsystem.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace DNWard
{
    // Game thread only. Empty in worlds without an active ward. On authority retain
    // one extra second of geometry for validated, late player impact receipts.
    static TArray<TWeakObjectPtr<ADrownedNunLord>> Shells;
    static const FName RingNames[]={TEXT("Ripple0"),TEXT("Ripple1"),TEXT("Ripple2"),TEXT("Ripple3")};
    static bool Nearest(UWorld* World,FHitResult& Hit,const FVector& Start,const FVector& End,double Stamp,bool Rewind)
    {
        bool Found=false;
        for(const auto& Ref:Shells)
            if(auto* Nun=Ref.Get();Nun&&Nun->GetWorld()==World&&Nun->ClipWard(Hit,Start,End,Stamp,Rewind))
                Found=true;
        return Found;
    }
    bool Trace(UWorld* World,AActor* Source,FHitResult& Hit,const FVector& Start,const FVector& End,
        ECollisionChannel Channel,const FCollisionQueryParams& Query)
    {
        const bool Solid=RangedAttackQuery::LineTraceSingle(World,Source,Hit,Start,End,Channel,Query);
        if(Shells.IsEmpty()||!Cast<AFPSGAMECharacter>(Source))return Solid;
        if(!Solid)Hit=FHitResult(Start,End);
        return Nearest(World,Hit,Start,End,0.,false)||Solid;
    }
    bool Stop(const FHitResult& Hit,AActor* Shooter,float Damage,const FVector& Direction,
        const FColdSteelSkillShot& Shot,bool Cosmetic)
    {
        auto* Nun=Cast<ADrownedNunLord>(Hit.GetActor());
        if(!Nun||!Nun->IsWardSurface(Hit))return false;
        if(!Cosmetic&&IsValid(Shooter))
        {
            if(Shooter->HasAuthority())Nun->AbsorbBullet(Cast<APawn>(Shooter),Hit,Damage);
            else AColdSteelPlayerState::ForwardHit(Shooter,Hit,Damage,Direction,Shot);
        }
        return true;
    }
    bool ClipReport(FHitResult& Hit,AActor* Shooter,double Stamp)
    {
        if(Shells.IsEmpty()||!IsValid(Shooter))return false;
        const FVector Start=Hit.TraceStart,End=Hit.ImpactPoint;
        return Nearest(Shooter->GetWorld(),Hit,Start,End,Stamp,true);
    }
    void Landed(const FHitResult& Hit,AActor* Shooter,float Applied,const FColdSteelSkillShot& Shot,double Stamp)
    {
        if(Applied<=0.f||!IsValid(Shooter)||!Shooter->HasAuthority()||Shot.bRicochet||Shot.bMelee||Shot.bMeleeStrike)return;
        if(auto* Nun=Cast<ADrownedNunLord>(Hit.GetActor()))
            Nun->ObserveGunContact(Cast<AFPSGAMECharacter>(Shooter),Shot.FireSequence,Stamp);
    }
}

void ADrownedNunLord::ObserveGunContact(APawn* Shooter,uint32 Sequence,double At)
{
    if(!HasAuthority()||!bLoaded||IsMonsterDead()||!IsValid(Shooter)||!Shooter->IsPlayerControlled())return;
    const double Now=Clock();
    if(Now<WardStart+DNBalance::WardLife)return;
    if(FVector::DistSquared2D(Shooter->GetActorLocation(),GetActorLocation())<FMath::Square(DNBalance::PressureRange))return;
    // Receipt time is the time of contact (including bullet flight), never a client duration.
    const double Stamp=At>0.&&FMath::IsFinite(At)?FMath::Clamp(At,Now-.9,Now):Now;
    if(Stamp<WardStart+DNBalance::WardLife)return;
    for(auto It=Pressure.CreateIterator();It;++It)
        if(!It.Key().IsValid()||Stamp-It.Value().Last>DNBalance::PressureWindow+.9)It.RemoveCurrent();
    auto& Series=Pressure.FindOrAdd(Shooter);
    // One shell or quincunx counts once, even when several pellets arrive together.
    if((Sequence&&Sequence==Series.Sequence)||Stamp-Series.Last<.065)return;
    const bool Sustained=Stamp-Series.Previous<=DNBalance::PressureWindow;
    Series.Previous=Series.Last;Series.Last=Stamp;Series.Sequence=Sequence;
    if(!Sustained||Now<WardStart+DNBalance::WardCooldown||Motion.Action==EDNAction::Stun||Combat->StunSecondsRemaining()>0.f)return;
    if(const auto* Status=Combat->ResolveStatusComponent();Status&&(Status->IsFrozen()||Status->IsPetrified()||Status->IsStunned()))return;
    WardHealth=FMath::Max(1.f,WardCapacity);
    WardStart=Now;
    Pressure.Reset();
    OnRep_Ward();
    ForceNetUpdate();
}

void ADrownedNunLord::ResetWard()
{
    DNWard::Shells.RemoveAllSwap([this](const TWeakObjectPtr<ADrownedNunLord>& P){return !P.IsValid()||P.Get()==this;});
    bWardRegistered=false;WardHistory.Reset();Pressure.Reset();
    bWaveLive=false;BurstVictims.Reset();
    if(BurstWater)BurstWater->ClearSurface();
    if(HasAuthority()){WardStart=-100.;WardHealth=0.f;Burst=FDNWardBurst();}
    if(Ward)Ward->SetVisibility(false);
}
void ADrownedNunLord::OnRep_Ward()
{
    WardHistory.Reset();RippleSlot=0;LastSplash=-100.;
    if(WardOptics)
        for(const FName& Name:DNWard::RingNames)WardOptics->SetVectorParameterValue(Name,FLinearColor(0,0,0,-10));
    UpdateWard();
    if(bLoaded&&WardHealth>0.f&&bWardRegistered&&GetNetMode()!=NM_DedicatedServer&&Clock()-WardStart<.35)
        PlayCue(TEXT("Tide"),GetActorLocation(),.52f,0.f,true);
}
void ADrownedNunLord::UpdateWard()
{
    if(!GetWorld()||!Ward)return;
    const double Now=Clock(),Age=Now-WardStart;
    const bool Keep=WardStart>=0.&&!IsMonsterDead()&&Age<DNBalance::WardLife+(HasAuthority()?1.:0.);
    if(HasAuthority()&&WardHealth>0.f&&Age>=DNBalance::WardLife)
    {
        // Time expiry spends no remaining durability and never detonates.
        WardHealth=0.f;
        ForceNetUpdate();
    }
    const bool Active=Keep&&WardHealth>0.f&&Age<DNBalance::WardLife;
    if(Keep!=bWardRegistered)
    {
        if(Keep)DNWard::Shells.AddUnique(this);
        else DNWard::Shells.RemoveAllSwap([this](const TWeakObjectPtr<ADrownedNunLord>& P){return !P.IsValid()||P.Get()==this;});
        bWardRegistered=Keep;
    }
    if(HasAuthority()&&Active&&(WardHistory.IsEmpty()||Now-WardHistory.Last().At>=.03))
    {
        if(WardHistory.Num()>=36)WardHistory.RemoveAt(0,1,EAllowShrinking::No);
        WardHistory.Add(FWardSample{Now,GetActorLocation()});
    }
    if(!Keep)WardHistory.Reset();
    if(GetNetMode()==NM_DedicatedServer||!WardOptics)return;
    if(Active)WardOptics->SetScalarParameterValue(TEXT("WardAge"),float(FMath::Max(0.,Age)));
    if(Ward->IsVisible()!=Active)
    {
        Ward->SetVisibility(Active);
        if(!Active&&Age>=DNBalance::WardLife&&!IsMonsterDead())PlayCue(TEXT("Fall"),GetActorLocation(),.42f,0.f,true);
    }
}
bool ADrownedNunLord::IsWardSurface(const FHitResult& Hit) const
{
    return Ward&&Hit.GetComponent()==Ward.Get();
}
bool ADrownedNunLord::ClipWard(FHitResult& Hit,const FVector& Start,const FVector& End,double Stamp,bool bRewind)
{
    if(IsMonsterDead()||WardStart<0.||!Ward||Start.ContainsNaN()||End.ContainsNaN())return false;
    const double Now=Clock();
    const double At=bRewind&&Stamp>0.&&FMath::IsFinite(Stamp)?FMath::Clamp(Stamp,Now-.9,Now):Now;
    if(At<WardStart||At>=WardStart+DNBalance::WardLife)return false;
    // Historical contacts can be stopped during the short rewind tail, but can
    // never pay into a second burst or into the character's health.
    if(WardHealth<=0.f&&(!bRewind||(Burst.At>=WardStart&&At>=Burst.At)))return false;
    FVector Center=GetActorLocation();
    if(bRewind&&!WardHistory.IsEmpty())
    {
        int32 I=WardHistory.Num()-1;
        while(I>0&&At<WardHistory[I].At)--I;
        const auto& A=WardHistory[I];
        const FWardSample B=WardHistory.IsValidIndex(I+1)?WardHistory[I+1]:FWardSample{Now,Center};
        Center=FMath::Lerp(A.Center,B.Center,FMath::Clamp((At-A.At)/FMath::Max(.00001,B.At-A.At),0.,1.));
    }
    const FVector Axis=DNBalance::WardAxes();
    const FVector Q=(Start-Center)/Axis,D=(End-Start)/Axis;
    const double A=D.SizeSquared(),B=Q.Dot(D),C=Q.SizeSquared()-1.;
    const double Disc=B*B-A*C;
    if(A<1.e-14||Disc<0.)return false;
    const double Length=(End-Start).Size();
    const bool Inside=C<0.;
    // A round spawned inside the ward can never bypass it by firing into the body.
    const bool Body=Hit.bBlockingHit&&Hit.GetActor()==this;
    const double T=Inside&&Body?0.:(-B+(Inside?1.:-1.)*FMath::Sqrt(Disc))/A;
    const double MaxDistance=Hit.bBlockingHit?(Hit.ImpactPoint-Start).Size():Length;
    // Only a reported contact on this shell gets a small network quantisation allowance.
    const double Slack=bRewind&&Body?6.:0.;
    if(T<0.||T*Length>MaxDistance+Slack||T*Length>Length+Slack)return false;
    const FVector Radial=(Q+D*T).GetSafeNormal(UE_SMALL_NUMBER,-D.GetSafeNormal());
    const FVector Point=Center+Axis*Radial;
    const FVector Normal=(Radial/Axis).GetSafeNormal();
    Hit=FHitResult(this,Ward.Get(),Point,Normal);
    Hit.bBlockingHit=true;Hit.ImpactPoint=Hit.Location=Point;
    Hit.ImpactNormal=Normal;Hit.Normal=Radial;
    Hit.TraceStart=Start;Hit.TraceEnd=End;Hit.Time=float(FMath::Clamp(T,0.,1.));
    Hit.Distance=float((Point-Start).Size());
    return true;
}

bool ADrownedNunLord::GetWardVitals(float& Out,float& Max) const
{
    Out=Max=0.f;
    if(WardHealth<=0.f||IsMonsterDead())return false;
    // A controller can read the meter before the actor's tick. Do not run a
    // second expiry clock and hide the bar a frame before the visible water.
    if(WardOptics ? !Ward->IsVisible() : Clock()>=WardStart+DNBalance::WardLife)return false;
    Out=WardHealth;Max=FMath::Max(1.f,WardCapacity);return true;
}
void ADrownedNunLord::OnRep_WardHealth(){UpdateWard();}
void ADrownedNunLord::AbsorbBullet(APawn* Shooter,const FHitResult& Hit,float Damage)
{
    if(!HasAuthority()||IsMonsterDead()||!IsValid(Shooter)||!IsWardSurface(Hit))return;
    if(WardHealth<=0.f||Damage<=0.f||!FMath::IsFinite(Damage)||Clock()>=WardStart+DNBalance::WardLife)return;
    const float Absorbed=FMath::Min(WardHealth,Damage);
    WardHealth-=Absorbed;
    MulticastWardContact(Shooter,Hit.ImpactPoint,Hit.Normal,Clock(),Absorbed);
    if(WardHealth<=0.f)
    {
        UpdateWard();
        BeginBurst();
    }
    ForceNetUpdate();
}
void ADrownedNunLord::MulticastWardContact_Implementation(APawn* Shooter,FVector_NetQuantize10 Point,
    FVector_NetQuantizeNormal Radial,double At,float Absorbed)
{
    if(GetNetMode()==NM_DedicatedServer||IsMonsterDead())return;
    if(IsValid(Shooter)&&Shooter->IsLocallyControlled())
        if(auto* PC=Cast<APlayerController>(Shooter->GetController()))
            if(auto* GI=GetGameInstance())
                if(auto* Bus=GI->GetSubsystem<UColdSteelDamageNumberSubsystem>())Bus->PushDamageNumber(this,PC,Point,Absorbed,false,false,Absorbed>=80.f,false,Absorbed);
    if(!WardOptics||At<WardStart||Clock()-At>.64)return;
    // Store radial coordinates so ripples move with the shield and cross its UV seam.
    WardOptics->SetVectorParameterValue(DNWard::RingNames[RippleSlot],FLinearColor(Radial.X,Radial.Y,Radial.Z,float(At-WardStart)));
    RippleSlot=(RippleSlot+1)%UE_ARRAY_COUNT(DNWard::RingNames);
    if(At-LastSplash>=.115)
    {
        LastSplash=At;
        PlayCue(TEXT("Splash"),Point,.31f,0.f,false);
    }
}
