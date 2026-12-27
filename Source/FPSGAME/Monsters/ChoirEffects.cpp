#include "ChoirScore.h"
#include "ChoirDrift.h"
#include "../Combat/ArcaneGlassShieldComponent.h"
#include "Components/DynamicMeshComponent.h"
#include "Materials/MaterialInterface.h"
#include "Components/AudioComponent.h"
#include "Engine/World.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/PlayerController.h"
#include "Misc/ScopeExit.h"

#include "ChoirEmission.inl"

bool ADarkHighPriestBoss::HasAfterglow() const
{
    return DriftFX&&(DriftFX->Particles.Num()||DriftFX->Power>.04);
}
void ADarkHighPriestBoss::BindFX()
{
    if(Glow||GetNetMode()==NM_DedicatedServer)return;
    DriftFX=MakeShared<FChoirDrift>();
    FArcaneGlassShieldConfig Glass;
    Glass.EllipsoidAxesCM=Choir::WardAxes;
    Glass.RelativeOffsetCM=Choir::WardOffset;
    Glass.TranslucentSortPriority=3;
    WardGlass=NewObject<UArcaneGlassShieldComponent>(this,TEXT("PriestGlass"));
    AddInstanceComponent(WardGlass);
    WardGlass->Configure(Glass);
    WardGlass->RegisterComponent();
    WardGlass->AddTickPrerequisiteActor(this);
    auto Attach=[this](const TCHAR* Path,int32 Order)
    {
        auto* G=NewObject<UDynamicMeshComponent>(this);
        AddInstanceComponent(G);
        G->SetMobility(EComponentMobility::Movable);
        G->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        G->SetGenerateOverlapEvents(false);G->SetCanEverAffectNavigation(false);
        G->SetCastShadow(false);G->SetReceivesDecals(false);G->SetVisibility(false);
        G->bVisibleInRayTracing=false;G->bAffectDistanceFieldLighting=false;
        G->SetTangentsType(EDynamicMeshComponentTangentsMode::NoTangents);
        G->SetTranslucentSortPriority(Order);
        G->SetMaterial(0,LoadObject<UMaterialInterface>(nullptr,Path));
        G->RegisterComponent();
        return G;
    };
    Ink=Attach(Choir::InkPath,1);
    Glow=Attach(Choir::GlowPath,2);
    Bounce=NewObject<UPointLightComponent>(this);AddInstanceComponent(Bounce);
    Bounce->SetMobility(EComponentMobility::Movable);Bounce->SetCastShadows(false);
    Bounce->SetIntensityUnits(ELightUnits::Candelas);Bounce->SetVisibility(false);
    Bounce->SetSourceRadius(31.f);Bounce->SetAttenuationRadius(435.f);
    Bounce->SetAffectTranslucentLighting(false);
    Bounce->RegisterComponent();
}
void ADarkHighPriestBoss::ClearWardGlass()
{
    if(WardGlass&&bGlassVisible)WardGlass->ClearImmediately();
    bGlassVisible=false;
}
void ADarkHighPriestBoss::UpdateWardGlass()
{
    if(!WardGlass||(!bGlassVisible&&Shield.Remaining<=0.f&&!Shield.bShattered))return;
    const double Clock=Now();
    const double Left=Shield.Until-Clock;
    const double AgeSec=Clock-Shield.Hit;
    const bool Alive=Shield.Remaining>0.f&&Left>0.;
    const bool Breaking=Shield.bShattered&&AgeSec>=-.15&&AgeSec<1.14;
    if(IsMonsterDead()||(!Alive&&!Breaking)){ClearWardGlass();return;}
    if(GlassEpoch!=Shield.Until)
    {
        ClearWardGlass();
        GlassEpoch=Shield.Until;
        SeenGlassSequence=Shield.Contacts.IsEmpty()?0:uint16(Shield.Contacts[0].Id-1);
    }
    bGlassVisible=true;
    const float Born=FMath::SmoothStep(0.f,.19f,float(Choir::WardTime-Left));
    const float Release=Breaking?1.f:FMath::SmoothStep(0.f,.34f,float(Left));
    WardGlass->SetArcaneFadeAlpha(1.f-(Breaking?1.f:Born*Release));
    WardGlass->SetShieldState(Shield.Remaining,Shield.Maximum,true);
    for(const FChoirGlassHit& Contact:Shield.Contacts)
    {
        const uint16 Step=uint16(Contact.Id-SeenGlassSequence);
        if(Step==0||Step>=32768)continue;
        // Defer a future hit when the local estimate of server time is catching up.
        if(Clock-Contact.At<-.15)break;
        SeenGlassSequence=Contact.Id;
        if(Clock-Contact.At>.47)continue;
        if(Breaking&&Contact.Id==Shield.Contacts.Last().Id)
        {
#if WITH_EDITOR
            ++PresentedBreaks;
#endif
            WardGlass->NotifyShieldBreak(Contact.Direction);
            // Only the replicated terminal hit shatters the shield. A timeout is silent.
            if(BreakVoice)
            {
                BreakVoice->SetWorldLocation(GetActorLocation()+Choir::WardOffset+Contact.Direction*Choir::WardAxes);
                BreakVoice->Play(FMath::Max(0.f,float(Clock-Contact.At)));
            }
        }
        else
        {
#if WITH_EDITOR
            ++PresentedRipples;
#endif
            WardGlass->NotifyShieldImpact(Contact.Direction,Contact.Strength*.01f);
        }
    }
}
void ADarkHighPriestBoss::HideFX()
{
    if(DriftFX&&DriftFX->Stamp>=0.)DriftFX->Reset();
    for(auto* G:{Glow.Get(),Ink.Get()})if(G&&G->IsVisible())G->SetVisibility(false);
    if(Bounce&&Bounce->IsVisible())Bounce->SetVisibility(false);
}

