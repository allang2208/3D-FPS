// Included only by ShadowWidowLord.cpp. The blocking surface is the V11
// lancet/backplate on Spine2, independent of the swinging SW_Plumb.
namespace ShadowPlate
{
struct FBand { double Low,High,HalfWidth; };
constexpr FBand Bands[]={
    {115.6,119.,3.2},{119.,122.,6.8},{122.,151.,10.2},
    {151.,155.,9.1},{155.,159.,6.4},{159.,162.4,3.1}
};
constexpr double Front=27.2;
// The imported Hips body is the first visibility hit even at the centre of
// the breastplate (about 26 cm ahead of it on the idle). Only refine a torso
// proxy hit. A head/arm or a different actor must remain an ordinary contact.
inline bool TorsoProxy(const FHitResult& Hit)
{
    static const FName TorsoNames[]={TEXT("Hips"),TEXT("Spine"),TEXT("Spine1"),TEXT("Spine2"),
        TEXT("mixamorig_Hips"),TEXT("mixamorig_Spine"),TEXT("mixamorig_Spine1"),TEXT("mixamorig_Spine2")};
    for(const FName Name:TorsoNames)if(Hit.BoneName==Name)return true;
    return false;
}
enum class EContact : uint8 { None, Panel, Knot };
inline EContact ResolveSurface(const FSample& Pose,FVector Point,FVector Travel,bool bProxy,
    double KnotRadius,FVector& At,FVector& Normal)
{
    Normal=Pose.Frame.GetUnitAxis(EAxis::Y);
    const FVector P=Pose.Frame.InverseTransformPosition(Point);
    const FVector D=Pose.Frame.InverseTransformVector(Travel);
    if(D.Y>=-.035||P.ContainsNaN()||D.ContainsNaN())return EContact::None;
    // A bounded segment, clipped to each real box in the moving Spine2 frame.
    // This extends ONLY the ray behind the proxy, never the size of the panel.
    const double Limit=bProxy?86.:6.;
    double Closest=Limit+1.;
    EContact Contact=EContact::None;
    for(const auto& Band:Bands)
    {
        double Enter=FMath::Max(-5.,(Front-P.Y)/D.Y);
        double Exit=FMath::Min(Limit,(Front-4.4-P.Y)/D.Y);
        if(Enter>Exit||Enter>=Closest)continue;
        const auto Clip=[&](double Pos,double Delta,double Lo,double Hi)
        {
            if(FMath::Abs(Delta)<1.e-7)return Pos>=Lo&&Pos<=Hi;
            const double T0=(Lo-Pos)/Delta,T1=(Hi-Pos)/Delta;
            Enter=FMath::Max(Enter,FMath::Min(T0,T1));
            Exit=FMath::Min(Exit,FMath::Max(T0,T1));
            return Enter<=Exit;
        };
        if(Clip(P.X,D.X,-Band.HalfWidth,Band.HalfWidth)&&Clip(P.Z,D.Z,Band.Low,Band.High)&&Enter<Closest)
        {
            Closest=Enter;
            Contact=EContact::Panel;
        }
    }
    // The same coarse body can also hide the exposed knot. Use the nearer
    // intersection rather than testing only up to the first skeletal hit.
    if(Pose.bKnot&&KnotRadius>0.)
    {
        const FVector Offset=Pose.Knot-Point;
        const double T=FVector::DotProduct(Offset,Travel);
        const double Root=KnotRadius*KnotRadius-(Offset-Travel*T).SizeSquared();
        if(Root>=0.)
        {
            const double Half=FMath::Sqrt(Root);
            const double First=FMath::Max(-5.,T-Half);
            if(T+Half>=-5.&&First<=Limit&&First<Closest)
            {
                Closest=First;
                Contact=EContact::Knot;
            }
        }
    }
    if(Contact!=EContact::None)At=Point+Travel*Closest;
    return Contact;
}
inline bool BeyondCover(AShadowWidowLord* Lord,AActor* Source,FVector From,FVector At)
{
    if(FVector::DistSquared(From,At)<1.)return false;
    FCollisionQueryParams Q(SCENE_QUERY_STAT(ShadowWardReceipt),true,Source);
    Q.AddIgnoredActor(Lord);
    FHitResult Obstruction;
    return MagicOcclusion::TraceBlocker(Lord->GetWorld(),From,At,Q,Obstruction,Source);
}
inline FVector BounceDirection(FVector Incoming,FVector Normal)
{
    return FMath::GetReflectionVector(Incoming.GetSafeNormal(),Normal.GetSafeNormal()).GetSafeNormal();
}
inline bool Live(const AShadowWidowLord* Lord)
{
    return IsValid(Lord)&&Lord->State!=ENurseState::Dead&&Lord->Health>0.f;
}
}

