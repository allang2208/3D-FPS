// One cast serial, one timeline on each listener. Audio never drives contacts.
// Spatial one-shots are local only. Network state carries decisions, not plays.
void AShadowWidowLord::LoadRitualAssets()
{
    if(GetNetMode()==NM_DedicatedServer||RitualAttenuation)return;
    RitualAttenuation=NewObject<USoundAttenuation>(this);
    auto& Settings=RitualAttenuation->Attenuation;
    Settings.bSpatialize=true;Settings.bAttenuate=true;
    Settings.AttenuationShapeExtents=FVector(295,0,0);
    Settings.FalloffDistance=2950.f;
    for(const TCHAR* CueName : {TEXT("Thread"),TEXT("Taut"),TEXT("Plumb"),TEXT("Sweep"),TEXT("Lock"),
        TEXT("Needle"),TEXT("Pin"),TEXT("Knot"),TEXT("Sever"),TEXT("Reel"),TEXT("Kindle"),TEXT("Burst"),
        TEXT("Wall"),TEXT("Embers"),TEXT("Spark"),TEXT("Cast")})
    {
        const FString Asset=FString::Printf(TEXT("/Game/Monsters/MineZombies/ShadowWidow/Audio/S_SW_%s.S_SW_%s"),CueName,CueName);
        if(auto* Sound=LoadObject<USoundBase>(nullptr,*Asset))RitualSounds.Add(FName(CueName),Sound);
    }
    EmberCore=LoadObject<UNiagaraSystem>(nullptr,TEXT("/Game/Skills/Fireball/NS_FireballSlowBurnCore.NS_FireballSlowBurnCore"));
    EmberTrail=LoadObject<UNiagaraSystem>(nullptr,TEXT("/Game/Skills/Fireball/NS_FireballVelocityTrail.NS_FireballVelocityTrail"));
    EmberBlast=LoadObject<UNiagaraSystem>(nullptr,TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/NS_FireballImpactRealistic.NS_FireballImpactRealistic"));
    EmberWave=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/M_FireballHeatShockwave.M_FireballHeatShockwave"));
    EmberImpactSound=LoadObject<USoundBase>(nullptr,TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/S_FireballImpactLayered.S_FireballImpactLayered"));
}

void AShadowWidowLord::StopRitualSound()
{
    for(const auto& Ref:RitualVoices)
        if(UAudioComponent* Voice=Ref.Get();Voice&&Voice->IsPlaying())Voice->FadeOut(.045f,0.f);
    RitualVoices.Reset();TravelingVoice.Reset();TensionVoice.Reset();
    PlayedSounds=0;AudioSerial=-1;
}

void AShadowWidowLord::EndPlay(const EEndPlayReason::Type Reason)
{
    if(bPlayerAlly)
    {
        MonsterTargeting::UnregisterPlayerAlly(this);
    }
    StopRitualSound();
    if(PalmCharge)PalmCharge->DeactivateImmediate();
    Super::EndPlay(Reason);
}

void AShadowWidowLord::UpdateRitualSound()
{
    using namespace ShadowDial;
    if(!RitualAttenuation||State!=ENurseState::Attack||Dial.Started<0.||(Knockdown&&Knockdown->IsControlling()))
    {
        if(AudioSerial>=0)StopRitualSound();
        return;
    }
    const double T=RitualAge();
    if(T<0.)return;
    if(AudioSerial!=Dial.Serial)
    {
        StopRitualSound();
        AudioSerial=Dial.Serial;
    }
    auto Emit=[&](int Slot,double At,const TCHAR* CueName,FVector Position,float Gain,float Pitch=1.f)
    {
        if(!ShadowContact::TakeCue(PlayedSounds,Slot,T,At))return;
        const auto* Entry=RitualSounds.Find(FName(CueName));
        if(!Entry||!*Entry)return;
        const float Age=float(T-At)*Pitch;
        // Normal network jitter still gets the attack of a short sample. Older
        // clients catch up long sounds, never replay past transients in a burst.
        if(Age>=(*Entry)->GetDuration()-.035f||((*Entry)->GetDuration()<1.2f&&Age>.225f))return;
        auto* Voice=UGameplayStatics::SpawnSoundAtLocation(this,Entry->Get(),Position,FRotator::ZeroRotator,
            Gain,Pitch,Age<.075f?0.f:Age,RitualAttenuation,nullptr,true);
        if(!Voice)return;
        RitualVoices.Add(Voice);
        if(Slot==12)TravelingVoice=Voice;
        if(Slot==10)TensionVoice=Voice;
    };
    const FVector Origin=Dial.Origin;
    const FVector Plumb=KnotWorld();
    const auto MoveVoice=[&](FVector At)
    {
        if(auto* Voice=TravelingVoice.Get();Voice&&Voice->IsPlaying())Voice->SetWorldLocation(At);
    };
    if(Dial.bCinder)
    {
        Emit(0,.085,TEXT("Spark"),CastingPalm(true),.38f);
        if(Dial.bLaunched)Emit(1,Dial.PhaseAt,TEXT("Cast"),Dial.Mark,.72f);
        return;
    }
    if(Dial.bSuture)
    {
        const Stitch Stage=static_cast<Stitch>(Dial.StitchPhase);
        if(Stage==Stitch::Miss&&Dial.PhaseAt<PinTime-.001)return;
        Emit(0,.11,TEXT("Thread"),CastingPalm(false),.55f,1.07f);
        if(Dial.bLocked)
        {
            Emit(1,StitchLock,TEXT("Lock"),Dial.Mark,.53f);
            Emit(2,PinTime-.17,TEXT("Needle"),Dial.Mark+FVector(0,0,84),.61f);
            Emit(3,PinTime,TEXT("Pin"),Dial.Mark,Stage==Stitch::Miss?.65f:.96f);
        }
        if(Stage==Stitch::Caught||Stage==Stitch::Pulled)Emit(4,PinTime+.025,TEXT("Knot"),Plumb,.41f);
        if(Stage==Stitch::Caught)Emit(10,Cinch-.14,TEXT("Taut"),Plumb,.68f,.94f);
        if(Stage==Stitch::Severed)
        {
            if(TensionVoice.IsValid()){TensionVoice->FadeOut(.029f,0.f);TensionVoice.Reset();}
            Emit(5,Dial.PhaseAt,TEXT("Sever"),Plumb,.76f);
        }
        if(Stage==Stitch::Pulled)
        {
            const double U=Ease(T,Dial.PhaseAt,Dial.PhaseAt+PullDuration);
            const FVector At=FMath::Lerp(FVector(Dial.CutFoot)+FVector(0,0,64),Plumb,U);
            Emit(12,Dial.PhaseAt,TEXT("Reel"),At,.93f);MoveVoice(At);
        }
        return;
    }
    if(Dial.bVeil)
    {
        Emit(0,.14,TEXT("Thread"),CastingPalm(false),.47f,.91f);
        Emit(1,.30,TEXT("Kindle"),Origin+FVector(VeilStart,UrnOffset,1.54)*100.,.49f,1.06f);
        Emit(2,.40,TEXT("Kindle"),Origin+FVector(VeilStart,-UrnOffset,1.54)*100.,.49f,.93f);
        Emit(10,1.055,TEXT("Taut"),Plumb,.64f,.88f);
        const double X=CurtainX(T);
        FVector Listener=GetActorLocation();FRotator Rot;
        ShadowSundialRuntime::LocalView(GetWorld(),Listener,Rot);
        double Y=FMath::Clamp((Origin.Y-Listener.Y)*.01,-WidthLimit,WidthLimit);
        if(FMath::Abs(Y-Dial.LaneCenter)<HalfLane)
            Y=Dial.LaneCenter+(Y>=Dial.LaneCenter?HalfLane:-HalfLane);
        if(X<=Dial.CoverFront&&FMath::Abs(Y)<Dial.CoverHalfWidth)
            Y=Y<0.?-Dial.CoverHalfWidth:Dial.CoverHalfWidth;
        const FVector At=Origin+FVector(FMath::Max(VeilFinish,X),-Y,.96)*100.;
        Emit(3,VeilRelease,TEXT("Burst"),Origin+FVector(VeilStart,-Y,1.)*100.,1.05f);
        Emit(12,VeilRelease+.045,TEXT("Wall"),At,.82f);
        MoveVoice(At);
        Emit(4,VeilRelease+(VeilStart-Dial.CoverFront)/VeilSpeed,TEXT("Embers"),Origin+FVector(0,0,52),.57f,.8f);
        Emit(5,VeilEnd,TEXT("Embers"),At,.44f);
        return;
    }
    Emit(0,.12,TEXT("Thread"),CastingPalm(true),.56f);
    Emit(1,.59,TEXT("Plumb"),Plumb,.42f);
    Emit(10,1.055,TEXT("Taut"),Plumb,.74f);
    const V Point=Polar(Dial.StartYaw+.5*Pi*Progress(T),5.85,.61);
    const FVector At=Origin+FVector(Point.x,-Point.y,Point.z)*100.;
    Emit(12,Release,TEXT("Sweep"),At,.89f);
    MoveVoice(At);
}
