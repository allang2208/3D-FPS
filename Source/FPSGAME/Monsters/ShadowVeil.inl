// Included after the other two spells. Gameplay lives in the shared enemy attack
// clock. There are no timers, spawned projectiles or particle overlap callbacks.
namespace ShadowVeilRuntime
{
using namespace ShadowDial;
inline bool FindCourt(AShadowWidowLord* Caster,const APawn* Focus,FVector& Center,Weave& W)
{
    const auto InRoom=[](const FVector& D)
    {
        return FMath::Abs(D.X)<1280.&&FMath::Abs(D.Y)<1280.&&FMath::Abs(D.Z)<280.;
    };
    for(TActorIterator<AHedgeMazeDungeonGenerator> It(Caster->GetWorld());It;++It)
    {
        TInlineComponentArray<UInstancedStaticMeshComponent*> Pools;
        It->GetComponents(Pools);
        for(auto* Spire : Pools)
        {
            if(!Spire||!Spire->GetStaticMesh()||Spire->GetStaticMesh()->GetFName()!=TEXT("SM_HC_Obelisk"))continue;
            for(int32 Id=0;Id<Spire->GetInstanceCount();++Id)
            {
                FTransform X;
                if(!Spire->GetInstanceTransform(Id,X,true))continue;
                Center=X.GetLocation();
                if(!InRoom(Caster->GetActorLocation()-Center)||!InRoom(Focus->GetActorLocation()-Center))continue;
                // Require the actual two east bowls; plain F6 rooms keep spells I and II.
                bool South=false,North=false;
                for(auto* Pool : Pools)
                {
                    if(!Pool||!Pool->GetName().StartsWith(TEXT("HISM_StoneUrn")))continue;
                    for(int32 K=0;K<Pool->GetInstanceCount();++K)
                    {
                        FTransform Cup;
                        if(!Pool->GetInstanceTransform(K,Cup,true))continue;
                        const FVector D=Cup.GetLocation()-Center;
                        if(FMath::Abs(D.X-100.*VeilStart)>15.||FMath::Abs(D.Z)>36.)continue;
                        North|=FMath::Abs(D.Y-100.*UrnOffset)<15.;
                        South|=FMath::Abs(D.Y+100.*UrnOffset)<15.;
                    }
                }
                if(!North||!South)continue;
                // Measure the solid pedestal only. The hanging plumb, fabric and
                // halo are separate components and cannot enlarge the refuge.
                const FCollisionQueryParams Q(SCENE_QUERY_STAT(VeilPedestal),false,Caster);
                const FVector Base=Center+FVector(0,0,19);
                auto Radius=[&](FVector Axis)
                {
                    FHitResult H;
                    if(!Spire->LineTraceComponent(H,Base+Axis*244.,Base-Axis*244.,Q))return 0.;
                    return FVector::DotProduct(H.ImpactPoint-Base,Axis)*.01;
                };
                W.ShadowWidth=FMath::Min(Radius(FVector::RightVector),Radius(-FVector::RightVector));
                W.StoneFront=Radius(FVector::ForwardVector);
                if(W.ShadowWidth>.25&&W.ShadowWidth<2.5&&W.StoneFront>.25&&W.StoneFront<2.5)return true;
            }
        }
    }
    return false;
}

// Reserve a reachable escape for every live player in the square. Both candidate
// openings are tested before the wind-up and the winning side is never retargeted.
inline double Margin(AShadowWidowLord* Caster,const FVector& Center,const Weave& W)
{
    auto* World=Caster->GetWorld();
    FCollisionQueryParams Q(SCENE_QUERY_STAT(VeilRefuge),false,Caster);
    TArray<APawn*,TInlineAllocator<8>> Players;
    for(auto It=World->GetPlayerControllerIterator();It;++It)
    {
        const auto* PC=It->Get();
        APawn* Pawn=PC?PC->GetPawn():nullptr;
        if(!IsValid(Pawn))continue;
        Q.AddIgnoredActor(Pawn);
        if(!MonsterTargeting::IsLivingOpponent(Pawn))continue;
        const FVector D=ShadowSutureRuntime::Sole(Pawn)-Center;
        if(D.X<VeilFinish*100.||D.X>VeilStart*100.||FMath::Abs(D.Y)>WidthLimit*100.||FMath::Abs(D.Z)>164.)continue;
        Players.Add(Pawn);
    }
    if(Players.IsEmpty())return -1.;
    double Worst=12.;
    for(const APawn* Pawn : Players)
    {
        const FVector D=(ShadowSutureRuntime::Sole(Pawn)-Center)*.01;
        const double Time=VeilRelease+(VeilStart-D.X)/VeilSpeed;
        const double Available=FMath::Max(0.,Time-.55-.23)*3.375;
        const auto Escape=[&](double Lane,double Half)
        {
            const double Safe=Half-.18;
            const double Y=FMath::Clamp(-D.Y,Lane-Safe,Lane+Safe);
            if(FMath::Abs(Y+D.Y)<.002)return 0.;
            const FVector Start=Center+FVector(D.X,D.Y,.92)*100.;
            const FVector Goal=Center+FVector(D.X,-Y,.92)*100.;
            FHitResult Block;
            if(World->SweepSingleByChannel(Block,Start,Goal,FQuat::Identity,ECC_Pawn,
                FCollisionShape::MakeCapsule(32.f,79.f),Q))return 100.;
            return FMath::Abs(Y+D.Y);
        };
        double Required=Escape(W.Lane,HalfLane);
        if(D.X<-W.StoneFront-.4)Required=FMath::Min(Required,Escape(0.,W.ShadowWidth));
        Worst=FMath::Min(Worst,Available-Required);
    }
    return Worst;
}
}