void AShadowWidowLord::BeginPlay()
{
    Super::BeginPlay();
    if(!HasAuthority()&&GetMesh())
    {
        GetMesh()->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
        if(Dial.Started>=0.)OnRep_Dial();
    }
    // Late-join & deferred-spawn safety: never bind hostile reflecting chestplate when peaceful, player ally, or dissolving!
    if(State!=ENurseState::Dead && !bPacifiedPeaceful && !bPlayerAlly && !bSacredFadingOut)
    {
        BindPlate();
    }
    if(bPlayerAlly && !bSacredFadingOut && State!=ENurseState::Dead)
    {
        OnRep_PlayerAlly();
    }
    else if(bPacifiedPeaceful)
    {
        OnRep_PacifiedPeaceful();
    }
    if(bSacredFadingOut)
    {
        OnRep_SacredFade();
    }
    if(BarrierShatterStartedAt>=0.0 && !IsWidowDedicatedServer())
    {
        OnRep_BarrierShatter();
    }
}

void AShadowWidowLord::BindPlate()
{
    if(!GetMesh()||!GetMesh()->GetSkeletalMeshAsset()||!PlateParts.IsEmpty())return;
    const auto& Ref=GetMesh()->GetSkeletalMeshAsset()->GetRefSkeleton();
    int32 Id=INDEX_NONE;
    for(const TCHAR* Candidate:{TEXT("mixamorig_Spine2"),TEXT("mixamorig:Spine2"),TEXT("Spine2")})
    {
        Id=Ref.FindBoneIndex(FName(Candidate));
        if(Id!=INDEX_NONE)break;
    }
    // The mount parent also works if the FBX importer renamed Mixamo prefixes.
    if(Id==INDEX_NONE)
    {
        const int32 P=Ref.FindBoneIndex(TEXT("SW_Plumb"));
        if(P!=INDEX_NONE)Id=Ref.GetParentIndex(P);
    }
    if(Id==INDEX_NONE)return;
    PlateBone=Ref.GetBoneName(Id);
    FTransform Rest=Ref.GetRefBonePose()[Id];
    for(int32 ParentId=Ref.GetParentIndex(Id);ParentId!=INDEX_NONE;ParentId=Ref.GetParentIndex(ParentId))
        Rest=Rest*Ref.GetRefBonePose()[ParentId];
    PlateReferenceInverse=Rest.Inverse();
    for(const auto& Band:ShadowPlate::Bands)
    {
        const FName PartName(*FString::Printf(TEXT("SW_Plate_%d"),PlateParts.Num()));
        UBoxComponent* Part=NewObject<UBoxComponent>(this,PartName);
        AddInstanceComponent(Part);
        Part->SetupAttachment(GetMesh(),PlateBone);
        Part->SetRelativeTransform(FTransform(FVector(0,ShadowPlate::Front-2.2,(Band.Low+Band.High)*.5))*PlateReferenceInverse);
        Part->InitBoxExtent(FVector(Band.HalfWidth,2.2,(Band.High-Band.Low)*.5));
        Part->SetCanEverAffectNavigation(false);
        Part->SetGenerateOverlapEvents(false);
        Part->SetCollisionObjectType(ECC_WorldDynamic);
        Part->SetCollisionResponseToAllChannels(ECR_Ignore);
        Part->SetCollisionResponseToChannel(ECC_Visibility,ECR_Block);
        Part->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
        Part->SetHiddenInGame(true);
        Part->RegisterComponent();
        PlateParts.Add(Part);
    }
}

ShadowPlate::FSample AShadowWidowLord::PlatePose() const
{
    ShadowPlate::FSample Sample{};
    Sample.Frame=PlateReferenceInverse*GetMesh()->GetSocketTransform(PlateBone,RTS_World);
    Sample.At=ShadowSundialRuntime::Now(GetWorld());
    Sample.bKnot=ThreadKnot&&ThreadKnot->GetCollisionEnabled()!=ECollisionEnabled::NoCollision;
    if(Sample.bKnot)Sample.Knot=ThreadKnot->GetComponentLocation();
    return Sample;
}

