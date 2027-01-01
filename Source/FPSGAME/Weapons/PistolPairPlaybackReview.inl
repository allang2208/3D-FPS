// Opt-in, no-save exercise of real equipment selection and the evaluated first-person graph.
// Never force an equip action: that would hide a missed handoff in ApplyColdSteelProfile.
auto* Dual=Pawn->DualPistols.Get();
if(!Dual)return 2;
const TCHAR* Family[]={TEXT("ue_m1911"),TEXT("ue_pit_viper2011"),TEXT("ue_desert_eagle"),TEXT("ue_g18")};
const TCHAR* Stems[]={TEXT("N9"),TEXT("PitViper2011"),TEXT("DE50"),TEXT("G18")};
const bool IncludeStow=FParse::Param(*Params,TEXT("PairStow"));
PistolCheckR2::ClearFixtureReserve(Seed);
int32 Total=0;
for(int32 R=0;R<4;++R)for(int32 L=0;L<4;++L)for(int32 DryMask=0;DryMask<4;++DryMask)
{
    const int32 Slot=(DryMask&1)?9:6;
    auto Right=Model->CreateItem(Family[R]),Left=Model->CreateItem(Family[L]);
    Right.Place=Left.Place=1;Right.Cell=Slot;Left.Cell=Slot==6?8:11;
    Right.Magazine=(DryMask&1)?0:4;Left.Magazine=(DryMask&2)?0:4;
    Right.VirtualMagazineAmmo=Left.VirtualMagazineAmmo=0;
    const FString Prefix=FString::Printf(TEXT("%s+%s/%d/%d/"),Family[R],Family[L],Slot,DryMask);
    Model->Current=Seed;Model->Current.Items={Right,Left};Model->Current.ActiveWeaponSlot=Slot;
    Check(Prefix+TEXT("inventory reserve fixture"),PistolCheckR2::SeedReserves(Model,Model->Current,100));
    Pawn->ApplyColdSteelProfile(Model);
    const bool Active=Dual->IsPair() && Dual->Hands.Num()==2 && Dual->IsEquipping();
    Check(Prefix+TEXT("entry"),Active);
    if(!Active)continue;
    ++Total;
    const auto BodyFrame=Body->SampleLocalState();
    Check(Prefix+TEXT("body hand clocks"),BodyFrame.bDual && BodyFrame.RightHand.bEquipping &&
        BodyFrame.LeftHand.bEquipping && BodyFrame.RightHand.ProgressRate>0.f && BodyFrame.LeftHand.ProgressRate>0.f);
    auto Row=MakeShared<FJsonObject>();Row->SetStringField(TEXT("id"),Prefix);
    bool Valid=true;
    for(int32 S=0;S<2;++S)
    {
        auto& H=Dual->Hands[S];
        const bool Dry=!!(DryMask&(1<<S));
        const FString Kind=Dry?TEXT("equip_empty"):TEXT("equip");
        const FString Key=S?TEXT("L"):TEXT("R");
        const FString Expected=FString::Printf(TEXT("A_Dual_%s_%s_%s"),Stems[S?L:R],S?TEXT("l"):TEXT("r"),*Kind);
        const bool Ready=H.Mesh && H.Anim && H.Mesh->GetSkeletalMeshAsset() && H.Action &&
            H.Item.InstanceId==(S?Left:Right).InstanceId && H.Action==H.Clips.FindRef(Kind) &&
            H.Action->GetName()==Expected && H.ActionRate>0.f && H.Anim->ActionClip==H.Action &&
            H.Anim->ActionAlpha>.99f && H.Mesh->IsVisible();
        Check(Prefix+Key+TEXT("/actual draw"),Ready);
        if(!Ready){Valid=false;continue;}
        Check(Prefix+Key+TEXT("/FX sockets"),H.FX && H.FX->IsReady() && H.Mesh->DoesSocketExist(TEXT("WPN_SOCKET_Muzzle")) &&
            H.Mesh->DoesSocketExist(TEXT("WPN_SOCKET_Eject")));
        Row->SetStringField(Key+TEXT("Clip"),H.Action->GetPathName());
        Row->SetStringField(Key+TEXT("Mesh"),H.Mesh->GetSkeletalMeshAsset()->GetPathName());
        Row->SetNumberField(Key+TEXT("Rate"),H.ActionRate);
        Row->SetNumberField(Key+TEXT("Seconds"),H.Action->GetPlayLength()/H.ActionRate);
        bool All=true;
        for(const TCHAR* K:{TEXT("idle"),TEXT("idle_empty"),TEXT("sprint"),TEXT("sprint_empty"),
            TEXT("equip"),TEXT("equip_empty"),TEXT("fire"),TEXT("fire_last"),TEXT("inspect"),TEXT("inspect_empty"),
            TEXT("yield"),TEXT("yield_empty"),TEXT("reload"),TEXT("reload_empty"),TEXT("quickcombat"),TEXT("quickcombat_left"),
            TEXT("quickcombat_empty"),TEXT("quickcombat_left_empty"),TEXT("quickcombat_fitted"),TEXT("quickcombat_fitted_empty"),
            TEXT("quickcombat_left_fitted"),TEXT("quickcombat_left_fitted_empty"),TEXT("quickcombat_long"),TEXT("quickcombat_long_empty"),
            TEXT("quickcombat_left_long"),TEXT("quickcombat_left_long_empty"),TEXT("holster"),TEXT("holster_empty")})
        {
            if(!IncludeStow && FString(K).StartsWith(TEXT("holster")))continue;
            const auto* A=H.Clips.FindRef(K).Get();
            if(!A || A->GetPlayLength()<=.001f)
            {
                Check(Prefix+Key+TEXT("/missing ")+K,false);All=false;
            }
        }
        Check(Prefix+Key+TEXT("/bindings"),All);
        Valid&=All;
    }
    Observations.Add(MakeShared<FJsonValueObject>(Row));
    if(!Valid)continue;
    auto& Main=Dual->Hands[0];auto& Off=Dual->Hands[1];
    const float Lag=float(Off.ActionStarted-Main.ActionStarted)*Off.ActionRate;
    Check(Prefix+TEXT("delay"),FMath::IsNearlyEqual(Lag,7.f/60.f,.002f),Lag);
    const double Begin[]={Main.ActionStarted,Off.ActionStarted};
    const float Length[]={Main.Action->GetPlayLength(),Off.Action->GetPlayLength()};
    const auto Present=[&](int32 S,float Fraction)
    {
        auto& H=Dual->Hands[S];
        H.ActionStarted=World->GetTimeSeconds()-Fraction*Length[S]/H.ActionRate;
        H.ActionBlendStarted=H.ActionStarted;
        H.ActionTime=Dual->SampleActionTime(S);
        Dual->Pose(S,1.f/60.f);
        TickPose(H.Mesh,1.f/60.f);
        return H.Mesh->GetSocketTransform(TEXT("WPN_root"),RTS_Component);
    };
    // Refreshing the profile must not trigger a duplicate draw.
    Dual->RefreshEquipment(Model);
    Check(Prefix+TEXT("refresh"),Main.ActionStarted==Begin[0] && Off.ActionStarted==Begin[1]);
    for(int32 S=0;S<2;++S)
    {
        auto& H=Dual->Hands[S];const FString Key=S?TEXT("L"):TEXT("R");
        const auto First=Present(S,0.f);
        const auto Mid=Present(S,.50f);
        const auto End=Present(S,.999f);
        const double Move=FVector::Distance(First.GetLocation(),End.GetLocation());
        Row->SetNumberField(Key+TEXT("TravelCM"),Move);
        Row->SetNumberField(Key+TEXT("MidCM"),FVector::Distance(First.GetLocation(),Mid.GetLocation()));
        Check(Prefix+Key+TEXT("/evaluated draw"),!First.ContainsNaN() && !Mid.ContainsNaN() && !End.ContainsNaN() &&
              Move>2. && H.Anim->ActionAlpha<.05f,Move);
    }
    // Exercise actual clip retirement and the non-firing path through the controller.
    for(int32 S=0;S<2;++S)Dual->Hands[S].ActionStarted-=.02;
    Dual->Advance(.02f);
    Check(Prefix+TEXT("draw retired"),!Dual->IsEquipping());
    Dual->InterruptActions();
    {
        const bool Started=Dual->BeginPairInspect();
        Check(Prefix+TEXT("inspect"),Started);
        if(Started)
        {
            if(Main.bMW19Akimbo&&Off.bMW19Akimbo)
            {
                // Current paired takes inspect simultaneously. Verify both live
                // roles before advancing the same clocks used in normal play.
                float Longest=0.f;
                for(int32 Side=0;Side<2;++Side)
                {
                    const auto& Hand=Dual->Hands[Side];
                    const auto* Role=(DryMask&(1<<Side))?TEXT("inspect_empty"):TEXT("inspect");
                    const bool Correct=Hand.Action&&Hand.Action==Hand.Clips.FindRef(Role)&&Hand.ActionRate>0.f;
                    Check(Prefix+FString::Printf(TEXT("stereo inspect %d"),Side),Correct);
                    if(Correct)Longest=FMath::Max(Longest,Hand.Action->GetPlayLength()/Hand.ActionRate);
                }
                Main.ActionStarted-=Longest+.01;Off.ActionStarted-=Longest+.01;
                Dual->AdvancePairInspect();
            }
            else
            for(int32 Pass=0;Pass<2;++Pass)
            {
                auto& Lead=Dual->Hands[Pass];
                if(!Lead.Action)break;
                const bool HasBoth=Main.Action&&Off.Action && Lead.Action==Lead.Clips.FindRef((DryMask&(1<<Pass))?TEXT("inspect_empty"):TEXT("inspect")) &&
                    Dual->Hands[1-Pass].Action==Dual->Hands[1-Pass].Clips.FindRef((DryMask&(1<<(1-Pass)))?TEXT("yield_empty"):TEXT("yield"));
                Check(Prefix+FString::Printf(TEXT("handoff%d"),Pass),HasBoth);
                if(HasBoth)
                {
                    const float A=Lead.Action->GetPlayLength()/Lead.ActionRate;
                    const auto& Other=Dual->Hands[1-Pass];
                    Check(Prefix+TEXT("yield clock"),FMath::Abs(A-Other.Action->GetPlayLength()/Other.ActionRate)<.003f);
                    Main.ActionStarted-=A+.01;Off.ActionStarted-=A+.01;
                    // Empty hands may auto-reload as soon as an inspect ends.
                    // Sample the inspection handoff itself before the separate reload test.
                    if(DryMask==0)Dual->Advance(.01f);else Dual->AdvancePairInspect();
                }
            }
            Check(Prefix+TEXT("inspect retired"),!Main.Action&&!Off.Action);
        }
        Dual->InterruptActions();
    }
    if(IncludeStow && DryMask==0)
    {
        auto* Movement=Pawn->GetCharacterMovement();
        const auto PriorMode=Movement->MovementMode;
        const auto PriorVelocity=Movement->Velocity;
        Movement->SetMovementMode(MOVE_Walking);
        Movement->Velocity=FVector(570,0,0);
        Pawn->bIsSprinting=true;
        for(int32 S=0;S<2;++S)
        {
            Dual->Pose(S,.30f);
            auto& H=Dual->Hands[S];TickPose(H.Mesh,.016f);
            Check(Prefix+FString::Printf(TEXT("sprint %d"),S),H.Anim->SprintClip && H.Anim->SprintAlpha>.95f,H.Anim->SprintAlpha);
        }
        Pawn->bIsSprinting=false;
        Pawn->bWeaponJumpInitialized=true;Pawn->bWeaponWasFalling=false;
        Movement->SetMovementMode(MOVE_Falling);
        Movement->Velocity=FVector(320,0,625);
        Pawn->UpdateWeaponJumpPose(.033f);
        for(int32 S=0;S<2;++S)
        {
            auto& H=Dual->Hands[S];
            Dual->Pose(S,.20f);
            const auto Air=Pawn->GetWeaponJumpTransform(EFirstPersonJumpRig::Pistol,S==1);
            Check(Prefix+FString::Printf(TEXT("takeoff %d"),S),!Air.Equals(FTransform::Identity,.001) && H.Anim->SprintAlpha<.05f);
        }
        Movement->Velocity.Z=-540.f;
        for(int32 Frame=0;Frame<16;++Frame)Pawn->UpdateWeaponJumpPose(.025f);
        const auto RightFall=Pawn->GetWeaponJumpTransform(EFirstPersonJumpRig::Pistol,false);
        const auto LeftFall=Pawn->GetWeaponJumpTransform(EFirstPersonJumpRig::Pistol,true);
        Check(Prefix+TEXT("fall mirror"),!RightFall.Equals(FTransform::Identity,.001) &&
            FMath::Abs(RightFall.GetTranslation().Y+LeftFall.GetTranslation().Y)<.001);
        Movement->SetMovementMode(MOVE_Walking);Movement->Velocity=FVector::ZeroVector;
        Pawn->UpdateWeaponJumpPose(.033f);
        Check(Prefix+TEXT("landing"),!RightFall.Equals(Pawn->GetWeaponJumpTransform(EFirstPersonJumpRig::Pistol,false),.001));
        Movement->SetMovementMode(PriorMode);Movement->Velocity=PriorVelocity;
        Pawn->WeaponJumpAngles=Pawn->WeaponJumpOffset=Pawn->WeaponJumpVelocity=Pawn->WeaponJumpAngularVelocity=FVector::ZeroVector;
    }
    Dual->Reload();
    Check(Prefix+TEXT("both reload"),Main.Reloading && Off.Reloading &&
        Main.Action==Main.Clips.FindRef((DryMask&1)?TEXT("reload_empty"):TEXT("reload")) &&
        Off.Action==Off.Clips.FindRef((DryMask&2)?TEXT("reload_empty"):TEXT("reload")));
    Dual->InterruptActions();
    if(IncludeStow)
    {
        const bool Lowering=Dual->BeginWheelHolster();
        Check(Prefix+TEXT("wheel stow start"),Lowering);
        if(Lowering)
        {
            for(int32 S=0;S<2;++S)
            {
                auto& H=Dual->Hands[S];
                const FString Key=S?TEXT("L"):TEXT("R");
                const bool Correct=H.Action && H.Action==H.Clips.FindRef((DryMask&(1<<S))?TEXT("holster_empty"):TEXT("holster"));
                Check(Prefix+Key+TEXT("/stow role"),Correct);
                if(!Correct)continue;
                const auto Initial=H.Mesh->GetSocketTransform(TEXT("WPN_root"),RTS_Component);
                H.ActionStarted-=.97*H.Action->GetPlayLength()/H.ActionRate;
                H.ActionTime=Dual->SampleActionTime(S);
                Dual->Pose(S,1.f/60.f);TickPose(H.Mesh,1.f/60.f);
                const auto Final=H.Mesh->GetSocketTransform(TEXT("WPN_root"),RTS_Component);
                const double Cm=FVector::Distance(Initial.GetLocation(),Final.GetLocation());
                Check(Prefix+Key+TEXT("/stow motion"),H.Anim->ActionAlpha>.99f && Cm>3.,Cm);
            }
            Dual->CancelWheelHolster(false);
        }
        // The equip sample above must be replaceable by either primary strike.
        for(int32 Attacker=0;Attacker<2;++Attacker)
        {
            for(int32 S=0;S<2;++S)
            {
                auto& H=Dual->Hands[S];
                const FString Key=Dual->QuickCombatClipKind(S,Attacker==1);
                const auto* Clip=H.Clips.FindRef(Key).Get();
                if(!Clip){Check(Prefix+Key,false);continue;}
                Dual->StartAction(S,Key);
                const TCHAR* Palm=S?TEXT("hand_l"):TEXT("hand_r");
                FQuat Prev=FQuat::Identity;
                double Travel=0.;
                for(int32 F=0;F<=32;++F)
                {
                    H.ActionTime=Clip->GetPlayLength()*F/32.f;
                    H.ActionBlendStarted=World->GetTimeSeconds()-H.ActionTime;
                    Dual->Pose(S,.025f);TickPose(H.Mesh,.025f);
                    const auto Gun=H.Mesh->GetSocketTransform(TEXT("WPN_root"),RTS_Component);
                    const auto Wrist=H.Mesh->GetSocketTransform(Palm,RTS_Component);
                    const auto Q=Gun.GetRelativeTransform(Wrist).GetRotation();
                    if(F>0)Travel+=FMath::RadiansToDegrees(Q.AngularDistance(Prev));
                    Prev=Q;
                }
                Check(Prefix+Key+(S?TEXT("/L rotation"):TEXT("/R rotation")),S==Attacker?Travel>300.&&Travel<460.:Travel<95.,Travel);
                Dual->StopAction(S,false);
            }
        }
        if(DryMask==0)
        {
            // Synthetic audit clock; no RPC or player save.
            Pawn->SprintFireUnlockTime=-1.;
            for(int32 Side=0;Side<2;++Side)
            {
                auto& H=Dual->Hands[Side];
                const int32 Peer=Dual->Hands[1-Side].Rounds;
                H.NextShot=-1.;
                if(Side==0)Pawn->FirePressed();else Pawn->AimPressed();
                const bool Fired=H.Rounds==3 && H.Action && H.Action==H.Clips.FindRef(TEXT("fire"));
                Check(Prefix+(Side?TEXT("left trigger"):TEXT("right trigger")),Fired && Dual->Hands[1-Side].Rounds==Peer);
                if(Side==0)Pawn->FireReleased();else Pawn->AimReleased();
                Dual->StopAction(Side,false);
                H.NextShot=-1.;H.Rounds=1;H.Item.Magazine=1;
                Dual->Trigger(Side,true);Dual->Trigger(Side,false);
                Check(Prefix+(Side?TEXT("left last"):TEXT("right last")),H.Rounds==0 && H.Action && H.Action==H.Clips.FindRef(TEXT("fire_last")));
                Dual->StopAction(Side,false);
            }
            // Retain both real item IDs when the human swaps the two slots.
            Right.Magazine=Dual->Hands[0].Stats.Capacity;
            Left.Magazine=Dual->Hands[1].Stats.Capacity;
            Swap(Right.Cell,Left.Cell);
            Model->Current=Seed;Model->Current.Items={Left,Right};Model->Current.ActiveWeaponSlot=Slot;
    Check(Prefix+TEXT("inventory reserve fixture"),PistolCheckR2::SeedReserves(Model,Model->Current,100));
            Pawn->ApplyColdSteelProfile(Model);
            Check(Prefix+TEXT("instance swap redraw"),Dual->IsPair() && Dual->IsEquipping() &&
                Dual->Hands[0].Item.InstanceId==Left.InstanceId && Dual->Hands[1].Item.InstanceId==Right.InstanceId &&
                Dual->Hands[0].Rounds==Dual->Hands[0].Stats.Capacity && Dual->Hands[1].Rounds==Dual->Hands[1].Stats.Capacity &&
                Dual->Hands[0].Action==Dual->Hands[0].Clips.FindRef(TEXT("equip")) &&
                Dual->Hands[1].Action==Dual->Hands[1].Clips.FindRef(TEXT("equip")));
            Dual->InterruptActions();
        }
    }
}
Check(TEXT("all ordered loadouts"),Total==64,Total);
