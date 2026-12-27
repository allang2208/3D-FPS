// Authored emissions follow the score, independently of display cadence. Only
// already-emitted soot/sparks survive an interrupt, never the attack indicators.
void ADarkHighPriestBoss::ShedEmbers(float Time)
{
    using namespace Choir;
    using namespace ChoirPaint;
    FChoirDrift& Air=*DriftFX;
    const M Move=Rite.Move;
    const double Beat=Note(Move).Release/60.;
    const V Forward=Dir(Rite.Yaw);
    const int32 Frame=FMath::FloorToInt(Time*60.+.0001);
    if(Air.Start!=Rite.Started||Air.Serial!=Rite.Serial)
    {
        Air.Serial=Rite.Serial;Air.Start=Rite.Started;Air.Cursor=-1;
    }
    // Bounded backfill for late replicas and long frames. Never restart a particle
    // after a minor negative clock correction.
    for(int32 I=FMath::Max(Air.Cursor+1,Frame-69);I<=Frame;++I)
    {
        const double S=I/60.,Age=FMath::Max(0.,Time-S),L=S-Beat;
        const int32 Key=I*127+int32(Air.Serial)*701;
        auto Stream=[&](V Point,V Velocity,C Hue,int32 K,double Size,double Strength,bool Fog)
        {
            const V D=Unit(Seed(K+53)*2*PI);
            const V Scatter=D*(31.+102*Seed(K+7))+Z*(153*Seed(K+25)-45.);
            Air.Emit(Point+D*Size*(.05+.18*Seed(K+91)),Velocity+Scatter*(Fog?.39:1.),Hue,Age,K,
                Fog?Size*(.8+.71*Seed(K+5)):.72+1.04*Seed(K+8),Strength,Fog);
        };
        auto Hand=[&](int32 Id,double F,C Hue)
        {
            if(F<.01)return;
            const int32 K=Key+Id*73;
            const V P=Emitter(S,Id);
            const V Velocity=(P-Emitter(FMath::Max(0.,S-1./60.),Id))*60.;
            const V Carried=Velocity.GetClampedToMaxSize(880.)*.37+Forward*34.;
            Stream(P,Carried,Hue,K,23.,F,false);
            // Fast fingertips leave overlapping deposits along the swept path instead
            // of a string of disconnected billboards at the top of a downward cut.
            if(Melee(Move))
            {
                const double Offset=Seed(K+2)/60.;
                Stream(Emitter(FMath::Max(0.,S-Offset),Id),Carried*.43+Z*19,Hue,K+11,32.,F*.35,true);
            }
            else if(I%2==0)Stream(P,Carried*.45+Z*24,Hue,K+11,31.,F*.49,true);
            if(Melee(Move))Stream(P,Carried*.83+Z*54,Bone,K+29,26.,F*.8,false);
        };
        if(Melee(Move))Hand(Move==M::Rake?1:0,Life(L,-.39f,.32f,.19f),Move==M::Rake?Blood:Amber);
        if(Move==M::Threads||Move==M::Eclipse)
        {
            const double F=Life(L,-1.18f,Move==M::Eclipse?1.54f:.32f,.39f);
            Hand(0,F*.83,Amber);Hand(1,F*.83,Blood);
        }
        if(Move==M::Needle)
        {
            Hand(0,Life(L,-.81f,.17f,.17f),Blood);
            const double Duration=Rite.Stopped>=0?Rite.Stopped-Beat:BoltRange/BoltSpeed;
            if(L>=0.&&L<Duration&&Rite.bLocked)
            {
                const V D=(Rite.BoltEnd-Rite.BoltSource).GetSafeNormal();
                const V P=V(Rite.BoltSource)+D*(BoltSpeed*L);
                const V Back=P-D*FMath::Min(26.*Seed(Key+22),BoltSpeed*L);
                Stream(Back,D*111+Z*17,Blood,Key+10,32,.39,true);
                for(int J=0;J<3;++J)Stream(P-D*(J*8.),D*185,J?Blood:Amber,Key+13+J,18,.77,false);
            }
        }
        if(Move==M::Chorus||Move==M::Eclipse)
        {
            const double WaveAge=S-(Move==M::Chorus?Beat:LastWave);
            if(Move==M::Chorus)Hand(2,Life(L,-.83f,.24f,.27f),Blood);
            if(WaveAge>=0. && WaveAge<WaveRange/WaveSpeed && Rite.bLocked)
            {
                const double Radius=WaveAge*WaveSpeed;
                for(int J=0;J<5;++J)
                {
                    const V N=Unit(I*2.39996+J*PI*.4);
                    const V P=V(Rite.Origin)-Z*152.+N*Radius;
                    const V V0=N*(95+138*Seed(Key+J))+Z*(69+89*Seed(Key+15+J));
                    Stream(P,V0,J?Blood:Amber,Key+J,57.,.87,false);
                    if(J<2)Stream(P,V0*.51,Blood,Key+30+J,69.,.41,true);
                }
            }
        }
        if(Move==M::Thorns&&Rite.bLocked)
        {
            for(int32 J=0;J<3;++J)
            {
                const double Offset=L-22.*J/60.;
                const double F=Life(Offset,-.12f,.64f,.14f);
                if(F<.01)continue;
                const V D=Unit(Key+J),P=Spike(J)+D*(12.+70*Seed(Key+J))+Z*8.;
                Stream(P,D*74.+Z*(149.+193.*Seed(Key+47)),Gold,Key+J,35.,F,false);
                if(I%3==0)Stream(P,D*38+Z*108.,Amber,Key+J+39,56.,F*.7,true);
            }
        }
    }
    Air.Cursor=FMath::Max(Air.Cursor,Frame);
}
