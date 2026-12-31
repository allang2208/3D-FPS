// Included only by ShadowWidowLord.cpp. Presentation never drives damage.
namespace ShadowSundialRuntime
{
using namespace ShadowDial;
inline double Now(const UWorld* World)
{
    const auto* GS=World->GetGameState();
    return GS ? GS->GetServerWorldTimeSeconds() : World->GetTimeSeconds();
}

// On a listen host a remote controller can occupy the first iterator slot.
inline void LocalView(UWorld* World,FVector& Location,FRotator& Rotation)
{
    for(auto It=World->GetPlayerControllerIterator();It;++It)
        if(const auto* PC=It->Get();PC&&PC->IsLocalController())
        {
            PC->GetPlayerViewPoint(Location,Rotation);
            return;
        }
}

inline void BudgetLight(UPointLightComponent* Light)
{
    Light->SetCastShadows(false);
    Light->SetVolumetricScatteringIntensity(0.f);
    Light->MaxDrawDistance=3200.f;
    Light->MaxDistanceFadeRange=560.f;
}

struct FDraw
{
    UE::Geometry::FDynamicMesh3 Glow, Ink, Fire;
    FDraw()
    {
        for(auto* M : {&Glow,&Ink})
        {
            M->EnableAttributes();
            M->Attributes()->EnablePrimaryColors();
        }
    }
    void Quad(bool bInk,V A,V B,V D,V E,C CA,C CB,C CD,C CE,int ProfileId)
    {
        using namespace UE::Geometry;
        const bool IsFire=ProfileId>=16;
        if(IsFire&&!Fire.HasAttributes())
        {
            Fire.EnableAttributes();
            Fire.Attributes()->EnablePrimaryColors();
        }
        auto& M=IsFire?Fire:(bInk?Ink:Glow);
        auto* Colors=M.Attributes()->PrimaryColors();
        auto* Normals=M.Attributes()->PrimaryNormals();
        auto* UV=M.Attributes()->PrimaryUV();
        const int32 Base=M.MaxVertexID();
        const auto Vert=[&](V Q,C Color,bool bRight,bool bEnd)
        {
            M.AppendVertex(FVector3d(100.*Q.x,-100.*Q.y,100.*Q.z));
            Colors->AppendElement(FVector4f(float(Color.r),float(Color.g),float(Color.b),float(Color.a)));
            Normals->AppendElement(FVector3f(0,0,1));
            if(IsFire)
            {
                const int32 Frame=ProfileId-16;
                const float X=(float(Frame%8)+(bRight?.989f:.011f))*.125f;
                const float Y=(float(Frame/8)+(bEnd?.989f:.011f))*.125f;
                UV->AppendElement(FVector2f(X,Y));
            }
            else UV->AppendElement(FVector2f(Atlas(ProfileId%4,bRight),Atlas(ProfileId/4,bEnd)));
        };
        Vert(A,CA,false,false);Vert(B,CB,true,false);
        Vert(D,CD,true,true);Vert(E,CE,false,true);
        for(auto Tri : {FIndex3i(Base,Base+1,Base+2),FIndex3i(Base,Base+2,Base+3)})
        {
            const int32 Index=M.AppendTriangle(Tri);
            if(Index>=0){Colors->SetTriangle(Index,Tri);Normals->SetTriangle(Index,Tri);UV->SetTriangle(Index,Tri);}
        }
    }
};

inline UDynamicMeshComponent* MakeMesh(AShadowWidowLord* Owner, UMaterialInterface* Material,int32 Priority)
{
    auto* Mesh=NewObject<UDynamicMeshComponent>(Owner);
    Owner->AddInstanceComponent(Mesh);
    Mesh->SetMobility(EComponentMobility::Movable);
    Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Mesh->SetGenerateOverlapEvents(false);
    Mesh->SetCanEverAffectNavigation(false);
    Mesh->SetCastShadow(false);
    Mesh->SetReceivesDecals(false);
    Mesh->SetVisibility(false);
    Mesh->bVisibleInRayTracing=false;
    Mesh->bAffectDistanceFieldLighting=false;
    Mesh->SetTangentsType(EDynamicMeshComponentTangentsMode::NoTangents);
    Mesh->SetTranslucentSortPriority(Priority);
    Mesh->RegisterComponent();
    Mesh->SetMaterial(0,Material);
    return Mesh;
}
}

