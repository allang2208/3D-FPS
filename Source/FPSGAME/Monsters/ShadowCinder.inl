// Ordinary ranged action. Reuse AFPSFireballProjectile's replicated ballistic
// flight, monster intercept solver, thermal target and impact presentation.
namespace ShadowCinder
{
constexpr float ReleaseAt=ShadowContact::ShotFrame, Length=ShadowContact::ShotDuration, Cooldown=ShadowContact::ShotCooldown;
constexpr double Reach=ShadowContact::ShotReach;
inline bool ReadyTarget(const APawn* Target)
{
    return IsValid(Target)&&MonsterTargeting::IsLivingOpponent(Target)&&IsValid(MonsterTargeting::ContactBody(Target));
}
}

bool AShadowWidowLord::CanCinder(const APawn* Candidate) const
{
    if(!CinderClip||!IsValidSpellVictim(Candidate)||ShadowSundialRuntime::Now(GetWorld())<CinderReady)return false;
    const FVector D=Candidate->GetActorLocation()-GetActorLocation();
    return D.SizeSquared()<=FMath::Square(ShadowCinder::Reach)&&FMath::Abs(D.Z)<540.;
}

bool AShadowWidowLord::CanCastAt(const APawn* Candidate) const
{
    if(bPacifiedPeaceful||bSacredFadingOut||!HasAuthority()||State==ENurseState::Dead||!IsValidSpellVictim(Candidate))return false;
    FCollisionQueryParams Sight(SCENE_QUERY_STAT(WidowSight),true,this);
    Sight.AddIgnoredActor(MonsterTargeting::ContactBody(Candidate));
    if(!MagicOcclusion::HasExposure(GetWorld(),Candidate,GetActorLocation()+FVector(0,0,43),Sight,this))return false;
    if(CanCinder(Candidate)||CanSuture(Candidate))return true;
    const FVector Delta=Candidate->GetActorLocation()-GetActorLocation();
    return SundialClip&&ShadowSundialRuntime::Now(GetWorld())>=SundialReady&&
        Delta.SizeSquared2D()<=FMath::Square(960.)&&FMath::Abs(Delta.Z)<120.;
}

bool AShadowWidowLord::PrepareCinder(APawn* Candidate)
{
    if(!HasAuthority()||!CanCinder(Candidate))return false;
    Dial.bCinder=true;
    Dial.Captive=Candidate;
    Dial.Origin=ShadowSutureRuntime::Sole(this);
    Dial.Started=ShadowSundialRuntime::Now(GetWorld());
    ++Dial.Serial;
    AttackClip=CinderClip;
    RecoveryTime=ShadowCinder::Cooldown-ShadowCinder::Length;
    CinderReady=Dial.Started+ShadowCinder::Cooldown;
    bWeaveInBasic=false;
    bCinderSpent=false;
    LastContacts.Reset();Swept.Reset();
    ForceNetUpdate();
    return true;
}

FVector AShadowWidowLord::CastingPalm(bool bLeft) const
{
    static const FName Left[]={TEXT("LeftHand"),TEXT("mixamorig_LeftHand"),TEXT("mixamorig:LeftHand")};
    static const FName Right[]={TEXT("RightHand"),TEXT("mixamorig_RightHand"),TEXT("mixamorig:RightHand")};
    const FVector Forward=GetActorForwardVector();
    for(int I=0;I<3;++I)
    {
        const FName Tag=bLeft?Left[I]:Right[I];
        if(GetMesh()->DoesSocketExist(Tag))
            return GetMesh()->GetSocketLocation(Tag)+Forward*21.+FVector::UpVector*4.;
    }
    return GetActorLocation()+Forward*64.+GetActorRightVector()*(bLeft?-38.:38.)+FVector(0,0,62);
}

void AShadowWidowLord::UpdateCharge()
{
    const double T=Dial.Started>=0.?ShadowSundialRuntime::Now(GetWorld())-Dial.Started:-1.;
    if(!Dial.bCinder||Dial.bLaunched||State!=ENurseState::Attack||T<.075||T>=ShadowCinder::ReleaseAt||
        !EmberCore||(Knockdown&&Knockdown->IsControlling()))
    {
        if(PalmCharge&&PalmCharge->IsActive())PalmCharge->DeactivateImmediate();
        return;
    }
    if(!PalmCharge)
    {
        PalmCharge=NewObject<UNiagaraComponent>(this);
        AddInstanceComponent(PalmCharge);
        PalmCharge->SetAutoActivate(false);
        PalmCharge->SetCastShadow(false);
        PalmCharge->SetAsset(EmberCore);
        PalmCharge->RegisterComponent();
        PalmCharge->AddTickPrerequisiteComponent(GetMesh());
    }
    PalmCharge->SetWorldLocation(CastingPalm(true));
    PalmCharge->SetWorldScale3D(FVector(.08+.84*ShadowDial::Ease(T,.075,.57)));
    if(!PalmCharge->IsActive())
    {
        PalmCharge->SetVariableFloat(TEXT("User.Flight"),0.f);
        PalmCharge->Activate(true);
    }
}