bool ShadowPlate::PredictStop(const FHitResult& Hit)
{
    const auto* Lord=Cast<AShadowWidowLord>(Hit.GetActor());
    if(!Live(Lord)||Lord->PlateParts.IsEmpty())return false;
    if(Lord->PlateParts.Contains(Cast<UBoxComponent>(Hit.GetComponent()))||Hit.GetComponent()==Lord->ThreadKnot)return true;
    FVector At,Normal;
    const FVector Travel=(Hit.ImpactPoint-Hit.TraceStart).GetSafeNormal();
    return ResolveSurface(Lord->PlatePose(),Hit.ImpactPoint,Travel,TorsoProxy(Hit),
        Lord->ThreadKnot->GetScaledSphereRadius(),At,Normal)!=EContact::None;
}

bool ShadowPlate::Intercept(const FHitResult& Hit,AActor* Source,FVector Incoming,float Damage,EKind Kind,
    float Speed,FVector* OutDirection)
{
    auto* Lord=Cast<AShadowWidowLord>(Hit.GetActor());
    if(!Live(Lord)||!Lord->HasAuthority()||Lord->PlateParts.IsEmpty()||!IsValid(Source)||Source==Lord||
       RangedAttackQuery::IsFriendlyUnit(Source,Lord))return false;
    const FVector Travel=Incoming.GetSafeNormal();
    if(Travel.IsNearlyZero()||Travel.ContainsNaN())return false;
    const FSample Sample=Lord->PlatePose();
    FVector At=Hit.ImpactPoint,Normal=Sample.Frame.GetUnitAxis(EAxis::Y);
    const bool Bullet=Kind==EKind::Bullet;
    const bool DirectKnot=Lord->ThreadKnot&&Hit.GetComponent()==Lord->ThreadKnot;
    if(DirectKnot&&!Bullet)return false;
    EContact Contact=DirectKnot?EContact::Knot:EContact::Panel;
    if(!DirectKnot&&Lord->PlateParts.Contains(Cast<UBoxComponent>(Hit.GetComponent())))
    {
        if(FVector::DotProduct(Travel,Normal)>=-.035)
        {
            if(Bullet)return false;
            Normal=Hit.ImpactNormal.GetSafeNormal();
            if(FVector::DotProduct(Travel,Normal)>=-.035)return false;
        }
    }
    else if(!DirectKnot)
    {
        Contact=ResolveSurface(Sample,Hit.ImpactPoint,Travel,TorsoProxy(Hit),
            Bullet?Lord->ThreadKnot->GetScaledSphereRadius():0.,At,Normal);
        if(Contact==EContact::None)return false;
        if(BeyondCover(Lord,Source,Hit.ImpactPoint,At))return false;
    }
    if(Contact==EContact::Knot)
    {
        if(!Sample.bKnot)return false;
        Lord->SetStitchPhase(uint8(ShadowDial::Stitch::Severed),float(Sample.At-Lord->Dial.Started));
        return true;
    }
    const FVector Reflected=BounceDirection(Travel,Normal);
    if(OutDirection)*OutDirection=Reflected;
    Lord->BlockAt(Source,At,Reflected,Damage,Speed,Kind);
    return true;
}

bool ShadowPlate::ResolveReport(FHitResult& Hit,AActor* Shooter,float Damage,double Stamp)
{
    auto* Lord=Cast<AShadowWidowLord>(Hit.GetActor());
    if(!Live(Lord)||!Lord->HasAuthority()||Lord->PlateParts.IsEmpty()||!IsValid(Shooter))return false;
    const FSample Current=Lord->PlatePose();
    if(!FMath::IsFinite(Stamp)||Stamp<=0.)Stamp=Current.At;
    const FSample* Sample=&Current;
    if(Current.At-Stamp>=0.&&Current.At-Stamp<=.6)
        for(const FSample& S:Lord->PlateHistory)
            if(FMath::Abs(S.At-Stamp)<FMath::Abs(Sample->At-Stamp))Sample=&S;
    const FVector Start=Hit.TraceStart,Travel=(Hit.ImpactPoint-Start).GetSafeNormal();
    if(Travel.IsNearlyZero()||Travel.ContainsNaN())return false;
    // The generic player report replaces the physics bone with a nearest bone.
    // Reconstruct the torso proxy from the server pose instead of trusting either name.
    FVector At,Normal;
    const double Radius=Lord->ThreadKnot->GetScaledSphereRadius();
    auto Contact=ResolveSurface(*Sample,Hit.ImpactPoint,Travel,true,Radius,At,Normal);
    // After join, the replicated pin can precede the GameState clock correction.
    // Never let a pre-pin chest sample mask a knot hit in the authoritative pose.
    // Only a real, first-surface hit during this cast can replace that sample.
    if(!Sample->bKnot&&Current.bKnot&&Stamp>=Lord->Dial.Started&&
        Sample->At<Lord->Dial.Started+Lord->Dial.PhaseAt)
    {
        FVector LiveAt,LiveNormal;
        if(ResolveSurface(Current,Hit.ImpactPoint,Travel,true,Radius,LiveAt,LiveNormal)==EContact::Knot)
        {
            Contact=EContact::Knot;
            At=LiveAt;
            Normal=LiveNormal;
        }
    }
    if(Contact==EContact::None)return false;
    if(BeyondCover(Lord,Shooter,Start,At))return true;
    if(Contact==EContact::Knot)
    {
        if(Current.bKnot&&Stamp>=Lord->Dial.Started)
            Lord->SetStitchPhase(uint8(ShadowDial::Stitch::Severed),float(Current.At-Lord->Dial.Started));
        return true;
    }
    Lord->BlockAt(Shooter,At,BounceDirection(Travel,Normal),Damage,18500.f,EKind::Bullet);
    return true;
}