void AShadowWidowLord::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AShadowWidowLord,Dial);
    DOREPLIFETIME(AShadowWidowLord,PlateBurst);
    DOREPLIFETIME(AShadowWidowLord,PlateCount);
    DOREPLIFETIME(AShadowWidowLord,bPacifiedPeaceful);
    DOREPLIFETIME(AShadowWidowLord,bPlayerAlly);
    DOREPLIFETIME(AShadowWidowLord,bSacredFadingOut);
    DOREPLIFETIME(AShadowWidowLord,SacredFadeStartedAt);
    DOREPLIFETIME(AShadowWidowLord,SacredFadeDuration);
    DOREPLIFETIME(AShadowWidowLord,BarrierShatterStartedAt);
    DOREPLIFETIME(AShadowWidowLord,BarrierShatterOrigin);
}

bool AShadowWidowLord::PrepareSundial(APawn* TargetPawn)
{
    using namespace ShadowDial;
    if(!HasAuthority() || !IsValid(TargetPawn) || !SundialClip || State==ENurseState::Dead) return false;
    const FVector TargetPoint=TargetPawn->GetActorLocation();
    const FVector Floor=GetActorLocation()-FVector::UpVector*GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
    FVector Origin=Floor;
    bool bTower=false;
    double Best=1800.;
    for(TActorIterator<AHedgeMazeDungeonGenerator> It(GetWorld());It;++It)
    {
        TInlineComponentArray<UInstancedStaticMeshComponent*> Pools;
        It->GetComponents(Pools);
        for(const auto* Pool : Pools)
        {
            if(!Pool || !Pool->GetStaticMesh() || Pool->GetStaticMesh()->GetFName()!=TEXT("SM_HC_Obelisk"))continue;
            for(int32 Id=0;Id<Pool->GetInstanceCount();++Id)
            {
                FTransform X;
                if(!Pool->GetInstanceTransform(Id,X,true))continue;
                const FVector P=X.GetLocation();
                const double Range=FVector::Dist2D(P,Floor);
                if(Range<Best && FMath::Abs(P.Z-Floor.Z)<100. && FMath::Abs(P.X-Floor.X)<1280. && FMath::Abs(P.Y-Floor.Y)<1280.)
                {
                    Origin=P;Best=Range;bTower=true;
                }
            }
        }
    }
    if(!bTower)
    {
        // A spectral gnomon keeps the spell usable in a plain F6 room. Find
        // supported ground to one side of the line rather than placing it inside the target.
        const FVector Dir=(TargetPoint-Floor).GetSafeNormal2D(UE_SMALL_NUMBER,GetActorForwardVector());
        const FVector Offset=FVector::CrossProduct(Dir,FVector::UpVector);
        FCollisionQueryParams Query(SCENE_QUERY_STAT(ShadowDialOrigin),false,this);
        Query.AddIgnoredActor(TargetPawn);
        bool bSet=false;
        for(double Side : {1.,-1.})
        {
            const FVector Q=Floor+Dir*(.5*FVector::Dist2D(TargetPoint,Floor))+Offset*Side*360.;
            FHitResult H;
            if(GetWorld()->LineTraceSingleByChannel(H,Q+FVector(0,0,110),Q-FVector(0,0,100),ECC_Visibility,Query)
               && H.ImpactNormal.Z>.8 && FMath::Abs(H.ImpactPoint.Z-Floor.Z)<45.
               && !GetWorld()->LineTraceTestByChannel(Floor+FVector(0,0,96),Q+FVector(0,0,96),ECC_Visibility,Query))
            {Origin=H.ImpactPoint;bSet=true;break;}
        }
        if(!bSet)return false;
    }
    // The centreline bisects the chosen victim's bearing. Freeze both endpoints
    // here; a successful sidestep cannot be undone by late target tracking.
    const FVector D=TargetPoint-Origin;
    // Only spend a cast on a victim the annulus can actually reach.
    const APawn* FocusBody=MonsterTargeting::ContactBody(TargetPawn);
    if(!IsValid(FocusBody))return false;
    const FVector Foot=FocusBody->GetActorLocation()-FVector::UpVector*FocusBody->GetSimpleCollisionHalfHeight();
    const double R=FVector::Dist2D(Origin,Foot);
    if(!ShadowContact::InAnnulus(R,Foot.Z-Origin.Z))return false;
    FCollisionQueryParams Sight(SCENE_QUERY_STAT(ShadowWindup),true,this);
    Sight.AddIgnoredActor(FocusBody);
    const FVector From=Origin+D.GetSafeNormal2D()*(bTower?159.:25.)+FVector(0,0,56);
    if(!MagicOcclusion::HasExposure(GetWorld(),TargetPawn,From,Sight,this))return false;
    Dial.StartYaw=float(std::atan2(-D.Y,D.X)-Pi*.25);
    Dial.Origin=Origin;
    Dial.Started=ShadowSundialRuntime::Now(GetWorld());
    Dial.bApparition=!bTower;
    ++Dial.Serial;
    Swept.Reset();LastContacts.Reset();
    ForceNetUpdate();
    return true;
}

