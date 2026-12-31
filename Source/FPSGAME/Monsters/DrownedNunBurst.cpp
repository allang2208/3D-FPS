#include "DrownedNunLord.h"
#include "DrownedNunTuning.h"
#include "DrownedNunWater.h"
#include "MonsterTargeting.h"
#include "../Combat/RangedAttackQuery.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"

void ADrownedNunLord::BeginBurst()
{
    using namespace DNBalance;
    if(!HasAuthority()||IsMonsterDead()||WardHealth>0.f||Burst.At>=WardStart)return;
    Burst=FDNWardBurst();
    Burst.At=Clock();
    Burst.Origin=GetActorLocation()-FVector(0,0,GetCapsuleComponent()->GetScaledCapsuleHalfHeight()+2.15);
    Burst.BreakDir=LastWardHitRadial.GetSafeNormal(UE_SMALL_NUMBER,GetActorForwardVector());
    // Capture the floor and cover once. This ring is independent of any attack in progress.
    const FVector Base=Burst.Origin;
    FCollisionQueryParams Q(SCENE_QUERY_STAT(DNWardBed),false,this);
    TArray<APawn*> Nearby;
    MonsterTargeting::GatherAreaOpponents(GetWorld(),Base,BurstRange+170.f,Nearby);
    for(APawn* Pawn:Nearby)
    {
        Q.AddIgnoredActor(Pawn);
        if(auto* Body=MonsterTargeting::ContactBody(Pawn))Q.AddIgnoredActor(Body);
    }
    Burst.Limits.Reserve(BurstSectors);Burst.Beds.Reserve(2*BurstSectors);
    for(int32 I=0;I<BurstSectors;++I)
    {
        const FVector Axis=FRotator(0.,360.*I/BurstSectors,0.).Vector();
        const FVector Source=Base+FVector(0,0,57);
        FHitResult Wall;
        float Reach=BurstRange;
        if(RangedAttackQuery::LineTraceSingle(GetWorld(),this,Wall,Source,Source+Axis*BurstRange,ECC_Visibility,Q))
            Reach=FMath::Max(0.f,Wall.Distance-4.f);
        float Floor=0.f;
        for(int32 J=1;J<=2;++J)
        {
            const float R=J*BurstRange*.5f;
            const FVector P=Base+Axis*R+FVector(0,0,Floor);
            if(Reach>=R)
            {
                FHitResult Ground;
                if(GetWorld()->LineTraceSingleByObjectType(Ground,P+FVector(0,0,75),P-FVector(0,0,120),
                    FCollisionObjectQueryParams(ECC_WorldStatic),Q)&&Ground.ImpactNormal.Z>=.55)
                    Floor=float(Ground.ImpactPoint.Z-Base.Z);
                else Reach=FMath::Max(0.f,R-84.f);
            }
            Burst.Beds.Add(int16(FMath::RoundToInt(Floor)));
        }
        Burst.Limits.Add(uint16(Reach));
    }
    BurstVictims.Reset();
    OnRep_Burst();
}
void ADrownedNunLord::OnRep_Burst()
{
    LastWaveRadius=-1.f;
    bWaveLive=!IsMonsterDead()&&Burst.At>=0.&&Burst.Limits.Num()==DNBalance::BurstSectors&&
        Burst.Beds.Num()==DNBalance::BurstSectors*2;
    if(!bWaveLive){BurstWater->ClearSurface();return;}
    BurstWater->SetWorldLocation(Burst.Origin);
    if(GetNetMode()!=NM_DedicatedServer&&!IsRunningDedicatedServer()&&bLoaded&&Clock()-Burst.At<.4)
    {
        LastWardHitRadial=FVector(Burst.BreakDir).GetSafeNormal(UE_SMALL_NUMBER,LastWardHitRadial);
        PlayCue(TEXT("FontDeep"),FVector(Burst.Origin)+FVector(0,0,52),.92f,0,false);
        PlayCue(TEXT("Splash"),FVector(Burst.Origin)+FVector(0,0,68),.61f,0,false);
        TriggerWardBreakVisualLocal();
    }
}
void ADrownedNunLord::AdvanceBurst()
{
    using namespace DNBalance;
    const float Age=float(Clock()-Burst.At);
    const float Radius=WaveProgress(Age)*BurstRange;
    const FVector Base=Burst.Origin;
    if(HasAuthority()&&Age>=BurstLead&&LastWaveRadius<BurstRange)
    {
        const float Prev=FMath::Max(0.f,LastWaveRadius);
        LastWaveRadius=Radius;
        TArray<APawn*> Near;
        MonsterTargeting::GatherAreaOpponents(GetWorld(),Base,Radius+220.f,Near);
        for(APawn* P:Near)
        {
            auto* Victim=Cast<APawn>(MonsterTargeting::DamageRecipient(P));
            if(!MonsterTargeting::IsLivingOpponent(Victim)||BurstVictims.Contains(Victim))continue;
            const auto* Body=MonsterTargeting::ContactBody(Victim);if(!IsValid(Body))Body=Victim;
            const FVector Position=Body->GetActorLocation();
            const FVector V=Position-Base;
            const float Distance=float(V.Size2D());
            const float Width=FMath::Clamp(Body->GetSimpleCollisionRadius(),10.f,90.f);
            const float Half=FMath::Clamp(Body->GetSimpleCollisionHalfHeight(),Width,155.f);
            if(Distance-Width>Radius||Distance+Width<Prev)continue;
            const int32 Sector=(FMath::RoundToInt(FMath::Atan2(V.Y,V.X)*BurstSectors/(2.*PI))+BurstSectors)%BurstSectors;
            if(Distance-Width>Burst.Limits[Sector])continue;
            const float U=FMath::Clamp(Distance*2.f/BurstRange,0.f,2.f);
            const float Mid=Burst.Beds[Sector*2];
            const float Floor=U<=1.f?Mid*U:FMath::Lerp(Mid,float(Burst.Beds[Sector*2+1]),U-1.f);
            if(V.Z-Half>Floor+78.f||V.Z+Half<Floor)continue;
            const FVector From=Base+FVector(0,0,57);
            const FVector To=Position+FVector(0,0,FMath::Clamp(Floor+45.-V.Z,-.5*Half,.5*Half));
            if(!Visible(Victim,From,To))continue;
            BurstVictims.Add(Victim);
            Hurt(Victim,FMath::Max(0.f,MagicAttack*WardBurstDamageMultiplier),From,To,false,90.f);
            if(!IsValid(this)||IsMonsterDead()||!bWaveLive)return;
        }
    }
    if(Age>=BurstLead+BurstTravel+BurstFade||IsMonsterDead())
    {
        BurstWater->ClearSurface();bWaveLive=false;BurstVictims.Reset();
        return;
    }
    if(GetNetMode()!=NM_DedicatedServer&&!IsRunningDedicatedServer()&&Age>=0.f)
        BurstWater->ShowBurst(Age,Burst.Limits,Burst.Beds);
}