void ADarkHighPriestBoss::DrawRite(float Time)
{
    using namespace Choir;
    using namespace ChoirPaint;
    if(!Ink||!Glow)return;
#if WITH_EDITOR
    const double StartMeasure=bMeasureFX?FPlatformTime::Seconds():0.;
    ON_SCOPE_EXIT {if(bMeasureFX)MeasuredFXMs=1000.*(FPlatformTime::Seconds()-StartMeasure);};
    ReviewTriangles=0;
#endif
    const V Root=GetActorLocation();
    V Eye=Root+GetActorForwardVector()*740.+Z*40.;
    // The first controller on a listen host need not own a viewport.
    double Closest=TNumericLimits<double>::Max();
    for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It)
    {
        auto* PC=It->Get();
        if(!PC||!PC->IsLocalController())continue;
        FVector View;FRotator R;PC->GetPlayerViewPoint(View,R);
        const double Dist=V::DistSquared(View,Root);
        if(Dist<Closest){Closest=Dist;Eye=View;}
    }
#if WITH_EDITOR
    if(!ReviewEye.IsNearlyZero())Eye=ReviewEye;
#endif
    if(V::DistSquared(Eye,Root)>FMath::Square(6400.)){HideFX();return;}
    FChoirDrift& Air=*DriftFX;
    const double ServerClock=Now();
    Air.Advance(ServerClock,Root);
    auto ApplyLamp=[&](V At,C Hue,double Energy)
    {
        Air.Illuminate(At,Hue,Energy);
        if(!Bounce)return;
        const bool Visible=Air.Power>.08;
        if(Visible)
        {
            Bounce->SetWorldLocation(Air.Lamp);
            Bounce->SetLightColor(Air.Color);
            Bounce->SetIntensity(float(Air.Power));
        }
        if(Bounce->IsVisible()!=Visible)Bounce->SetVisibility(Visible);
    };
    // A stable shield has its own component. Keep its lamp, without allocating
    // two transient mesh builders when there are no particles or cast marks.
    if(Time<0.f&&!bShowingEntry&&!IsMonsterDead()&&Shield.Remaining>0.f&&!Shield.bShattered&&Air.Particles.IsEmpty())
    {
        if(Ink->IsVisible())Ink->SetVisibility(false);
        if(Glow->IsVisible())Glow->SetVisibility(false);
        const bool Near=V::DistSquared(Eye,Root)<FMath::Square(2100.);
        ApplyLamp(Root+WardOffset+Dir(GetActorRotation().Yaw)*109.,Moon,
            Near?28.*Rise(0,.34f,float(Shield.Until-ServerClock)):0.);
        return;
    }
    FBrush B(Eye,Root,*Glow->GetMesh(),*Ink->GetMesh());
    const V Base=Root-Z*158.;
    const M Move=Rite.Move;
    const bool Active=!IsMonsterDead()&&Move!=M::None&&Time>=0;
    if(Active)ShedEmbers(Time);
    const float Beat=Active?Note(Move).Release/60.f:0;
    const float T=Time-Beat;
    const V Ahead=Dir(Active?Rite.Yaw:GetActorRotation().Yaw);
    const V Right=Z^Ahead;
    const V O=Active?V(Rite.Origin)-Z*158.:Base;
    const float Phase=Active?Life(Time,0,Note(Move).Frames/60.f,.27f):0;
    V Lamp=Root;C Tint=Amber;float Power=0;
    auto Light=[&](V P,C Hue,double Energy)
    {
        if(Energy>Power){Power=float(Energy);Lamp=P;Tint=Hue;}
    };
    // On the ninth mask the tether breaks in the same chest frame as both fingers.
    if(bShowingEntry&&!IsMonsterDead())
    {
        const float AgeS=FMath::Max(0.f,float(Age()));
        const double Binding=Life(AgeS,.02f,1.07f,.22f);
        const double Free=Life(AgeS,.72f,1.67f,.25f);
        const V Len=GetMesh()->GetSocketLocation(TEXT("Shard_L"));
        const V Ren=GetMesh()->GetSocketLocation(TEXT("Shard_R"));
        V Pin=(Len+Ren)*.5+Ahead*9;
        for(int I=0;I<8 && Binding>.006;++I)
        {
            const FName Jaw(*FString::Printf(TEXT("Jaw%d"),I));
            V P=GetMesh()->GetSocketLocation(Jaw)+Ahead*10;
            const V Anchor=P;
            for(int J=1;J<=12;++J)
            {
                const double Frac=J/12.;
                V Q=FMath::Lerp(Anchor,Pin,Frac)+FMath::Sin(PI*Frac)*(Ahead*53+Z*(5+6*sin(7*AgeS+I+Frac*6)));
                B.Line(P,Q,2.6,Blood,Binding*.56,.93);P=Q;
            }
        }
        if(Free>.002)
        {
            B.Cinders(Pin,56,AgeS*2,Free,Moon,39,45);
            B.Burst(Pin,AgeS-.86,82,Moon,121);
            for(V P:{Len,Ren})
            {
                B.Card(P+Ahead*7,25,36,AgeS,10,Moon,Free*.42);
                B.Wisp(P+Ahead*5,37,AgeS,47,Smoke,Free*.41);
            }
            Light(Pin+Ahead*32,Moon,Free*29);
        }
    }
    if(IsMonsterDead())
    {
        const double Break=Life(Time,.45f,1.46f,.32f);
        const double RiseOut=Life(Time,1.31f,2.35f,.35f);
        for(int I=0;I<8;++I)
        {
            V Anchor=GetMesh()->GetSocketLocation(*FString::Printf(TEXT("Jaw%d"),I));
            V P=Anchor+Z*(RiseOut*73+6.)+Right*(RiseOut*18*sin(3*Time+I));
            B.Wisp(P,33,Time,I,Gloom,.73*Break+.57*RiseOut);
            B.Card(P,37,44,I*2.11+Time,12,Amber,Break*.76+RiseOut*.6);
            B.Cinders(P,22,Time*1.25,RiseOut,Amber,7,52+I);
        }
        const V At=Base-Ahead*249;
        if(Time>1.335f)
        {
            B.Burst(At,Time-1.335f,137,Bronze,117);
            Light(At+Z*39,Amber,Life(Time,1.32f,1.81f,.11f)*24);
        }
    }
    if(Active&&Melee(Move))
    {
        const bool Sweep=Move==M::Rake;const int H=Sweep?1:0;
        const V A=Sweep?Z:Right;
        const C Hue=Sweep?Blood:Amber;
        const double F=Life(T,-.36f,.49f,.195f);
        const V Palm=Emitter(Time,H);
        // Torn cloth-like umbra carrying three independently fading cuts.
        for(int J=0;J<19&&F>.01;++J)
        {
            const float U=J/19.f,V0=(J+1)/19.f;
            V P=Emitter(FMath::Max(.0f,Time-U*.221f),H),Q=Emitter(FMath::Max(.0f,Time-V0*.221f),H);
            if((P-Q).Size()<.35)continue;
            auto Curl=[&](double Y)
            {
                return Y*Y*(Right*14.*sin(Y*6.-T*10.)+Z*(17.+11.*cos(Y*7.-T*6.)));
            };
            P+=Curl(U);Q+=Curl(V0);
            const V S=A*26+Ahead*15;
            B.Quad(P-S,P+S,Q+S,Q-S,Gloom,F*(1-U)*.8,5,true,F*(1-V0)*.81,U,V0);
            B.Quad(P-S,P+S,Q+S,Q-S,Hue,F*(1-U)*.42,5,false,F*(1-V0)*.4,U,V0);
            for(int Digit=-1;Digit<=1;++Digit)
            {
                const double Stray=Digit*9.5;
                auto Finger=[&](double Y){return A*(Stray*(1.-.52*Y)+Y*4.*FMath::Sin(19*Y+Digit*3.1))+Ahead*(15.-17*Y);};
                const V C0=P+Finger(U),C1=Q+Finger(V0);
                B.Line(C0,C1,4.7*(1.-U)+.3,Digit?Hue:Amber,F*(1.-U)*.97,.85);
                if(J<8)B.Line(C0,C1,1.45,Bone,F*(1.-U)*.83,.85);
            }

        }
        B.Card(Palm,27,28,Time*2,9,Hue,F*.78);

        Light(Palm+Z*28,Hue,F*21);
        if(Sweep)
        {
            const V P=Emitter(43.f/60,1)+Ahead*34;
            B.Burst(P,T-.065f,86,Hue,2);
        }
        else
        {
            V P=Emitter(65.f/60,0);P.Z=O.Z;
            B.Scar(P,76,Hue,Life(T,-.36f,.76f,.21f),Life(T,-.17f,.32f,.15f),7);
            B.Burst(P,T-.04f,144,Hue,12);
            Light(P+Z*55,Hue,49.*Life(T,-.03f,.38f,.08f));
        }
    }
    if(Active&&Move==M::Needle)
    {
        const float Charge=Rise(-.84f,-.29f,T)*(1.f-Rise(-.02f,.17f,T));
        const V Hand=Emitter(Time,0);
        B.Card(Hand,43,48,Time*2,9,Blood,Charge);
        B.Card(Hand,15,15,0,14,Bone,Charge*1.14);

        for(int I=0;I<8&&Charge>.008;++I)
        {
            const double In=Rise(-.84f+.02f*I,.02f,T);
            const V N=Unit(I*2.4-Time*3.-In*3.1);
            const V P=Hand+(N+Z*.54*sin(I*.7+In*6.))*(91.-83.*In);
            B.Vapor(P,18.+17.*In,I+In,In*.82,Blood,Charge*.74,.52);
            B.Ember(P,N*14.,1.23,Amber,Charge);
        }
        Light(Hand,Blood,20*Charge);
        if(T>=0&&Rite.bLocked)
        {
            const float Length=Rite.Stopped>=0?Rite.Stopped-Beat:BoltRange/BoltSpeed;
            const float Fade=Rise(0,.039f,T)*(1.f-Rise(Length,Length+.11f,T));
            const V D=(Rite.BoltEnd-Rite.BoltSource).GetSafeNormal();
            const V Point=V(Rite.BoltSource)+D*(BoltSpeed*FMath::Min(T,Length));
            V U,W;D.FindBestAxisVectors(U,W);
            B.Shard(Point-D*FMath::Min(60.f,BoltSpeed*T),Point+D*6,6.8,Fade,Bone,32);
            B.Card(Point,35,35,Time,14,Amber,Fade);
            Light(Point,Blood,28*Fade);
            // Travel time at each knot lets the rear catch the tip after contact.
            V Prev=Point;
            const V Across=(D^(Eye-Point)).GetSafeNormal(UE_SMALL_NUMBER,U);
            double LastOpacity=Fade;
            for(int K=1;K<=22;++K)
            {
                const double Y=K/22., Sample=FMath::Max(0.,T-.193*Y);
                const double A=Sample*21.;
                const V P=V(Rite.BoltSource)+D*(BoltSpeed*FMath::Min(double(Length),Sample))
                    +(U*sin(A)+W*cos(A))*(Y*Y*24.);
                const double Op=(1.-Y*Y)*Rise(0,.027f,Sample)*(1.-Rise(Length,Length+.127f,Sample));
                // Continuous UVs and a shared cross section at every join. Each stroke
                // consumes one wake texture, even as its head stops and the tail catches up.
                const double X=(K-1)/22.;
                if((P-Prev).SizeSquared()>.01)
                {
                    const V Wide=Across*(18.+18.*X),NextWide=Across*(18.+18.*Y);
                    const V Thin=Across*(6.1-4.9*X),NextThin=Across*(6.1-4.9*Y);
                    B.Quad(Prev-Wide,Prev+Wide,P+NextWide,P-NextWide,Blood,LastOpacity*.84,5,false,Op*.84,X,Y);
                    B.Quad(Prev-Thin,Prev+Thin,P+NextThin,P-NextThin,Amber,LastOpacity*.85,4,false,Op*.85,X,Y);
                }
                LastOpacity=Op;
                Prev=P;
            }
            if(Rite.Stopped>=0)B.Burst(Rite.BoltEnd,T-Length,101,Blood,6);
        }
    }

    auto Wave=[&](float AgeSec,C Hue)
    {
        if(AgeSec<-.48f||AgeSec>WaveRange/WaveSpeed+.34f)return;
        const double F=Life(AgeSec,-.49f,WaveRange/WaveSpeed+.34f,.25f);
        const double Radius=FMath::Clamp(AgeSec*WaveSpeed,44.f,WaveRange);
        const int Count=B.Near?96:54;
        const double Spacing=Sat(Radius/388.);
        for(int I=0;I<Count;++I)
        {
            auto Point=[&](int K)
            {
                const double Angle=K*2.*PI/Count;
                return Unit(Angle)*(Radius+5.*sin(Angle*9+Time*5)+3.*cos(Angle*17-Time*3));
            };
            V P=Point(I),Q=Point(I+1);
            V D=P.GetSafeNormal(),E=Q.GetSafeNormal();
            const double W=FMath::Min(92.,Radius*.49);
            const double Y=(I%6)/6.;
            B.Quad(O+P-D*W,O+P+D*W,O+Q+E*W,O+Q-E*W,Coal,.9*F,7,true,-1,Y,Y+1./6);
            B.Quad(O+P-D*W+Z,O+P+D*W+Z,O+Q+E*W+Z,O+Q-E*W+Z,Hue,F*.86,7,false,-1,Y,Y+1./6);
            if(Seed(I+16)>.18)
            {
                const double H=29.+Seed(I)*39;
                const double Surge=.68+.32*sin(AgeSec*13.+I*.85);
                const double Op=F*(.125+.875*Spacing);
                V Lip=O+P-D*H*.38+Z*(8+H*Surge*.45);
                B.Wisp(Lip,H*1.26,Time,I,Smoke,Op*.59);
                B.Card(Lip,H*1.17,H*(.31+.39*Surge),Seed(I)*.5,12,Amber,Op*.76);
                B.Ember(Lip,-D*(14.+14.*Surge)-Z*9,1.68,Hue,Op*Surge);
            }
        }
        Light(O+Ahead*FMath::Min(Radius,307.)+Z*61,Hue,F*47);
    };
    if(Active&&Move==M::Chorus)
    {
        Wave(T,Blood);
        const double Calling=Life(T,-.89f,.89f,.32f);
        const V Core=Emitter(Time,2)+Ahead*25;
        for(int I=0;I<8&&Calling>.01;++I)
        {
            const FName BoneId(*FString::Printf(TEXT("Jaw%d"),I));
            V Mouth=GetMesh()->GetSocketLocation(BoneId)+Ahead*9;
            const double Flow=FMath::Frac((T+1.2)*1.7+I*.277);
            B.Card(Mouth,12,20,Time+I,14,Blood,Calling*.92);
            V P=Mouth;
            for(int J=1;J<=8;++J)
            {
                const double Part=J/8.;
                const V Q=FMath::Lerp(Mouth,Core,Part)+(Z*17+Right*13)*sin(PI*Part)*sin(6.*Part+Time*7+I);
                B.Line(P,Q,5.25,Amber,.71*Calling*FMath::Max(0.,1.-FMath::Abs(Flow-Part)*2.7),.73,5);
                P=Q;
            }
        }

        B.Card(Core,52,54,Time,9,Blood,Calling*.42);
        B.Burst(Emitter(Beat,2)+Ahead*25,T,93,Blood,29);
    }
    if(Active&&Rite.bLocked&&Move==M::Thorns)
    {
        for(int K=0;K<3;++K)
        {
            const float AgeSec=Time-(82+22*K)/60.f;
            const float Heat=Life(AgeSec,-.42f,.59f,.32f);
            V At=Spike(K);
            B.Scar(At,ThornRadius,Amber,Life(AgeSec,-1.07f,.97f,.24f)*Rise(49.f/60.f,59.f/60.f,Time),Heat,K+6);
            B.Burst(At,AgeSec,168,Amber,K+5);
            Light(At+Z*61,Amber,Heat*47);
            for(int J=0;J<11;++J)
            {
                const int Key=J+K*13;
                const V D=Unit(J*2.3999+K);
                const double S=AgeSec-(J?.034+.125*Seed(Key+8):0.);
                const double Hatch=Rise(0,.098f+.085f*Seed(Key),S);
                const double Crumble=Rise(.31f+.18f*Seed(Key+12),.84f+.19f*Seed(Key+50),S);
                const double H=Hatch*(1.-Crumble);
                if(H<.002)continue;
                const double Height=J?86+Seed(J+K*7)*129:325;
                const V Foot=At+D*(J?37+42*Seed(J+14):0)-Z*8;
                V Tip=Foot+Z*(Hatch*Height*(1.-.72*Crumble*Crumble))
                    +D*((J?56:19)*Hatch+Height*.34*Crumble);
                B.Shard(Foot,Tip,(J?12+16*Seed(J+32):47)*(1.-.7*Crumble),H,J?Amber:Gold,Key);
                const double Dust=Envelope(Crumble,1.,.19,.38);
                if(Dust>.01)
                {
                    V Split=Tip+D*(45.*Crumble)-Z*(19.*Crumble*Crumble);
                    B.Shard(Split,Split+D*29+Z*(23-66*Crumble),6.,Dust,Gold,Key+19);
                    B.Vapor(Split,45.+37*Crumble,Key,Crumble,Amber,Dust*.67,.36);
                }
            }
        }
    }
    auto Lanes=[&](bool Second)
    {
        const bool Sun=Move==M::Eclipse;
        const float DT=Time-(Second?Volley2:Beat);
        const double Lock=Note(Move).Lock/60.;
        const double Warn=Life(DT,Sun?-.86f:-1.f,.62f,.19f)*Rise(Lock,Lock+.16,Time);
        const double Cast=Envelope(DT+.035,.69,.083,.25);
        if(Warn+Cast<.01||!Rite.bLocked)return;
        for(int K=0;K<(Sun?8:3);++K)
        {
            V End=BeamEnd(K,Second);
            const double Len=(End-O).Size2D();if(Len<20.)continue;
            const V Axis=(End-O).GetSafeNormal(),N=Z^Axis;
            C Hue=Sun?(Second?Blood:Amber):Gold;
            const int Key=K+int(Second)*9;
            const double Heat=Life(DT,-.41f,.34f,.28f);
            const C Fracture=Sun?(Second?Blood:C(.73f,.235f,.068f)):C(.77f,.30f,.09f);
            B.Fault(O,End,Sun?RayWidth:ThreadWidth,Fracture,Warn,Heat,Key);
            if(Cast<.006)continue;
            // Dry splinters and suspended soot above a sheared seam. No flat damage curtain.
            const int Count=FMath::Max(4,int(Len/(B.Near?69.:118.)));
            V Prev=Sun?O+Z*53:Emitter(Time,K==0?0:K==2?1:2);
            if(!Sun)B.Card(Prev,37,44,Time,9,Gold,Cast);
            for(int J=1;J<=Count;++J)
            {
                const int ID=J+Key*53;
                const double Seed0=Seed(ID),Y=double(J)/Count;
                const V At=FMath::Lerp(O,End,Y);
                const double Roll=DT-Y*.128-.034*Seed(ID+60);
                const double Pulse=Envelope(Roll+.042,.47+.135*Seed0,.14,.23);
                const double Drift=Rise(.0f,.53f,Roll);
                const double Sway=sin(17.*Roll-J*.63+K)*13.;
                const V Tip=At+Z*((Sun?49.:71.)+Pulse*(29.*Seed0+Sway)+Drift*43.)
                    +N*((Seed0-.5)*21.+Sway*.66+Drift*32.*cos(ID));
                // The hairline flashes along the entire damage path on contact.
                // Crumbling dust follows behind it and peels sideways in separate eddies.
                B.Line(Prev,Tip,Sun?16:12,Hue,Pulse*.56,1.,5);
                B.Line(Prev,Tip,Sun?3.7:2.9,Bone,.38*Cast+.34*Pulse,.81);
                const V Plume=At+Z*(17.+Drift*(45.+69*Seed0))+N*(Drift*Sway*3.6);
                B.Vapor(Plume,(52+39*Seed0)*(.71+.57*Drift),ID+.55*Drift,Drift,Hue,Pulse*.77,.83);
                B.Card(Plume,52+Seed0*22,37+Seed0*39,J*.21+Drift*.49,J%4,Hue,Pulse*.24);
                for(int L=0;L<(B.Near?3:1);++L)
                {
                    const double A=(Roll-.041*L)/(.41+.16*Seed(ID+7*L));
                    const double F=Sat(A),Launch=96.+121.*Seed(ID+3*L+5);
                    const V Side=N*(Seed(ID+L+11)-.5)*134.+Axis*(Seed(ID+L+1)-.5)*48.;
                    V P=At+Z*(8.+Launch*2.8*F*(1.-F))+Side*F;
                    B.Ember(P,-(Z*(Launch*2.8*(1.-2.*F))+Side)*.049,1.71,L?Hue:Bone,Envelope(A,1.));
                }
                if(B.Near&&J%2==0)B.Card(Tip+Z*15,69,64,Time+J,12,Hue,Pulse*.53);
                Prev=Tip;
            }
            Light(O+Ahead*(185.+61.*Rise(0,.53f,DT))+Z*123,Hue,Cast*62);
        }
    };
    if(Active&&Move==M::Threads)
    {
        Lanes(false);
        for(int J=0;J<2;++J)
        {
            V H=Emitter(Time,J);

            B.Card(H,35,29,Time,9,Amber,Life(T,-1.1f,.14f,.13f));
        }
    }
    if(Active&&Move==M::Eclipse)
    {
        const V Orb=O+Z*501;
        const double Open=Rise(.3f,1.46f,Time), Collapse=Rise(3.24f,3.69f,Time);
        const double Growth=Open*(1.-Rise(3.55f,3.99f,Time));
        if(Growth>.006)
        {
            const double Beat1=Envelope(Time-Beat+.24,.59,.34,.42);
            const double Beat2=Envelope(Time-Volley2+.24,.59,.34,.42);
            const double Pulse=Beat1+Beat2;
            const double R=91.*(.26+.74*Open)*(1.-.73*Collapse)*(1.+.079*Pulse+.024*sin(Time*7.5));
            V U,W;(Eye-Orb).GetSafeNormal().FindBestAxisVectors(U,W);
            auto Axis=[&](double A){return U*sin(A)+W*cos(A);};
            for(int I=0;I<47;++I)
            {
            const double A=2*PI*I/47.+Time*.32+.41*Collapse;
                const double H=1.+.13*sin(3.*A+Time*3.)+.073*cos(A*7.-Time*4.);
                V D=Axis(A),Edge=Orb+D*(R*H);
                const double Cycle=Time*(.72+.79*Seed(I+8))+Seed(I+53);
                const double F=Cycle-floor(Cycle);
                const double Flame=Envelope(F,1.,.19,.32)*Growth;
                V Plume=Orb+Axis(A+F*.68)*(R*(H+.19+.44*F)+Pulse*26.);
                B.Wisp(Edge,R*.54+8,Time,I,Gloom,.83*Growth);
                B.Vapor(Plume,(37.+35.*F)*(.66+.34*Open),A+.6*F,F,Amber,Flame*.74,.92);
                B.Card(Edge+D*16,R*.51+8,R*.41+8,A+Time,I%4,Amber,(.12+.15*Flame)*Growth);
                B.Ember(Plume,Axis(A-1.8)*(8+Seed(I+17)*29),1.73,Gold,Flame);
                if(I%4==0)
                {
                    V Prev=Edge;
                    for(int J=1;J<=10;++J)
                    {
                        const double Y=J*.1;
                        const double Bend=sin(PI*Y);
                        const double Size=R*(.21+.79*Seed(I+1))*(.57+F)+Pulse*38.;
                        V P=Orb+Axis(A+Y*(.37+.31*F))*(R*H+Size*Bend);
                        B.Line(Prev,P,4.+5.*Bend,I%3?Blood:Amber,Flame*.68,.92,5);Prev=P;
                    }
                }
            }
            B.Card(Orb,R*1.24,R*1.24,0,14,C(.001f,.0005f,.001f),Growth,true);
            B.Card(Orb,R*2.16,R*2.16,Time*.31,10,Amber,Growth*(.67+.24*Pulse));
            B.Card(Orb,R*2.12,R*2.12,-Time*.41,10,Blood,Growth*.46);
            // Draw sparks inward on long eccentric paths, release them with the final collapse.
            for(int J=0;J<(B.Near?84:42);++J)
            {
                const double Clock=Time*(.47+.63*Seed(J))+Seed(J+91);
                const double F=Clock-floor(Clock);
                const double A=J*2.39996+F*(1.37+2.1*F);
                const double Dist=R+19.+(1.-F)*(114.+123.*Seed(J+15));
                const V P=Orb+Axis(A)*Dist+Z*(1.-F)*45.;
                B.Ember(P,Axis(A-1.39)*(8.+24.*F),1.05,J%2?Amber:Blood,Envelope(F,1.,.3,.51)*Growth);
            }
            for(int K=0;K<2;++K)
            {
                const V ChannelStart=Emitter(Time,K);
                V Prev=ChannelStart;
                const V Normal=(Eye-Orb).GetSafeNormal();
                const double CameraDistance=FMath::Max(1.,V::Dist(Eye,Orb));
                auto Rim=[&](V At)
                {
                    const V D=At-Orb;
                    const double Depth=FMath::Max(.08,1.-D.Dot(Normal)/CameraDistance);
                    const double Projected=(D-Normal*D.Dot(Normal)).Size()/Depth;
                    return Rise(.93f,1.32f,Projected/FMath::Max(1.,R));
                };
                double Weight=Rim(Prev);
                for(int I=1;I<=24;++I)
                {
                    const double Y=I/24.,Angle=Y*8.3-Time*3+PI*K;
                    V P=FMath::Lerp(ChannelStart,Orb,Y)+(Ahead*sin(Angle)+Right*cos(Angle))*R*Y;
                    const double Flow=.55+.45*cos(13.*Y-Time*9.);
                    // The additive stream feeds the corona, never the dark centre.
                    const double RimWeight=Rim(P);
                    const V Side=((P-Prev)^(Eye-Prev)).GetSafeNormal(UE_SMALL_NUMBER,Right)*(4.+7.*Flow);
                    B.Quad(Prev-Side,Prev+Side,P+Side,P-Side,Amber,Growth*Flow*.57*Weight,5,false,Growth*Flow*.57*RimWeight,Y-1./24.,Y);
                    if(I%2)B.Wisp(P,29,Time,I,Gloom,Growth*.42*RimWeight);
                    Prev=P;Weight=RimWeight;
                }
            }
            Light(Orb-Z*121,Amber,Growth*(97.+49.*Pulse));
        }
        Lanes(false);Lanes(true);Wave(Time-LastWave,Blood);
        B.Burst(Orb,Time-3.63,245,Amber,33);
    }
    const float Remain=float(Shield.Until-ServerClock);
    const double SinceHit=ServerClock-Shield.Hit;
    const bool Forming=Active&&Move==M::Ward&&T<0;
    const bool Broken=Shield.bShattered&&SinceHit>=0&&SinceHit<1.11;
    if(!IsMonsterDead()&&(Forming||Shield.Remaining>0||Broken))
    {
        const double Clock=WardTime-Remain;
        const V Center=Root+WardOffset;
        const double Charge=Forming?Rise(-.78f,0.f,T):0.;
        double Strength=Forming?Charge:(Broken?0.:Rise(0,.34f,Remain));
        // The continuous glass surface owns all live hits. Keep C03's peeling facets,
        // rolling vapour and falling embers exclusively for actual shield depletion.
        for(int j=0;Broken&&j<19;++j)
        {
            const double Seed0=Seed(j+32);
            const double Drift=Rise(.02*Seed0,.56+.51*Seed0,SinceHit);
            const double Hit=Envelope(SinceHit-j*.007,.33,.18,.28);
            const double Op=Rise(.0,.074+.052*Seed0,SinceHit)*(1.-Drift);
            if(Op<.004)continue;
            Strength=FMath::Max(Strength,Op);
            const double A=2*PI*j/19.+Clock*.27+Drift*(Seed0-.5)*1.14;
            V N=Unit(A),U=Z^N;
            const double Radius=WardAxes.X-7.+Drift*(43.+88*Seed(j+91))-Hit*21.;
            V Mid=Center+N*(Radius+9*sin(A*3.+Clock*2))
                +Z*(9.*sin(Clock*2.3+j*2.1)+Drift*(127.*Seed0-185.*Drift));
            const double Facing=FMath::Abs(N.Dot((Eye-Mid).GetSafeNormal()));
            const double F=Op*(.24+.73*(1.-Facing*Facing))*(.69+.39*Hit);
            const double Tilt=.11*sin(j+Clock*2.1)+Drift*(Seed0-.33)*5.;
            const V Up=(Z*cos(Tilt)+U*sin(Tilt))*(1.-.61*Drift);
            U=(U*cos(Tilt)-Z*sin(Tilt))*(1.-.61*Drift);
            V Foot=Mid-Up*(91+52*Seed(j))-N*29;
            V Tip=Mid+Up*(77+83*Seed(j+2))-N*(44+27*Seed(j+28))+U*(Seed(j+10)-.5)*76;
            V Left=Mid-U*36+Up*(19-48*Seed(j+42));
            V Edge=Mid+U*32+Up*(51-54*Seed(j+5));
            B.Quad(Foot,Edge,Tip,Left,Gloom,F*.81,11,true);
            B.Quad(Foot,Edge,Tip,Left,Moon,F*.52,11);
            B.Line(Foot,Left,1.37,Gold,F*.71,.27);
            B.Line(Edge,Tip,1.7,Bone,F*.83,.2);
            B.Wisp(Foot+Z*21,62,Clock,j,Gloom,Op*.43);
            if(j%2==0)B.Cinders(Mid,52,Clock+3.,F,Gold,9,j*12);
            B.Vapor(Mid+N*46.*Drift,71.+42.*Drift,j+Drift,Drift,Moon,Envelope(Drift,1.)*.8,.75);
        }
        if(Active&&Move==M::Ward)B.Card(Emitter(Time,3)+Ahead*52,35,39,Clock,9,Moon,Phase*.64);
        Light(Center+Ahead*109,Moon,Strength*28);
        if(Forming)B.Cinders(Emitter(Time,3)+Ahead*42,65.,Time,Charge,Moon,19,82);
        if(Broken)B.Burst(Center,SinceHit,242,Moon,44);
    }
    Air.Paint(B);
    ApplyLamp(Lamp,Tint,B.Near?Power:0.);
#if WITH_EDITOR
    ReviewTriangles=(B.Light.Used+B.Shade.Used)/2;
#endif
    auto Publish=[](UDynamicMeshComponent* Layer,FQuadLayer& Batch)
    {
        const bool Show=Batch.Used>0;
        if(Show)
        {
            Batch.CollapseTail();
            if(Batch.Used>Batch.Before||!Layer->IsVisible())Layer->NotifyMeshUpdated();
            else Layer->FastNotifyPositionsUpdated(false,true,true);
        }
        if(Layer->IsVisible()!=Show)Layer->SetVisibility(Show);
        // A completed volley should not burden every subsequent, much smaller effect.
        if(!Show&&Batch.Before>512)
        {
            Batch.Mesh.Clear();
            Layer->NotifyMeshUpdated();
        }
    };
    Publish(Glow,B.Light);Publish(Ink,B.Shade);
}