void AShadowWidowLord::ProcessAttackContact(float Previous, float Current)
{
    using namespace ShadowDial;
    if(!HasAuthority() || Dial.Started<0. || State!=ENurseState::Attack || Current<=Previous)return;
    if(Knockdown&&Knockdown->IsControlling())return;
    if(Dial.bCinder){ProcessCinder(Current);return;}
    if(Dial.bVeil){ProcessVeil(Previous,Current);return;}
    if(Dial.bSuture){ProcessSuture(Previous,Current);return;}
    if(Current<Release-.12 || Previous>End)return;
    UWorld* World=GetWorld();
    const FVector Center=Dial.Origin;
    TArray<APawn*> Candidates;
    GatherSpellAreaVictims(Center,Outer*100.+180.,Candidates);
    const double A=FMath::Max(double(Previous),Release),B=FMath::Min(double(Current),End);
    for(APawn* Victim : Candidates)
    {
        if(Victim==this || !IsValidSpellVictim(Victim))continue;
        const auto* Body=MonsterTargeting::ContactBody(Victim);
        if(!IsValid(Body))continue;
        const TWeakObjectPtr<APawn> Key(Victim);
        if(Swept.Contains(Key))continue;
        const FVector CurrentFoot=Body->GetActorLocation()-FVector::UpVector*Body->GetSimpleCollisionHalfHeight();
        const FVector* Prior=LastContacts.Find(Key);
        const FVector StartFoot=Prior && FVector::DistSquared(*Prior,CurrentFoot)<FMath::Square(440.)?*Prior:CurrentFoot;
        LastContacts.Add(Key,CurrentFoot);
        if(B<A)continue;
        const double Radius=FMath::Clamp(double(Body->GetSimpleCollisionRadius()),12.,65.);
        // Subdivide relative motion at <= 1.25 degrees and <= 10 cm to retain the front
        // through frame hitches and opposing player movement.
        const int32 Steps=FMath::Max(1,FMath::CeilToInt(FMath::Max((Progress(B)-Progress(A))*72.,FVector::Dist(StartFoot,CurrentFoot)/10.)));
        for(int32 I=0;I<=Steps;++I)
        {
            const double At=FMath::Lerp(A,B,double(I)/Steps);
            const FVector Foot=FMath::Lerp(StartFoot,CurrentFoot,FMath::Clamp((At-Previous)/(Current-Previous),0.,1.));
            const FVector D=Foot-Center;
            const double R=D.Size2D();
            if(!ShadowContact::InAnnulus(R,D.Z))continue;
            const double Angle=Dial.StartYaw+.5*Pi*Progress(At);
            const FVector Dir(std::cos(Angle),-std::sin(Angle),0.);
            if(FVector::DotProduct(D,Dir)<0 || FMath::Abs(Dir.X*D.Y-Dir.Y*D.X)>Radius+5.)continue;
            const FVector From=Center+Dir*(Dial.bApparition?25.:159.)+FVector(0,0,56);
            FCollisionQueryParams Query(SCENE_QUERY_STAT(ShadowDialLOS),true,this);
            Query.AddIgnoredActor(Body);
            if(!MagicOcclusion::HasExposure(World,Victim,From,Query,this))continue;
            Swept.Add(Key);
            const FVector Tangent(Dir.Y,-Dir.X,0.);
            FHitResult Hit(Victim,Cast<UPrimitiveComponent>(Victim->GetRootComponent()),Foot+FVector(0,0,40),-Tangent);
            UGameplayStatics::ApplyPointDamage(Victim,FMath::Max(0.f,MagicAttack*SundialDamageMultiplier),Tangent,Hit,GetController(),this,UStatusMagicDamage::StaticClass());
            if(State!=ENurseState::Attack || !IsValid(this))return;
            break;
        }
    }
}

