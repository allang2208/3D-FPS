// Included inside RunPistolAmmoAudit so the tests call the same private production handlers as RPC dispatch.
if(FParse::Param(*Params,TEXT("Ferro")))
{
    auto A=Model->CreateItem(DesertEagleFerro::Weapon);
    A.Place=1;A.Cell=6;A.Magazine=7;A.VirtualMagazineAmmo=0;A.InstanceId=TEXT("ferro_right");
    auto B=A;B.Cell=8;B.InstanceId=TEXT("ferro_left");
    Check(FerroAudit::Fit(A,false,false,false)&&FerroAudit::Fit(B,true,false,false),TEXT("Ferro/fit"));
    Configure({A,B},30);
    const auto Scatter=G->CalculateItem(A,G->Installed(A)),Single=G->CalculateItem(B,G->Installed(B));
    Check(FMath::IsNearlyEqual(Single.Range,Scatter.Range*3.)&&FMath::IsNearlyEqual(Single.Interval,Scatter.Interval*1.5)
        &&FMath::IsNearlyEqual(Single.Recoil,Scatter.Recoil*1.25,.001)&&Single.bSemiAutoOnly,TEXT("Ferro/range interval recoil single"));
    const auto AShot=ColdSteelSkills::Snapshot(Pawn,&A,true),BShot=ColdSteelSkills::Snapshot(Pawn,&B,true);
    Check(FMath::IsNearlyEqual(BShot.CriticalDamageBonus-AShot.CriticalDamageBonus,.5f,.0001f),TEXT("Ferro/single crit +50 only once"));
    const uint32 RightId=++Shot,LeftId=++Shot;
    PS->ServerRememberPistolShot_Implementation(RightId,A.InstanceId,6,1,Pawn,false);
    PS->ServerRememberPistolShot_Implementation(LeftId,B.InstanceId,6,1,Pawn,true);
    PS->ServerRememberPistolShot_Implementation(LeftId,B.InstanceId,6,1,Pawn,false);
    const auto* RightShot=PS->RegisteredPistolShots.Find(RightId);
    const auto* LeftShot=PS->RegisteredPistolShots.Find(LeftId);
    Check(RightShot&&LeftShot&&RightShot->Projectiles.Num()==6&&LeftShot->Projectiles.Num()==1
        &&Shadow->FindItem(A.InstanceId)->Magazine==6&&Shadow->FindItem(B.InstanceId)->Magazine==6,TEXT("Ferro/mixed hands and repeated shot"));
    if(RightShot&&LeftShot)
    {
        Check(FMath::IsNearlyEqual(RightShot->FerroRangeCM*3.f,LeftShot->FerroRangeCM,.1f),TEXT("Ferro/launch range"));
        auto* Target=World->SpawnActor<AActor>(Pawn->GetPawnViewLocation()+FVector(200,0,0),FRotator::ZeroRotator);
        FColdSteelNetHitReport Report;Report.Target=Target;Report.ItemDefinition=A.Definition;Report.ItemInstance=A.InstanceId;
        Report.AimOrigin=Pawn->GetPawnViewLocation();Report.ImpactPoint=Target->GetActorLocation();Report.Direction=FVector::ForwardVector;
        Report.Flags=(1<<2)|(1<<6);Report.FireSequence=RightId;Report.ConvergenceRounds=1;
        const float Base=AShot.DamagePanel.Total()*Shadow->AmmoDamageMultiplier(A);
        Check(Base>0.f&&FMath::IsNearlyEqual(PS->ComputeServerDamage(Pawn,Report,AShot,&RightShot->Item,1.f),Base*.4f,.01f),TEXT("Ferro/40 percent per pellet"));
        FString Reason;const FColdSteelItem* Declared=nullptr;
        Report.PelletIndex=6;
        Check(!PS->ValidateHitReport(Report,Pawn,Reason,Declared),TEXT("Ferro/seventh pellet rejected"));
        Report.PelletIndex=0;Report.ItemInstance=B.InstanceId;
        Check(!PS->ValidateHitReport(Report,Pawn,Reason,Declared),TEXT("Ferro/cross hand rejected"));
        Report.ItemInstance=A.InstanceId;
        for(uint8 P=0;P<6;++P)
        {
            Report.PelletIndex=P;
            FColdSteelPreparedHit Hit;
            const bool Accepted=PS->PrepareHitReport(Report,Hit);
            Check(Accepted&&!Hit.Shot.bFerroSingleRound&&FMath::IsNearlyEqual(Hit.Damage,Base*.4f,.01f),
                FString::Printf(TEXT("Ferro/independent pellet %d"),P));
        }
        Check(!PS->ValidateHitReport(Report,Pawn,Reason,Declared),TEXT("Ferro/replayed contact rejected"));
        auto Swapped=Shadow->Snapshot();Swapped.ActiveWeaponSlot=9;
        for(auto& Entry:Swapped.Items)DesertEagleFerro::SetSingle(Entry,false);
        Shadow->AdoptNetMirror(Swapped);
        Report.ItemInstance=B.InstanceId;Report.FireSequence=LeftId;Report.PelletIndex=1;
        Check(!PS->ValidateHitReport(Report,Pawn,Reason,Declared),TEXT("Ferro/second cannon contact index rejected"));
        Report.PelletIndex=0;
        FColdSteelPreparedHit Late;
        const bool Accepted=PS->PrepareHitReport(Report,Late);
        Check(Accepted&&Late.Shot.bFerroSingleRound&&FMath::IsNearlyEqual(Late.Damage,Base*2.f,.01f)
            &&FMath::IsNearlyEqual(Late.Shot.CriticalDamageBonus,BShot.CriticalDamageBonus,.0001f),
            TEXT("Ferro/late single retains double damage crit and blunt flag after switch"));
        Target->Destroy();
    }
    // Mode input can arrive before publication of the instance's JSON.
    Configure({A},30);
    PS->ServerRememberPistolShot_Implementation(++Shot,A.InstanceId,6,1,Pawn,true);
    const auto* Early=PS->RegisteredPistolShots.Find(Shot);
    Check(Early&&Early->bFerroSingleRound&&DesertEagleFerro::SingleSelected(Early->Item)&&Early->Projectiles.Num()==1,
        TEXT("Ferro/early selector reaches paid snapshot"));
    auto Stock=Model->CreateItem(DesertEagleFerro::Weapon);Stock.Place=1;Stock.Cell=6;Stock.Magazine=7;
    Configure({Stock},30);
    PS->ServerRememberPistolShot_Implementation(++Shot,Stock.InstanceId,6,1,Pawn,true);
    Check(!PS->RegisteredPistolShots.Contains(Shot)&&Shadow->FindItem(Stock.InstanceId)->Magazine==7,TEXT("Ferro/factory cannot claim cannon mode"));
    A.Magazine=2;FerroAudit::Fit(A,false,true,true);Configure({A},50);
    const int32 Limit=G->CalculateItem(A,G->Installed(A)).Capacity;
    const auto Ammo=Shadow->AmmoDefinitionFor(A);
    PS->ServerPistolReload_Implementation(++Control,A.InstanceId,TEXT(""),6,Pawn);
    PS->ServerRememberPistolShot_Implementation(++Shot,A.InstanceId,6,1,Pawn,false);
    Check(!PS->RegisteredPistolShots.Contains(Shot),TEXT("Ferro/no fire during reload"));
    Complete(A.InstanceId);
    Check(Limit>7&&Shadow->FindItem(A.InstanceId)->Magazine==Limit&&Shadow->PouchCount(Ammo)==52-Limit,TEXT("Ferro/extended reload actual debit"));
}