bool AShadowWidowLord::PrepareVeil(APawn* Preferred)
{
    using namespace ShadowDial;
    if(bPlayerAlly||bPacifiedPeaceful||bSacredFadingOut||!VeilClip||!HasAuthority()||State==ENurseState::Dead||Health>MaxHealth*.60f||
       !IsValid(Preferred)||!Preferred->IsPlayerControlled()||ShadowSundialRuntime::Now(GetWorld())<VeilReady)return false;
    if(GetNetMode()!=NM_DedicatedServer&&!TorchMaterial)return false;
    FVector Center;
    Weave W{};
    if(!ShadowVeilRuntime::FindCourt(this,Preferred,Center,W))return false;
    if(Preferred->GetActorLocation().X>Center.X+100.*VeilStart)return false;
    double Best=-1.;
    float Pick=0.f;
    for(double Lane : {-LaneOffset,LaneOffset})
    {
        W.Lane=Lane;
        const double Safe=ShadowVeilRuntime::Margin(this,Center,W);
        if(Safe<0.)continue;
        const double Score=Safe+(LastLane*Lane<0.?.55:0.);
        if(Score>Best){Best=Score;Pick=float(Lane);}
    }
    if(!Pick)return false;
    Dial.bVeil=true;
    Dial.Origin=Center;
    Dial.LaneCenter=Pick;
    Dial.CoverHalfWidth=float(W.ShadowWidth);
    Dial.CoverFront=float(W.StoneFront);
    Dial.Started=ShadowSundialRuntime::Now(GetWorld());
    ++Dial.Serial;
    LastLane=Pick;
    VeilReady=Dial.Started+18.;
    AttackClip=VeilClip;
    RecoveryTime=1.8f;
    Swept.Reset();LastContacts.Reset();
    ForceNetUpdate();
    return true;
}

void AShadowWidowLord::ProcessVeil(float Previous,float Current)
{
    using namespace ShadowDial;
    if(Current<VeilRelease-.15||Previous>VeilEnd||(Knockdown&&Knockdown->IsControlling()))return;
    const FVector Center=Dial.Origin;
    const Weave W{Dial.LaneCenter,Dial.CoverHalfWidth,Dial.CoverFront,{},false};
    const double A=FMath::Max(VeilRelease,double(Previous)),B=FMath::Min(VeilEnd,double(Current));
    TArray<APawn*> Candidates;
    MonsterTargeting::GatherAreaOpponents(GetWorld(),Center,2010.,Candidates);
    for(APawn* Victim : Candidates)
    {
        if(Victim==this||!MonsterTargeting::IsLivingOpponent(Victim)||Swept.Contains(Victim))continue;
        const APawn* Body=MonsterTargeting::ContactBody(Victim);
        if(!IsValid(Body))continue;
        const FVector Feet=ShadowSutureRuntime::Sole(Body);
        const FVector* Last=LastContacts.Find(Victim);
        const FVector Former=Last&&FVector::DistSquared(*Last,Feet)<FMath::Square(450.)?*Last:Feet;
        LastContacts.Add(Victim,Feet);
        if(B<A)continue;
        const auto Sample=[&](double Age)
        {
            return FMath::Lerp(Former,Feet,FMath::Clamp((Age-Previous)/(Current-Previous),0.,1.));
        };
        const double FrontA=CurtainX(A)*100.-(Sample(A).X-Center.X);
        const double FrontB=CurtainX(B)*100.-(Sample(B).X-Center.X);
        double U=0.;
        if(!ShadowContact::Crossed(FrontA,FrontB,U))continue;
        const FVector Contact=Sample(FMath::Lerp(A,B,U));
        const FVector D=(Contact-Center)*.01;
        if(D.Z<-.55||D.Z>2.25||FMath::Abs(D.Y)>WidthLimit||Sheltered(D.X,-D.Y,W))continue;
        FCollisionQueryParams Q(SCENE_QUERY_STAT(VeilImpact),true,this);
        Q.AddIgnoredActor(Body);
        const FVector From=FVector(FMath::Min(Center.X+100.*VeilStart,Contact.X+66.),Contact.Y,Center.Z+77.);
        if(!MagicOcclusion::HasExposure(GetWorld(),Victim,From,Q,this))continue;
        Swept.Add(Victim);
        FHitResult Impact(Victim,Cast<UPrimitiveComponent>(Victim->GetRootComponent()),Contact+FVector(0,0,61),FVector::ForwardVector);
        UGameplayStatics::ApplyPointDamage(Victim,FMath::Max(0.f,MagicAttack*VeilDamageMultiplier),-FVector::ForwardVector,Impact,GetController(),this,UStatusMagicDamage::StaticClass());
        if(!IsValid(this)||State!=ENurseState::Attack)return;
    }
}