void AShadowWidowLord::BlockAt(AActor* Source,const FVector& At,const FVector& Dir,float Power,float Speed,ShadowPlate::EKind Kind)
{
    using namespace ShadowPlate;
    if(!HasAuthority()||State==ENurseState::Dead)return;
    const double Now=ShadowSundialRuntime::Now(GetWorld());
    APawn* FiringPawn=Cast<APawn>(Source);
    if(!FiringPawn)FiringPawn=Source->GetInstigator();
    const float Base=FMath::IsFinite(Power)?FMath::Max(0.f,Power):0.f;
    const float ReflectedDamage=Base*FMath::Clamp(ReturnScale,0.f,1.f);
    const float Flight=FMath::Clamp(Speed>0.f?Speed:16000.f,500.f,40000.f);
    if(Kind==EKind::Fireball)
    {
        // The incoming orb ends without detonating. The outgoing orb belongs to
        // the lord and uses the same replicated flight and occluded NPC blast.
        const FVector Muzzle=At+Dir*16.;
        FActorSpawnParameters Params;
        Params.Owner=this;Params.Instigator=this;
        Params.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        auto* Orb=GetWorld()->SpawnActor<AFPSFireballProjectile>(Muzzle,Dir.Rotation(),Params);
        if(Orb)
        {
            FFireballCast Stats;
            Stats.Damage=ReflectedDamage;Stats.Radius=ShadowContact::ShotRadius;
            Stats.Speed=Flight;Stats.Gravity=0.f;Stats.Range=1800.f;
            Orb->PrepareAutonomous(this,Stats,Muzzle,EmberCore,EmberTrail,EmberBlast,EmberWave,EmberImpactSound);
            Orb->LaunchAt(Muzzle+Dir*Stats.Range);
            if(!Orb->IsFlying())Orb->Destroy();
        }
    }
    else if(Kind!=EKind::Bounce&&ReflectedDamage>0.f)
    {
        FReturn Shot{};
        Shot.At=At+Dir*1.5;Shot.Dir=Dir;Shot.Speed=Flight;Shot.Kind=Kind;
        Shot.Damage=ReflectedDamage;Shot.Remaining=FMath::Min(3200.f,Flight*1.8f);
        Reflections.Add(Shot);
    }
    // A pending pulse cannot be restarted by sustained fire. The metal still
    // blocks every contact while the warning is visible.
    if(PlateBurst.Started<0.||PlateBurst.bFired)
    {
        if(++PlateCount>=FMath::Clamp(BlocksPerBurst,1,100))
        {
            PlateCount=0;
            PlateBurst.Origin=ShadowSutureRuntime::Sole(this);
            PlateBurst.Warning=FMath::Max(.15f,BurstWarning);
            PlateBurst.Radius=FMath::Max(50.f,BurstRadius);
            PlateBurst.Started=Now;PlateBurst.bFired=false;
            ++PlateBurst.Serial;
            ForceNetUpdate();
        } // Normal pips replicate at the actor cadence. Only arming needs urgency.
    }
    MulticastPlateContact(FiringPawn,At,Dir,Flight,uint8(Kind),Now);
}

