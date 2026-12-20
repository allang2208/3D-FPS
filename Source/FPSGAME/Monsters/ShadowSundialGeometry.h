#pragma once
#include <cmath>
#include <cstdint>
#include <initializer_list>

// Positions are in metres about the spire, Y left. The client and the authoring
// renderer share these surfaces, density profiles, phase and deterministic seeds.
namespace ShadowDial
{
constexpr double Pi=3.141592653589793, Rad=Pi/180., Inner=2.7, Outer=9.7;
constexpr double Release=84./60., Sweep=1.10, End=Release+Sweep;
inline double Clamp01(double V){return V<0?0:V>1?1:V;}
inline double Ease(double T,double A,double B){double X=Clamp01((T-A)/(B-A));return X*X*(3.-2.*X);}
inline double Progress(double T){double X=Clamp01((T-Release)/Sweep);return X*(.82+.18*X);}
inline double Hash(int I){std::uint32_t X=std::uint32_t(I)*747796405u+2891336453u;X=((X>>((X>>28)+4))^X)*277803737u;return double((X>>22)^X)/4294967296.;}
inline double Fract(double A){return A-std::floor(A);}
inline double Sq(double A){return A*A;}
struct V
{
    double x,y,z;
    V operator+(V B)const{return{x+B.x,y+B.y,z+B.z};}
    V operator-(V B)const{return{x-B.x,y-B.y,z-B.z};}
    V operator*(double K)const{return{x*K,y*K,z*K};}
};
inline V Cross(V A,V B){return{A.y*B.z-A.z*B.y,A.z*B.x-A.x*B.z,A.x*B.y-A.y*B.x};}
inline double Length(V A){return std::sqrt(A.x*A.x+A.y*A.y+A.z*A.z+1.e-20);}
inline V Unit(V A){return A*(1./Length(A));}
inline V Lerp(V A,V B,double T){return A+(B-A)*T;}
inline V Polar(double A,double R,double Z){return{R*std::cos(A),R*std::sin(A),Z};}
struct C{double r,g,b,a;};
struct Pose{V tip[3],jewel,pivot,face,eye;double time,yaw;bool proxy;};
constexpr V Up{0,0,1};
inline C Honey(double A){return{1.,.412,.096,Clamp01(A)};}
inline C Ivory(double A){return{1.,.77,.42,Clamp01(A)};}
inline C Brass(double A){return{.79,.262,.056,Clamp01(A)};}
inline C Glass(double A){return{.095,.75,.63,Clamp01(A)};}
inline C Ink(double A){return{.009,.012,.018,Clamp01(A)};}
inline C Fade(C X,double A){X.a*=Clamp01(A);return X;}
enum Profile : int {Flat,Silk,Haze,Blade,Bloom,Mist,Ember,Taper,Smoke0,Smoke1,Smoke2,Smoke3,Chip0,Chip1,Chip2,Veil};
inline float Atlas(int Tile,bool High)
{
    constexpr float Margin=8.5f/384.f;
    return (float(Tile)+(High?1.f-Margin:Margin))*.25f;
}
template<class Sink>
struct Painter
{
    Sink& S;
    const Pose& P;
    void Quad(bool Absorb,V A,V B,V D,V E,C CA,C CB,C CD,C CE,int ProfileId=Flat)
    {
        S.Quad(Absorb,A,B,D,E,CA,CB,CD,CE,ProfileId);
    }
    // UV.x runs across the strand. Every width is the soft outside radius.
    void Stroke(V A,V B,double W,C Tint,int Id=Silk,bool Floor=false,double Tail=1.)
    {
        if(Tint.a<.001||W<.00002||Length(B-A)<.00002)return;
        const V U=Unit(Cross(B-A,Floor?Up:P.eye-Lerp(A,B,.5)))*W;
        Quad(false,A-U,A+U,B+U*Tail,B-U*Tail,Tint,Tint,Tint,Tint,Id);
    }
    void Cloud(V A,double W,double H,double Angle,C Tint,int Id,bool Absorb=false)
    {
        if(Tint.a<.001||W<.00002)return;
        const V N=Unit(P.eye-A),U0=Unit(Cross(N,Up)),V0=Cross(U0,N);
        const V U=(U0*std::cos(Angle)+V0*std::sin(Angle))*W;
        const V Y=(V0*std::cos(Angle)-U0*std::sin(Angle))*H;
        Quad(Absorb,A-U-Y,A+U-Y,A+U+Y,A-U+Y,Tint,Tint,Tint,Tint,Id);
    }
    void Bead(V A,double R,double Alpha,double Rot=0.)
    {
        Cloud(A,R*2.9,R*2.9,Rot,Brass(.134*Alpha),Mist);
        Cloud(A,R,R*.86,Rot,Ivory(Alpha),Bloom);
    }
    // Same centre, start bearing, radii and clock as server contact. The whole
    // sector rises together, then recedes at the edge of the passing blade.
    void Forewarn(double T,double First,double Last,double Head)
    {
        if(T<=.08 || T>=End || Head>=Last)return;
        constexpr double Z=.039;
        const double Rise=Ease(T,.08,.30);
        const double Focus=Ease(T,.35,1.31);
        const double Pulse=std::exp(-Sq((T-1.27)/.095));
        const double Gain=Rise*(.76+.24*Focus+.22*Pulse);
        const double Span=Last-First;
        const bool Distant=Length(P.eye)>23.5;
        const int Count=Distant?28:56;
        // Fade the last few centimetres *inside* the two range limits. Projected
        // light is additive so paving and the original copper ring remain visible.
        const double Bands[]={Inner,Inner+.16,Inner+1.12,5.95,Outer-1.03,Outer-.17,Outer};
        for(int I=0;I<Count;++I)
        {
            const double A0=First+Span*I/Count,B=First+Span*(I+1)/Count;
            if(B<=Head)continue;
            const double A=A0<Head?Head:A0;
            const V RayA=Polar(A,1,0),RayB=Polar(B,1,0),Lift=Up*Z;
            const auto Flow=[&](double Angle)
            {
                return std::exp(-90.*Sq(Fract((Angle-First)/Span-.80*T+.5)-.5));
            };
            const double HotA=Flow(A),HotB=Flow(B);
            const auto Wash=[&](double Angle,double R,double Hot)
            {
                const double Feather=(R==Inner||R==Outer)?.33:1.;
                const double Ripple=.95+.055*std::sin(12.*Angle+1.67*R-3.6*T)+.052*std::sin(21.*Angle-2.81*R+1.73*T);
                return Honey(Gain*Feather*Ripple*(.043+.012*Hot+.008*Focus));
            };
            C CA=Wash(A,Inner,HotA),CB=Wash(B,Inner,HotB);
            for(int J=0;J<6;++J)
            {
                const double R=Bands[J],OuterR=Bands[J+1];
                const C CD=Wash(B,OuterR,HotB),CE=Wash(A,OuterR,HotA);
                Quad(false,RayA*R+Lift,RayB*R+Lift,RayB*OuterR+Lift,RayA*OuterR+Lift,CA,CB,CD,CE);
                CA=CE;CB=CD;
            }
            for(double R : {Inner,Outer,4.02})
            {
                const double Power=Gain*(R==4.02?.17:.61)*(.86+.12*Hash(17*I)+.85*HotA);
                const V Q=RayA*R+Up*(Z+.009),Next=RayB*R+Up*(Z+.009);
                Stroke(Q,Next,.027,Honey(Power),Silk,true);
                Stroke(Q,Next,.094,Brass(.14*Power),Haze,true);
                if(R==4.02&&I%4==0)
                    Stroke(Polar(A,R+.03,Z),Polar(A,R+.11,Z),.012,Ivory(Gain*(.12+.73*HotA)),Taper,true);
            }
        }
        Stroke(Polar(Last,Inner,Z),Polar(Last,Outer,Z),.032,Honey(Gain*.49),Silk,true);
        if(T<Release)
        {
            Stroke(Polar(First,Inner,Z),Polar(First,Outer,Z),.042,Honey(Gain*.86),Silk,true);
            for(int J=0;J<34;J++)
            {
                const double U=Fract(T*.80+Hash(93+J)),R=4.04+.23*Hash(137+J),A=First+Span*U;
                const double H=.051+.067*U*Hash(311+J);
                Stroke(Polar(A-.032*U,R,H),Polar(A,R,H),.009,Ivory(.86*Gain*std::sin(U*Pi)),Ember);
            }
        }
        // Stratify by surface area. Per-speck lifetime, buoyancy and drift
        // are deterministic, so joining clients reconstruct the current field.
        const double MinR=Inner+.13,MaxR=Outer-.13;
        const int Motes=Distant?80:208;
        for(int I=0;I<Motes;++I)
        {
            const double U=Fract((I+.5)*.61803398875+.035*Hash(I*7+63));
            const double Seed=Hash(19*I+57),Life=.67+.64*Hash(31*I+502);
            const double Age=Fract((T-.08)/Life+Hash(43*I+977));
            const double Drift=Age*std::sin(Seed*2.*Pi+3.9*Age);
            const double R=std::sqrt(Sq(MinR)+(Sq(MaxR)-Sq(MinR))*Hash(37*I+179))+.082*Drift;
            const double Angle=First+Span*(.018+.964*U)+.014*Drift;
            if(Angle<=Head)continue;
            const double Height=.055+(.26+.83*Seed)*Age*(.57+.43*Age);
            const double LifeAlpha=Ease(Age,0.,.13)*(1.-Ease(Age,.53,1.));
            const double Alpha=LifeAlpha*Gain*Ease((Angle-Head)*R,0.,.25);
            const V Q=Polar(Angle,R,Height);
            const double Size=(.013+.021*Hash(I*17+427))*(Distant?1.5:1.);
            const double Tail=Height-.014-(.011+.043*Seed)*Age;
            Stroke(Polar(Angle-.001*Drift,R,Tail),Q,Size*.38,Honey(.72*Alpha),Ember);
            Cloud(Q,Size,Size*1.28,Drift,Ivory(.89*Alpha),Bloom);
            if(I%3==0)Cloud(Q,Size*2.2,Size*2.4,Drift,Honey(.09*Alpha),Mist);
        }
    }
    void Draw()
    {
        const double T=P.time;
        if(T<0||T>3.10)return;
        const double Start=P.yaw,Stop=Start+.5*Pi,Head=Start+.5*Pi*Progress(T);
        const double Pull=Ease(T,.13,.72)*(1.-Ease(T,2.28,2.83));
        const double Hit=std::exp(-Sq((T-Release)/.085));
        const double Warn=Ease(T,.32,.81)*(1.-Ease(T,2.39,2.57));
        const double Cut=Ease(T,1.39,1.41)*(1.-Ease(T,2.50,2.61));
        const double FadeOut=1.-Ease(T,2.50,2.94);
        const V F=P.face,Side=Unit(Cross(Up,F)),Y{0,1,0};
        const V EndPts[3]={{-.025,-1.66,4.56},{0,0,6.405},{-.025,1.66,4.56}};
        const double Far=Ease(Length(P.eye-P.tip[1]),1.30,6.75);
        const double Thin=.31+.69*Far;
        const double Glint=.18+.82*Far;
        // The field proxy is a tapered smoky obelisk, not an emissive wireframe.
        if(P.proxy)
        {
            for(int I=0;I<8;I++)
            {
                const double A=Pi*.25*I;
                V L=Polar(A,.60,.024),B=Polar(A,.198,5.82);
                V R=Polar(A+Pi*.25,.60,.024),D=Polar(A+Pi*.25,.198,5.82);
                Quad(true,L,R,D,B,Ink(Pull*.35),Ink(Pull*.35),Ink(Pull*.61),Ink(Pull*.61));
                Stroke(L,B,.016,Brass(.24*Pull));Stroke(B,EndPts[1],.012,Honey(.5*Pull));
            }
        }
        // Three migrating specular waves travel on double-spun gold strands.
        // The return runs from the far attachment to the hand, not in a loop around it.
        for(int I=0;I<3;I++)
        {
            const V A=P.tip[I],B=EndPts[I],Direction=Unit(B-A);
            const V N=Unit(Cross(Direction,Up)),Bin=Cross(Direction,N);
            const double Seed=Hash(32+I),Begin=.105+.072*I;
            const double Reach=Ease(T,Begin,Begin+.54),Taut=Ease(T,.38,1.375);
            const double Power=Ease(T,Begin-.048,Begin+.105)*(1.-Ease(T,2.28+.052*I,2.81+.025*I));
            const double Return=Ease(T,2.36+.033*I,2.82+.04*I);
            if(Power<.001)continue;
            auto Strand=[&](double U)
            {
                const double D=std::sin(Pi*U),Phase=18.*U-11.*T+Seed*6.;
                const double Sag=(.28+.22*Seed)*(1.-Taut)+.038+.54*Return;
                const double Kick=(.016+.08*Hit)*std::sin(Phase)+.008*std::sin(2.51*Phase);
                return Lerp(A,B,U)+(Up*(-Sag+Kick)+N*(.068*(I-1)+.062*std::sin(Phase*.43)*(.38+Return)))*D;
            };
            const double DrawTo=Reach*(1.-Return);
            Bead(A,(.015+.011*Hit)*(.6+.4*Glint),Power);
            Cloud(A,.026+.012*Hit,.024+.014*Hit,0,Honey(.085*Power),Mist);
            V Last=A,Twin=A;
            for(int J=1;J<=44;++J)
            {
                const double U=J/44.*DrawTo;
                const V Next=Strand(U);
                const double Twist=U*40.-5.4*T+I*3.81;
                const V Wisp=Next+(N*std::sin(Twist)+Bin*std::cos(Twist))*(.004+.006*(1.-Taut)+.009*Hit)*std::sin(Pi*U);
                const double Width=.00235+.0065*Ease(Length(P.eye-Next),1.4,7.5)+.0009*I;
                const double Phase=Fract(.5+U-1.32*T+.26*I)-.5;
                const double Wave=std::exp(-177.*Phase*Phase);
                const double Grain=.84+.08*std::sin(7.*Twist)+.08*std::cos(51.*U+T);
                Stroke(Last,Next,Width*3.8,Honey(.055*Power*(.46+Wave+Hit)),Haze);
                Stroke(Last,Next,Width*(1.+.35*Hit),Honey(Power*Grain*(.60+.39*Wave+.22*Hit)));
                Stroke(Twin,Wisp,Width*.52,Ivory(Power*(.22+.64*Wave+.13*Hit)));
                Last=Next;Twin=Wisp;
            }
            Bead(Last,(.026+.084*Reach+.115*Hit)*(.52+.48*Far),Power);
            for(int K=0;K<32;K++)
            {
                const int Id=I*47+K;
                const double U=Fract(Hash(Id+17)+T*(.34+.34*Hash(Id+353)));
                if(U>=DrawTo)continue;
                const double Fire=Hash(10*Id+9),A0=6.28*Hash(Id*71);
                const double Dust=.004+Sq(Hash(Id*31+6))*(.04+.12*Hit+.11*Return);
                const V Q=Strand(U)+(N*std::sin(A0+4*T)+Bin*std::cos(A0+4*T))*Dust;
                const double Kinetic=Power*(.36+.56*Sq(std::sin(7*T+A0)))*std::sin(Pi*U);
                Stroke(Q,Q+Direction*(.009+.051*Fire),(.0012+.005*Fire)*(.5+Thin),Ivory(Kinetic),Ember);
                if(K%4==0)Bead(Q,(.011+.016*Fire)*(.55+Glint),Kinetic);
            }
        }
        // Light is trapped in the swinging glass. The gold setting glints as the
        // pendulum tilts; there is no floating dial or reticle over the costume.
        const double Signal=Ease(T,.12,.71)*(1.-Ease(T,1.61,2.28));
        const double Crest=std::exp(-Sq((T-1.21)/.125));
        const V Axis=Unit(P.jewel-P.pivot);
        const V Across=Unit(Cross(F,Axis));
        const V Jewel=P.jewel+F*.038;
        const V Crown=Jewel-Axis*.067;
        const V Tip=Jewel+Axis*.082;
        const double FaceRange=Ease(Length(P.eye-Jewel),1.15,5.4);
        const double Bias=.52+.48*FaceRange;
        Cloud(Jewel,.082*Bias,.121*Bias,.02,Glass(Signal*(.063+.095*Hit+.040*Crest)),Mist);
        Cloud(Crown,.041,.048,.24,Glass(Signal*(.34+.16*Crest)),Bloom);
        Stroke(P.pivot+F*.027,Crown,.0021,Brass(.46*Signal));
        for(int I=-1;I<=1;I++)
        {
            const V Ridge=Crown+Across*(.023*I);
            Stroke(Ridge,Tip,(.0017+.0013*Bias)*(I==0?.65:1.),Glass(Signal*(.24+.47*Hit+.15*Crest)),Silk,false,.22);
            if(I!=0)Stroke(Ridge,Ridge+Across*(-I*.022),.0014,Ivory(Signal*.38));
        }
        const V GlintAt=Lerp(Crown,Tip,Ease(T,.37,1.36));
        Cloud(GlintAt,.028*Bias,.031*Bias,0,Glass(Signal*.88),Bloom);
        Bead(Tip,(.017+.045*Hit)*Bias,Signal*(.5+.36*Crest+.18*Hit));
        for(int I=0;I<13;I++)
        {
            const double Age=Fract(.87*T+Hash(I+92)),J=Hash(I*27);
            const V Q=Tip+Across*((J-.5)*(.018+.088*Age))+Up*(-.128*Age*Age)+F*(.048*Age);
            Cloud(Q,.006*Bias,.012*Bias,0,Glass(.79*Signal*std::sin(Age*Pi)),Bloom);
        }
        // The old bronze halo catches discontinuous reflections instead of a new ring.
        const V O{0,0,4.505};
        for(int J=0;J<2;J++)for(int I=0;I<46;I++)
        {
            const double A=J*Pi+.14+.0594*I,Light=Ease(T,.41+I*.016,.59+I*.016)*Warn;
            const V A0=O+Y*(1.671*std::cos(A))+Up*(1.671*std::sin(A));
            const V B0=O+Y*(1.671*std::cos(A+.0595))+Up*(1.671*std::sin(A+.0595));
            Stroke(A0,B0,.018,Honey(Light*(.12+.27*Hash(I+109*J)+.54*Hit)));
        }
        Cloud({-.182,0,2.54},.35,.81,0,Glass(.135*Signal),Bloom);
        if(T>.92&&T<1.72)
        {
            const double Travel=Ease(T,.95,1.40),Charge=Ease(T,.92,1.22)*(1.-Ease(T,1.4,1.72));
            for(int J=0;J<3;J++)
            {
                V Last=EndPts[1];
                for(int K=1;K<=32;K++)
                {
                    const double X=Travel*K/32.;
                    V B=Polar(Start+J*(2*Pi/3.)+3.7*(1-X)+.023*std::sin(43.*X),.08+1.25*X+.46*X*X,6.405-6.34*X);
                    Stroke(Last,B,.013,Honey(Charge*(.16+.52*Sq(X))));Last=B;
                }
                Bead(Last,.10+.12*Hit,Charge);
            }
        }
        Forewarn(T,Start,Stop,Head);

        // Contact shadow, penumbra and airborne sediment are separate. Only the front hits.
        if(T>=Release&&T<2.94)
        {
            const double Reach=Ease(T,Release,Release+.32);
            for(int I=0;I<42;I++)
            {
                V PA{},PB{};C Prev{};
                for(int J=0;J<=8;J++)
                {
                    const double W=J/8.;
                    const auto At=[&](int K)
                    {
                        const double U=K/42.;
                        const double Ripple=.032*std::sin(30*U-6*T)+.018*std::sin(86*U+8*T);
                        return Polar(Head-W*(.145+.378*U+W*Ripple)*Reach,Inner+(Outer-Inner)*U,.018+.015*W*(1.-W));
                    };
                    V A=At(I),B=At(I+1);
                    C Tint=Ink(.908*FadeOut*(1.-Ease(W,.28,1.)));
                    if(J)Quad(true,PA,PB,B,A,Prev,Prev,Tint,Tint);
                    PA=A;PB=B;Prev=Tint;
                }
            }
            // Ragged, wind sheared curls of dust that stay low behind the blade.
            for(int I=0;I<71;I++)
            {
                const double U=Hash(I+508),R=Inner+U*(Outer-Inner);
                const double Stride=Fract((T-Release)*1.42+Hash(I+599));
                const double H=.07+.39*Hash(330+I)+.22*U;
                const double Drift=(.01+Stride*(.12+.22*U))*Reach;
                const V Center=Polar(Head-Drift,R+.3*Stride,H*(.32+Stride));
                const double Force=FadeOut*Reach*std::sin(Pi*Stride);
                Cloud(Center,.25+H*.95,H*(.84+Stride),1.22*Hash(76+I)-.52+.49*Stride,Ink(Force*.43),Smoke0+I%4,true);
            }
        }
        if(Cut>.0001)
        {
            const V Flow=Polar(Head+Pi*.5,1,0);
            for(int I=0;I<68;I++)
            {
                const auto Edge=[&](int K,double Z0){
                    const double U=K/68.;return Polar(Head,Inner+(Outer-Inner)*U,Z0);};
                const V A=Edge(I,.054),B=Edge(I+1,.054);
                const double Grain=.77+.19*std::sin(.43*I-14*T)+.04*std::sin(2.34*I+13*T);
                Stroke(A,B,.245,Brass(.21*Cut*Grain),Haze,true);
                Stroke(A,B,.100,Honey(.93*Cut*Grain),Blade,true);
                Stroke(A+Up*.012,B+Up*.012,.024,Ivory(.86*Cut*Grain),Silk,true);
                const double H=.14+.31*Hash(9*I+7)+.24*std::sin((I+.5)/68.*Pi);
                const V Peak=Up*H-Flow*(.29*H);
                Quad(true,A,B,B+Peak,A+Peak,Ink(.88*Cut),Ink(.88*Cut),Ink(.02*Cut),Ink(.02*Cut));
            }
            for(int I=0;I<48;I++)
            {
                const double R=Inner+.17+6.65*Hash(1023+I);
                const double Swirl=Fract(Hash(I+643)+T*.79);
                const double H=.085+.29*Hash(I*47);
                const V Anchor=Polar(Head,R,.067)-Flow*Swirl*.33+Up*Swirl*H;
                Cloud(Anchor,.20+.244*Swirl,H,.7*Hash(I*35)+T*1.6,Honey(.118*Cut*std::sin(Swirl*Pi)),Smoke0+I%4);
            }
        }
        // Loose chips, sparks and hot grit use short, independent ballistic paths.
        for(int I=0;I<310;I++)
        {
            const double Born=I<60?Release:Release+Sweep*Hash(I*41+46),Age=T-Born;
            const double Lifetime=.16+.48*Hash(I*59+14);
            if(Age<0||Age>=Lifetime)continue;
            const double U=Age/Lifetime,Angle=Start+.5*Pi*Progress(Born);
            const double R=Inner+(Outer-Inner)*Hash(I*11+456),Power=Hash(19*I);
            const V Velocity=Polar(Angle+Pi*.5+2.*(Hash(17*I+1)-.5),.29+3.6*Hash(I*3+149),.55+4.15*Power);
            const V Q=Polar(Angle,R,.076)+Velocity*Age-Up*(4.905*Age*Age);
            if(Q.z<.02)continue;
            const double Opacity=(1.-U*U)*FadeOut;
            if(I%5==1)
            {
                const double K=.008+.04*Hash(I+394);
                Cloud(Q,K*1.44,K*(.4+.58*std::abs(std::sin(24*Age))),27*Age+I,Ink(.94*Opacity),Chip0+I%3,true);
            }
            else
            {
                const V Tail=Q-(Velocity-Up*(9.81*Age))*(.007+.02*Hash(I+28));
                Stroke(Tail,Q,.004+.0085*Power,Honey(Opacity*(.4+.5*Power)),Ember);
                if(I%3==0)Bead(Q,.018+.016*Power,.65*Opacity);
            }
        }
        // Local release flash. No diagrammatic burst or hard star silhouettes.
        if(T>=1.32&&T<1.96)
        {
            const double D=T-Release;
            Cloud(EndPts[1],.9,.82,0,Honey(.56*Hit),Mist);
            Cloud(EndPts[1],.42,.42,0,Ivory(.93*Hit),Bloom);
            for(int K=0;K<56&&D>0.;K++)
            {
                const double X=Hash(7*K+83),Life=.24+.30*Hash(5*K+582);
                if(D>Life)continue;
                const V W=Polar(2*Pi*Hash(K+918),1.2+5.2*X,4.*Hash(51*K+71)-2.);
                const V Q=EndPts[1]+W*D-Up*(4.905*D*D);
                Stroke(Q-(W-Up*9.81*D)*.024,Q,.011,Honey(.86*(1.-D/Life)),Ember);
            }
        }
    }
};
}