void AShadowWidowLord::HideSundial()
{
    if(Threads && Threads->IsVisible())Threads->SetVisibility(false);
    if(Shadow && Shadow->IsVisible())Shadow->SetVisibility(false);
    if(Curtain && Curtain->IsVisible())Curtain->SetVisibility(false);
    for(auto& L : VeilLights)if(L&&L->IsVisible())L->SetVisibility(false);
    if(Pulse && Pulse->IsVisible())Pulse->SetVisibility(false);
    if(PlumbLight && PlumbLight->IsVisible())PlumbLight->SetVisibility(false);
    if(FingerLight && FingerLight->IsVisible())FingerLight->SetVisibility(false);
    NextEffectTime=0.;
}

void AShadowWidowLord::UpdateSundial()
{
    using namespace ShadowDial;
    if(Dial.Started<0. || !ThreadMaterial || !ShadowMaterial || !GetMesh()){HideSundial();return;}
    const double Time=RitualAge();
    if(Time<0 || Time>(Dial.bVeil?4.5:(Dial.bSuture?3.4:3.1))){HideSundial();return;}
    if(PresentedSerial!=Dial.Serial){NextEffectTime=0;PresentedSerial=Dial.Serial;bHaveNeedlePreview=false;}
    // A small backwards network-clock correction must not freeze the entire cue.
    if(Time+.00025<NextEffectTime&&NextEffectTime-Time<.075)return;
    FVector Eye=GetActorLocation()-GetActorForwardVector()*400.;FRotator View;
    ShadowSundialRuntime::LocalView(GetWorld(),Eye,View);
    const double Range=FVector::Dist2D(Eye,Dial.Origin);
    if(Range>6000.){HideSundial();return;}
    NextEffectTime=Time+1./(Range>2350.?20.:(Dial.bVeil?40.:60.));
    if(!Threads)
    {
        Threads=ShadowSundialRuntime::MakeMesh(this,ThreadMaterial,4);
        Shadow=ShadowSundialRuntime::MakeMesh(this,ShadowMaterial,2);
        const auto MakeFill=[this](FLinearColor Tint,float Radius)
        {
            auto* Lamp=NewObject<UPointLightComponent>(this);
            AddInstanceComponent(Lamp);
            Lamp->SetMobility(EComponentMobility::Movable);
            ShadowSundialRuntime::BudgetLight(Lamp);
            Lamp->SetVisibility(false);
            Lamp->SetIntensity(0.f);
            Lamp->SetLightColor(Tint);
            Lamp->SetAttenuationRadius(Radius);
            Lamp->SetSourceRadius(Radius*.105f);
            Lamp->RegisterComponent();
            return Lamp;
        };
        Pulse=MakeFill(FLinearColor(1.f,.42f,.115f),315.f);
        PlumbLight=MakeFill(FLinearColor(.083f,.90f,.71f),42.f);
        FingerLight=MakeFill(FLinearColor(1.f,.49f,.16f),58.f);
    }
    if(Dial.bVeil && !Curtain && TorchMaterial)
    {
        Curtain=ShadowSundialRuntime::MakeMesh(this,TorchMaterial,3);
        for(int I=0;I<6;++I)
        {
            auto* L=NewObject<UPointLightComponent>(this);
            AddInstanceComponent(L);
            L->SetMobility(EComponentMobility::Movable);
            ShadowSundialRuntime::BudgetLight(L);
            L->SetVisibility(false);
            L->SetIntensity(0.f);
            L->SetLightColor(FLinearColor(1.f,.28f,.047f));
            L->SetAttenuationRadius(I<2?210.f:405.f);
            L->SetSourceRadius(I<2?39.f:69.f);
            L->RegisterComponent();
            VeilLights.Add(L);
        }
    }
    const FVector Origin=Dial.Origin;
    const auto Relative=[&](FVector P)->V {P=(P-Origin)*.01;return{P.X,-P.Y,P.Z};};
    const auto Bone=[&](const TCHAR* Name)
    {
        FName Tag(Name);
        if(!GetMesh()->DoesSocketExist(Tag))
        {
            const FName Full(*FString::Printf(TEXT("mixamorig_%s"),Name));
            Tag=GetMesh()->DoesSocketExist(Full)?Full:FName(*FString::Printf(TEXT("mixamorig:%s"),Name));
        }
        return GetMesh()->GetSocketTransform(Tag,RTS_World);
    };
    Pose P{};
    const FTransform Plumb=Bone(TEXT("SW_Plumb"));
    P.pivot=Relative(Plumb.GetLocation());
    // UE converts FBX bone axes at import. Recover the axis from the actual
    // component-space reference, not from the actor's world rotation.
    const FVector ChestAxis=GetActorForwardVector();
    P.face={ChestAxis.X,-ChestAxis.Y,0};
    const auto RestAxis=[&](FName N,const FVector& Default)->FVector
    {
        const USkeletalMesh* Sk=GetMesh()->GetSkeletalMeshAsset();
        const auto& Ref=Sk->GetRefSkeleton();
        const int32 Id=Ref.FindBoneIndex(N);
        if(Id==INDEX_NONE)return Default;
        FTransform R=Ref.GetRefBonePose()[Id];
        for(int32 I=Ref.GetParentIndex(Id);I!=INDEX_NONE;I=Ref.GetParentIndex(I))R=R*Ref.GetRefBonePose()[I];
        return R.InverseTransformVectorNoScale(Default);
    };
    const auto EndPoint=[&](const TCHAR* N,FVector Vector)
    {
        FName Name(N);
        if(!GetMesh()->DoesSocketExist(Name))
        {
            const FName Full(*FString::Printf(TEXT("mixamorig_%s"),N));
            Name=GetMesh()->DoesSocketExist(Full)?Full:FName(*FString::Printf(TEXT("mixamorig:%s"),N));
        }
        const auto X=GetMesh()->GetSocketTransform(Name,RTS_World);
        return Relative(X.GetLocation()+X.TransformVectorNoScale(RestAxis(Name,Vector)));
    };
    Weave CurtainCue{};
    if(Dial.bVeil)
    {
        P.tip[0]=EndPoint(TEXT("RightHandIndex3"),FVector(-1.060,.174,-2.924));
        P.tip[1]=EndPoint(TEXT("LeftHandIndex3"),FVector(1.041,.150,-2.939));
        CurtainCue.other[0]=EndPoint(TEXT("RightHandMiddle3"),FVector(.270,-.057,-3.282));
        CurtainCue.other[1]=EndPoint(TEXT("LeftHandMiddle3"),FVector(-.350,-.048,-3.279));
        CurtainCue.Lane=Dial.LaneCenter;
        CurtainCue.ShadowWidth=Dial.CoverHalfWidth;
        CurtainCue.StoneFront=Dial.CoverFront;
    }
    else if(Dial.bSuture)
    {
        // Offsets to the distal pad centroids on the fitted V11 body.
        P.tip[0]=EndPoint(TEXT("RightHandIndex3"),FVector(-1.060,.174,-2.924));
        P.tip[1]=EndPoint(TEXT("RightHandThumb3"),FVector(-1.047,.482,-1.978));
        P.tip[2]=EndPoint(TEXT("RightHandMiddle3"),FVector(.270,-.057,-3.282));
    }
    else
    {
        P.tip[0]=EndPoint(TEXT("LeftHandIndex3"),FVector(1.484,.742,-3.711));
        P.tip[1]=EndPoint(TEXT("LeftHandMiddle3"),FVector(0,.742,-4.453));
        P.tip[2]=EndPoint(TEXT("LeftHandRing3"),FVector(-.742,-.742,-3.711));
    }
    P.jewel=EndPoint(TEXT("SW_Plumb"),FVector(0,0,-24.5));
    P.eye=Relative(Eye);P.time=Time;P.yaw=Dial.StartYaw;P.proxy=Dial.bApparition;
    Binding Cue{};
    if(!Dial.bVeil&&!Dial.bSuture)
    {
        // Only the dial has these two independent quad streams. The same
        // painter still generates every mote, penumbra and filament per view.
        ShadowDialStream::FStream Frame(*Threads->GetMesh(),*Shadow->GetMesh(),IsSacredVisualMode());
        Painter<ShadowDialStream::FStream> Brush{Frame,P};
        Brush.Draw();
        Frame.Finish();
        auto Publish=[&](UDynamicMeshComponent* Layer,const ShadowDialStream::FLayer& Part)
        {
            if(!Part.Used){Layer->SetVisibility(false);return;}
            Layer->SetWorldLocation(Origin);
            if(Part.Prior==Part.Used&&Layer->IsVisible())
                Layer->FastNotifyPositionsUpdated(false,true,true);
            else
                Layer->NotifyMeshUpdated();
            Layer->SetVisibility(true);
        };
        Publish(Shadow,Frame.InkLayer);
        Publish(Threads,Frame.Glow);
        if(Curtain)Curtain->SetVisibility(false);
    }
    else
    {
        ShadowSundialRuntime::FDraw Geometry;
        Painter<ShadowSundialRuntime::FDraw> Brush{Geometry,P};
        if(Dial.bVeil)DrawVeil(Brush,CurtainCue);
        else if(Dial.bSuture)
        {
            Cue.Step=static_cast<Stitch>(Dial.StitchPhase);
            Cue.Change=Dial.PhaseAt;
            Cue.Mark=Relative(Dial.Mark);
            Cue.Foot=Relative(Dial.CutFoot);
            if(IsValid(Dial.Captive)&&Cue.Step!=Stitch::Miss&&Cue.Step!=Stitch::Severed)
            {
                Cue.Foot=Relative(Dial.Captive->GetActorLocation()-FVector::UpVector*Dial.Captive->GetSimpleCollisionHalfHeight());
                if(!Dial.bLocked)
                {
                    // While the authoritative lock packet is in flight hold the last foot
                    // sample, not the cast-start mark, and never resume tracking past lock.
                    if(Time<StitchLock||!bHaveNeedlePreview)
                    {
                        LastNeedlePreview=Dial.Captive->GetActorLocation()-FVector::UpVector*Dial.Captive->GetSimpleCollisionHalfHeight();
                        bHaveNeedlePreview=true;
                    }
                    Cue.Mark=Relative(LastNeedlePreview);
                }
            }
            DrawSuture(Brush,Cue);
        }
        auto Show=[&](UDynamicMeshComponent* Layer,UE::Geometry::FDynamicMesh3&& Part)
        {
            if(!Part.TriangleCount()){Layer->SetVisibility(false);return;}
            Layer->SetWorldLocation(Origin);
            Layer->SetMesh(MoveTemp(Part));
            Layer->SetVisibility(true);
        };
        Show(Shadow,MoveTemp(Geometry.Ink));
        Show(Threads,MoveTemp(Geometry.Glow));
        if(Curtain)Show(Curtain,MoveTemp(Geometry.Fire));
    }
    if(Dial.bVeil)
    {
        const auto Fill=[&](UPointLightComponent* L,V At,double Power)
        {
            L->SetWorldLocation(Origin+100.*FVector(At.x,-At.y,At.z));
            L->SetIntensity(float(Power));
            L->SetVisibility(Power>.01);
        };
        const double PulseGain=VeilPulse(Time);
        const double Lift=Ease(Time,.14,.67)*(1.-Ease(Time,1.50,1.96));
        const double Heat=Ease(Time,.61,1.32)*(1.-Ease(Time,VeilEnd-.08,VeilEnd+.21));
        Fill(PlumbLight,P.jewel+P.face*.052,1.91*Lift+2.6*PulseGain);
        Fill(FingerLight,P.tip[0]+P.face*.06,1.57*Lift);
        Fill(Pulse,P.tip[1]+P.face*.06,.81*Lift);
        const double Advance=CurtainX(Time);
        for(int32 I=0;I<VeilLights.Num();++I)
        {
            if(I<2)Fill(VeilLights[I],{VeilStart-.09,I==0?UrnOffset:-UrnOffset,2.04},485.*Lift+640.*PulseGain);
            else
            {
                const double Y=-9.+(I-2)*6.;
                Fill(VeilLights[I],{Advance-.22,Y,1.05},
                    Sheltered(Advance,Y,CurtainCue)?0.:(565.+825.*PulseGain+95.*std::sin(11.*Time+I))*Heat);
            }
        }
        return;
    }
    for(auto& L : VeilLights)if(L&&L->IsVisible())L->SetVisibility(false);
    if(Dial.bSuture)
    {
        const double Stop=Cue.Step==Stitch::Severed||Cue.Step==Stitch::Miss?Cue.Change:PullTime;
        const double CastGlow=Ease(Time,.11,.64)*(1.-Ease(Time,Stop+.06,Stop+.44));
        const double PinGlow=std::exp(-Sq((Time-PinTime)/.061));
        const double ReelGlow=Cue.Step==Stitch::Pulled?std::exp(-Sq((Time-PullTime)/.072)):0.;
        const auto Lamp=[&](UPointLightComponent* Light,V Pos,double Power)
        {
            Light->SetWorldLocation(Origin+FVector(Pos.x,-Pos.y,Pos.z)*100.);
            Light->SetIntensity(float(Power));
            Light->SetVisibility(Power>.004);
        };
        Lamp(Pulse,Cue.Mark+Up*.28,(38.*Ease(Time,.25,.86)*(1.-Ease(Time,1.43,1.81))+343.*PinGlow)*CastGlow);
        Lamp(FingerLight,Grip(P)+P.face*.052,(.76+1.13*PinGlow+1.64*ReelGlow)*CastGlow);
        Lamp(PlumbLight,P.jewel+P.face*.057,(1.54+2.04*PinGlow+3.22*ReelGlow)*CastGlow);
        return;
    }
    const V Q=Polar(P.yaw+.5*Pi*Progress(Time),5.85,.92);
    Pulse->SetWorldLocation(Origin+FVector(Q.x,-Q.y,Q.z)*100.);
    const double Strike=std::exp(-Sq((Time-Release)/.085));
    const double SweepLight=Ease(Time,1.32,1.41)*(1.-Ease(Time,2.50,2.66));
    Pulse->SetIntensity(float((490.+1650.*Strike)*SweepLight));
    Pulse->SetVisibility(SweepLight>.001);
    const auto LocalFill=[&](UPointLightComponent* Lamp,V Q0,double Strength)
    {
        const FVector At=Origin+FVector(Q0.x,-Q0.y,Q0.z)*100.;
        const double Factor=1.-Ease(FVector::Dist(Eye,At),950.,1550.);
        const bool bShow=Strength*Factor>.002;
        if(bShow)
        {
            Lamp->SetWorldLocation(At);
            Lamp->SetIntensity(float(Strength*Factor));
        }
        Lamp->SetVisibility(bShow);
    };
    LocalFill(PlumbLight,P.jewel+P.face*.056,
        (1.75+2.1*Strike+.92*std::exp(-Sq((Time-1.21)/.125)))*Ease(Time,.12,.72)*(1.-Ease(Time,1.68,2.31)));
    LocalFill(FingerLight,P.tip[1]+P.face*.085,
        (.95+1.67*Strike)*Ease(Time,.11,.76)*(1.-Ease(Time,2.28,2.75)));
}