void AShadowWidowLord::MulticastPlateContact_Implementation(APawn* FiringPawn,FVector_NetQuantize10 Contact,
    FVector_NetQuantizeNormal Direction,float Speed,uint8 Kind,double At)
{
    if(GetNetMode()==NM_DedicatedServer)return;
    if(IsValid(FiringPawn)&&FiringPawn->IsLocallyControlled())
    {
        if(auto* PC=Cast<APlayerController>(FiringPawn->GetController()))
            if(auto* Bus=GetGameInstance()->GetSubsystem<UColdSteelDamageNumberSubsystem>())
                Bus->PushImmunity(this,PC,Contact);
    }
    const double Now=ShadowSundialRuntime::Now(GetWorld());
    if(Now-At>.65)return;
    if(Glints.Num()>=32)Glints.RemoveAt(0);
    Glints.Add(ShadowPlate::FFlash{Contact,Direction,FMath::Max(At,Now-.055),Speed,ShadowPlate::EKind(Kind)});
    if(ShadowPlate::EKind(Kind)!=ShadowPlate::EKind::Bounce&&ShadowPlate::EKind(Kind)!=ShadowPlate::EKind::Fireball)
    {
        const double Reach=FMath::Min(3200.,double(Speed)*1.8);
        FCollisionQueryParams Q(SCENE_QUERY_STAT(ShadowTrailStop),false,this);
        FHitResult Stop;
        Glints.Last().EndCM=RangedAttackQuery::TraceToPlayer(GetWorld(),this,Stop,Contact,Contact+Direction*Reach,0.f,Q)
            ?float(Stop.Distance):float(Reach);
    }
    if(Now-LastClangAt>.068)
    {
        if(const auto* Cue=RitualSounds.Find(TEXT("Lock"));Cue&&*Cue)
            UGameplayStatics::PlaySoundAtLocation(this,Cue->Get(),Contact,.74f,.73f,0.f,RitualAttenuation);
        LastClangAt=Now;
    }
    NextPlatePaint=0.;
}

void AShadowWidowLord::DetonatePlate()
{
    if(!HasAuthority()||PlateBurst.bFired||PlateBurst.Started<0.||State==ENurseState::Dead)return;
    PlateBurst.bFired=true;
    ForceNetUpdate();
    const FVector Floor=PlateBurst.Origin,From=Floor+FVector(0,0,94);
    TArray<APawn*> Victims;
    MonsterTargeting::GatherAreaOpponents(GetWorld(),From,PlateBurst.Radius+90.f,Victims);
    FCollisionQueryParams Q(SCENE_QUERY_STAT(ShadowPlateBlast),true,this);
    for(const APawn* Other:Victims)
    {
        if(!IsValid(Other))continue;
        Q.AddIgnoredActor(Other);
        if(auto* Body=MonsterTargeting::ContactBody(Other))Q.AddIgnoredActor(Body);
    }
    TSet<APawn*> Resolved;
    for(APawn* Victim:Victims)
    {
        if(Victim==this||Resolved.Contains(Victim)||!MonsterTargeting::IsLivingOpponent(Victim))continue;
        const APawn* Body=MonsterTargeting::ContactBody(Victim);
        if(!IsValid(Body))continue;
        const FVector Feet=ShadowSutureRuntime::Sole(Body);
        if(FVector::DistSquared2D(Feet,Floor)>FMath::Square(double(PlateBurst.Radius))||FMath::Abs(Feet.Z-Floor.Z)>170.)continue;
        // Re-query solid cover at detonation. An exposed hand or a weapon
        // protruding past a pillar is not a reason to damage a protected torso.
        FHitResult Block;
        if(MagicOcclusion::TraceBlocker(GetWorld(),From,Body->GetActorLocation(),Q,Block,this))continue;
        Resolved.Add(Victim);
        UGameplayStatics::ApplyDamage(Victim,FMath::Max(0.f,MagicAttack*PlateBurstDamageMultiplier),GetController(),this,UStatusMagicDamage::StaticClass());
        if(!IsValid(this)||State==ENurseState::Dead)return;
    }
}

void AShadowWidowLord::DisablePlate()
{
    for(auto& Part:PlateParts)if(Part&&Part->IsCollisionEnabled())Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    if(WardGlow)WardGlow->SetVisibility(false);
    if(WardFire)WardFire->SetVisibility(false);
    if(WardLight)WardLight->SetVisibility(false);
    Glints.Reset();PlateHistory.Reset();Reflections.Reset();
    if(HasAuthority()&&(PlateBurst.Started>=0.||PlateCount))
    {
        PlateBurst.Started=-1.;PlateCount=0;ForceNetUpdate();
    }
}