void AShadowWidowLord::ProcessCinder(float Current)
{
    if(bCinderSpent||Current<ShadowCinder::ReleaseAt||!HasAuthority())return;
    bCinderSpent=true;
    APawn* Pawn=Dial.Captive;
    if(!IsValidSpellVictim(Pawn))return;
    const APawn* Body=MonsterTargeting::ContactBody(Pawn);
    if(!IsValid(Body))return;
    const FVector Aim=Body->GetActorLocation();
    const FVector Shoulder=GetActorLocation()+FVector(0,0,43);
    const FVector Muzzle=CastingPalm(true);
    if(FVector::DistSquared(Aim,Muzzle)>FMath::Square(1800.))return;
    // A close player can pass inside the extended arm. Pull the emission point
    // inside the victim distance; never create the projectile beyond the victim.
    const double Distance=FVector::Dist2D(Aim,Shoulder);
    const double Fraction=FMath::Clamp((Distance-32.)/FMath::Max(1.,FVector::Dist2D(Shoulder,Muzzle)),0.,1.);
    const FVector Origin=FMath::Lerp(Shoulder,Muzzle,Fraction);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(WidowLaunch),false,this);
    Query.AddIgnoredActor(Pawn);Query.AddIgnoredActor(Body);
    FHitResult Block;
    if(GetWorld()->SweepSingleByChannel(Block,Shoulder,Origin,FQuat::Identity,ECC_Visibility,FCollisionShape::MakeSphere(14.f),Query)
        ||!MagicOcclusion::HasExposure(GetWorld(),Pawn,Origin,Query,this))return;
    FFireballCast Stats;
    Stats.Damage=FMath::Max(0.f,MagicAttack*CinderDamageMultiplier);Stats.Radius=ShadowContact::ShotRadius;Stats.Speed=1600.f;Stats.Range=1800.f;
    Stats.Gravity=400.f;Stats.Cooldown=ShadowCinder::Cooldown;
    FActorSpawnParameters Spawn;
    Spawn.Owner=this;Spawn.Instigator=this;
    Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Orb=GetWorld()->SpawnActor<AFPSFireballProjectile>(Origin,(Aim-Origin).Rotation(),Spawn);
    if(!Orb)return;
    Orb->PrepareAutonomous(this,Stats,Origin,EmberCore,EmberTrail,EmberBlast,EmberWave,EmberImpactSound);
    Orb->LaunchAt(Aim,Body);
    if(!Orb->IsFlying()){Orb->Destroy();return;}
    Dial.Mark=Origin;Dial.bLaunched=true;Dial.PhaseAt=Current;
    ForceNetUpdate();
}

void AShadowWidowLord::CinderImpact(const FVector& Center,const FFireballCast& CastData,const FHitResult* Direct)
{
    if(!HasAuthority()||CastData.Radius<=0.f)return;
    TArray<APawn*> Victims;
    GatherSpellAreaVictims(Center,CastData.Radius,Victims);
    auto* DirectPawn=Direct?Cast<APawn>(MonsterTargeting::DamageRecipient(Direct->GetActor())):nullptr;
    if(IsValidSpellVictim(DirectPawn))Victims.AddUnique(DirectPawn);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(WidowFireballBlast),false,this);
    for(APawn* Other:Victims)if(IsValid(Other))Query.AddIgnoredActor(Other);
    TSet<APawn*> Resolved;
    for(APawn* Pawn:Victims)
    {
        if(Pawn==this||!IsValidSpellVictim(Pawn)||Resolved.Contains(Pawn))continue;
        float Distance=0.f;
        if(Pawn!=DirectPawn&&!MagicOcclusion::BlastExposure(GetWorld(),this,Pawn,Center,CastData.Radius,Query,Distance))continue;
        Resolved.Add(Pawn);
        const float Damage=ShadowContact::FireDamage(CastData.Damage,Distance,CastData.Radius);
        UGameplayStatics::ApplyDamage(Pawn,Damage,GetController(),this,UStatusMagicDamage::StaticClass());
    }
}