void AShadowWidowLord::TickPlate(float DeltaSeconds)
{
    if(State==ENurseState::Dead){DisablePlate();return;}
    const double Now=ShadowSundialRuntime::Now(GetWorld());
    if(HasAuthority())
    {
        // Only remote receipts need pose history. Bounded storage, no per-frame shifts.
        if(GetNetMode()!=NM_Standalone&&!PlateBone.IsNone()&&Now-LastPlateSample>=.016)
        {
            if(PlateHistory.Num()<40)PlateHistory.Add(PlatePose());
            else PlateHistory[PlateWriteIndex]=PlatePose();
            PlateWriteIndex=(PlateWriteIndex+1)%40;
            LastPlateSample=Now;
        }
        if(PlateBurst.Started>=0.&&!PlateBurst.bFired&&Now>=PlateBurst.Started+PlateBurst.Warning)
            DetonatePlate();
        if(!IsValid(this)||State==ENurseState::Dead)return;
        FCollisionQueryParams Query(SCENE_QUERY_STAT(ShadowPlateReturn),true,this);
        for(int32 I=Reflections.Num()-1;I>=0;--I)
        {
            const auto Shot=Reflections[I];
            const double Step=FMath::Min(Shot.Remaining,Shot.Speed*DeltaSeconds);
            const FVector Next=Shot.At+Shot.Dir*Step;
            FHitResult Hit;
            if(RangedAttackQuery::TraceToPlayer(GetWorld(),this,Hit,Shot.At,Next,
                Shot.Kind==ShadowPlate::EKind::Bullet?0.f:3.f,Query))
            {
                Reflections.RemoveAtSwap(I,1,EAllowShrinking::No);
                auto* Victim=Cast<APawn>(MonsterTargeting::DamageRecipient(Hit.GetActor()));
                if(Victim&&MonsterTargeting::IsLivingOpponent(Victim))
                {
                    const bool Magic=Shot.Kind==ShadowPlate::EKind::Ice||Shot.Kind==ShadowPlate::EKind::Blade;
                    UGameplayStatics::ApplyPointDamage(Victim,Shot.Damage,Shot.Dir,Hit,GetController(),this,
                        Magic?UStatusMagicDamage::StaticClass():UDamageType::StaticClass());
                    if(!IsValid(this)||State==ENurseState::Dead)return;
                }
            }
            else if(Step>=Shot.Remaining)Reflections.RemoveAtSwap(I,1,EAllowShrinking::No);
            else {Reflections[I].At=Next;Reflections[I].Remaining-=float(Step);}
        }
    }
    if(GetNetMode()!=NM_DedicatedServer)PaintPlate(Now);
}

void AShadowWidowLord::PaintPlate(double Now)
{
    using namespace ShadowDial;
    const double Age=Now-PlateBurst.Started;
    const double After=Age-PlateBurst.Warning;
    const bool Bursting=PlateBurst.Started>=0.&&Age>=0.&&After<.83;
    Glints.RemoveAllSwap([Now](const ShadowPlate::FFlash& F)
    {
        return Now-F.Started>FMath::Max(.26,double(F.EndCM)/FMath::Max(1.f,F.Speed)+.045);
    },EAllowShrinking::No);
    if((!Bursting&&Glints.IsEmpty()&&!PlateCount)||!ThreadMaterial)
    {
        if(WardGlow&&WardGlow->IsVisible())WardGlow->SetVisibility(false);
        if(WardFire&&WardFire->IsVisible())WardFire->SetVisibility(false);
        if(WardLight&&WardLight->IsVisible())WardLight->SetVisibility(false);
        return;
    }
    if(NextPlatePaint>Now&&NextPlatePaint-Now<.1)return;
    NextPlatePaint=Now+(Bursting||!Glints.IsEmpty()?1./55.:1./24.);
    const FVector Anchor=Bursting?FVector(PlateBurst.Origin):GetActorLocation();
    FVector Eye=GetActorLocation()-GetActorForwardVector()*480.;FRotator View;
    ShadowSundialRuntime::LocalView(GetWorld(),Eye,View);
    if(!Bursting&&Glints.IsEmpty()&&FVector::DistSquared(Eye,Anchor)>FMath::Square(2800.))
    {
        if(WardGlow&&WardGlow->IsVisible())WardGlow->SetVisibility(false);
        if(WardFire&&WardFire->IsVisible())WardFire->SetVisibility(false);
        if(WardLight&&WardLight->IsVisible())WardLight->SetVisibility(false);
        return;
    }
    const auto Local=[&](FVector P)->V
    {
        P=(P-Anchor)*.01;return{P.X,-P.Y,P.Z};
    };
    Pose P{};P.eye=Local(Eye);
    ShadowSundialRuntime::FDraw Geo;
    Painter<ShadowSundialRuntime::FDraw> Brush{Geo,P};
    for(const auto& F:Glints)
    {
        const double D=FMath::Max(0.,Now-F.Started);
        const V Q=Local(F.Point),Dir{F.Dir.X,-F.Dir.Y,F.Dir.Z};
        const double Flash=1.-Ease(D,0.,.14);
        Brush.Bead(Q,.116,Flash);
        if(D<.24)
        {
            for(int32 I=0;I<11;++I)
            {
                const V Vel=Dir*(1.8+2.8*Hash(I+105))+Polar(I*2.4,1.3+1.58*Hash(I+411),Hash(I+18)*4.-1.5);
                const V Spark=Q+Vel*D-Up*(D*D*6.);
                Brush.Stroke(Spark,Spark-Vel*.012,.009,Ivory(1.-Ease(D,.03,.24)),Taper);
            }
        }
        const double Dist=D*F.Speed;
        if(F.EndCM>0.f&&Dist<F.EndCM+.036*F.Speed)
        {
            const V Head=Q+Dir*(.01*FMath::Min(double(F.EndCM),Dist));
            const V Tail=Q+Dir*(.01*FMath::Max(0.,Dist-.036*F.Speed));
            const bool Ice=F.Kind==ShadowPlate::EKind::Ice;
            const double Width=F.Kind==ShadowPlate::EKind::Bullet?.014:.04;
            Brush.Stroke(Tail,Head,Width*3.5,Ice?Glass(.15):Brass(.25),Haze);
            Brush.Stroke(Tail,Head,Width,Ice?Glass(.92):Ivory(.91),Silk);
            Brush.Bead(Head,Width*2.1,.84);
        }
    }
    if(PlateCount>0&&!PlateBone.IsNone())
    {
        const auto Frame=PlatePose().Frame;
        const int32 Pips=FMath::Min(int32(PlateCount),10);
        for(int32 I=0;I<Pips;++I)
        {
            const V Q=Local(Frame.TransformPosition(FVector((I%2?1.:-1.)*8.45,27.5,125.+(I/2)*4.9)));
            Brush.Bead(Q,.033,.69+.15*std::sin(5.*Now+I));
        }
    }
    if(Bursting)
    {
        const double R=PlateBurst.Radius*.01;
        const bool Released=PlateBurst.bFired&&After>=0.;
        const bool Begin=WarningSeen!=PlateBurst.Serial,Strike=Released&&DetonationSeen!=PlateBurst.Serial;
        const auto Play=[&](FName Cue,float Volume,float Pitch)
        {
            if(const auto* Wave=RitualSounds.Find(Cue);Wave&&*Wave)
                UGameplayStatics::PlaySoundAtLocation(this,Wave->Get(),Anchor+FVector(0,0,66),Volume,Pitch,0.f,RitualAttenuation);
        };
        if(Begin)
        {
            WarningSeen=PlateBurst.Serial;
            if(!Released&&Age<.28)Play(TEXT("Taut"),.82f,.79f);
        }
        if(Strike)
        {
            DetonationSeen=PlateBurst.Serial;
            if(After<.32)Play(TEXT("Burst"),1.06f,.92f);
        }
        constexpr int32 Samples=64;
        // These short-lived visual limits never participate in gameplay.
        // Trace once at tell and once at release to clip flame at stone.
        if(Begin||Strike||WardEdges.Num()!=Samples)
        {
            FCollisionQueryParams Q(SCENE_QUERY_STAT(WardFlameEdges),true,this);
            const FVector Center=Anchor+FVector(0,0,94);
            WardEdges.SetNum(Samples);
            for(int I=0;I<Samples;++I)
            {
                const double Phi=I*2.*Pi/Samples;
                const FVector Axis(std::cos(Phi),-std::sin(Phi),0.);
                FHitResult Block;
                const bool Stopped=MagicOcclusion::TraceBlocker(GetWorld(),Center,Center+Axis*PlateBurst.Radius,Q,Block,this);
                WardEdges[I]=Stopped&&!Cast<APawn>(Block.GetActor())?FMath::Max(.0,Block.Distance*.01-.025):R;
            }
        }
        const double Tell=Ease(Age,0.,PlateBurst.Warning);
        const double FlameGain=Released?1.-Ease(After,.09,.75):0.;
        const double Alpha=Released?1.-Ease(After,.03,.49):.46+.49*Tell;
        const double Expansion=Released?Ease(After,-.048,.24):0.;
        for(int I=0;I<Samples;++I)
        {
            const double Angle=2.*Pi*I/Samples,Next=2.*Pi*(I+1)/Samples;
            const double RadiusA=WardEdges[I],RadiusB=WardEdges[(I+1)%Samples];
            const double Limit=FMath::Min(RadiusA,RadiusB);
            if(Limit<.2)continue;
            const V L=Polar(Angle,RadiusA,.054),D=Polar(Next,RadiusB,.054);
            Brush.Stroke(L,D,.052,Ivory(Alpha),Silk,true);
            Brush.Stroke(L,D,.18,Brass(.45*Alpha),Haze,true);
            const C Edge=Honey(.11*Alpha),Inside=Brass(.023*Alpha);
            Brush.Quad(false,L,D,Polar(Next,.085,.054),Polar(Angle,.085,.054),Edge,Edge,Inside,Inside);
            if(!Released)
            {
                const double Rise=Fract(Hash(I+667)+Age*1.74);
                Brush.Bead(Polar(Angle,Limit*.986,.05+Rise*.64),.038,Alpha*std::sin(Pi*Rise));
                const double Wave=1.-.87*Tell;
                Brush.Stroke(Polar(Angle,RadiusA*Wave,.066),Polar(Next,RadiusB*Wave,.066),.024,Honey(.82*Alpha),Silk,true);
                continue;
            }
            const double Range=Limit*(.06+.94*Expansion);
            const V Ground=Polar(Angle,Range,.07);
            Brush.Stroke(Ground,Polar(Next,Range,.07),.33,Brass(FlameGain*.65),Haze,true);
            const double H=(1.29+1.72*Hash(I+211))*(.37+.63*FlameGain);
            const V Side=Polar(Angle+Pi*.5,FMath::Min(.92,.26+.14*Range),0.);
            const V Bottom=Ground-Up*(H*.125),Top=Bottom+Up*H+Polar(Angle,.24*FlameGain,0.);
            const C Hot={1.,.72,.56,.94*FlameGain},Tip={1.,.45,.25,.73*FlameGain};
            Brush.Quad(false,Top-Side,Top+Side,Bottom+Side,Bottom-Side,Tip,Tip,Hot,Hot,16+(int(After*26.)+I*17)%64);
            const V CinderPoint=Polar(Angle,Range*(.41+.56*Hash(282+I)),.19+After*(3.+Hash(I+59)*4.-4.6*After));
            Brush.Stroke(CinderPoint,CinderPoint-Up*.085,.012,Ivory(FlameGain),Ember);
        }
        if(!WardLight)
        {
            WardLight=NewObject<UPointLightComponent>(this);
            AddInstanceComponent(WardLight);WardLight->SetMobility(EComponentMobility::Movable);
            ShadowSundialRuntime::BudgetLight(WardLight);WardLight->SetLightColor(FLinearColor(1.f,.245f,.04f));
            WardLight->SetAttenuationRadius(PlateBurst.Radius*1.26f);WardLight->RegisterComponent();
        }
        WardLight->SetWorldLocation(Anchor+FVector(0,0,133));
        WardLight->SetIntensity(float(Released?3800.*FlameGain:190.*Tell));
        WardLight->SetVisibility(true);
    }
    else if(WardLight)WardLight->SetVisibility(false);
    if(!WardGlow)WardGlow=ShadowSundialRuntime::MakeMesh(this,ThreadMaterial,5);
    if(!WardFire&&TorchMaterial&&Geo.Fire.TriangleCount())WardFire=ShadowSundialRuntime::MakeMesh(this,TorchMaterial,3);
    auto Present=[&](UDynamicMeshComponent* Layer,UE::Geometry::FDynamicMesh3&& Surface)
    {
        if(!Layer)return;
        if(!Surface.TriangleCount()){Layer->SetVisibility(false);return;}
        Layer->SetWorldLocation(Anchor);Layer->SetMesh(MoveTemp(Surface));Layer->SetVisibility(true);
    };
    Present(WardGlow,MoveTemp(Geo.Glow));
    Present(WardFire,MoveTemp(Geo.Fire));
}
