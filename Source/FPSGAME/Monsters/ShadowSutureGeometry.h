#pragma once
#include "ShadowSundialGeometry.h"

// In the caster floor frame. Motion, camera and target samples are external.
// No simulated particles to catch up after relevancy changes or a lost update.
namespace ShadowDial
{
constexpr double StitchLock=.75, PinTime=1.40, Cinch=2.20, PullTime=2.50, PullDuration=.24;
// Metres. The server contact test and the visible centreline of the rim use the same radius.
constexpr double EyeRadius=1.625;
enum class Stitch : unsigned char { Aim, Caught, Miss, Severed, Pulled };
struct Binding
{
    V Mark,Foot;
    Stitch Step;
    double Change;
};
inline V Knot(const Pose& P){return P.pivot+P.face*.068-Up*.035;}
inline V Grip(const Pose& P){return Lerp(P.tip[0],P.tip[1],.5);}

template<class Sink> void DrawSuture(Painter<Sink> B,const Binding& Bind)
{
    using std::cos;using std::sin;using std::exp;
    const auto& P=B.P;
    const double T=P.time;
    if(T<.07||T>3.18)return;
    const bool Miss=Bind.Step==Stitch::Miss, Cut=Bind.Step==Stitch::Severed;
    const bool Hit=Bind.Step==Stitch::Caught||Cut||Bind.Step==Stitch::Pulled;
    if(Miss&&Bind.Change<PinTime-.001)return;
    const double Stop=(Cut||Miss)?Bind.Change:PullTime;
    const double Snap=Ease(T,Stop,Stop+.23), FadeOut=1.-Ease(T,Stop+.07,Stop+.46);
    const double Draw=Ease(T,.10,.58)*FadeOut, Ready=Ease(T,.25,.59);
    const double Lock=Ease(T,.66,StitchLock), Warn=Ready*(1.-Ease(T,1.37,1.54));
    const double Flash=exp(-Sq((T-PinTime)/.043)), Tug=Cut||Miss?0.:exp(-Sq((T-PullTime)/.074));
    const double Taut=Ease(T,Cinch-.10,PullTime-.08), Pin=Ease(T,PinTime-.16,PinTime);
    const V Palm=Grip(P), Loop=Knot(P), Face=P.face, Across=Unit(Cross(Up,Face));
    const V Stone=Bind.Mark+Up*.038;
    const bool Far=Length(P.eye-Loop)>16.;
    const double Scale=1.+.82*Ease(Length(P.eye-Palm),2.8,12.);
    auto Strand=[&](V A,V Z,double R,double Alpha,double Glint)
    {
        if(Alpha<.002)return;
        B.Stroke(A,Z,R*3.8,Brass(.074*Alpha),Haze);
        B.Stroke(A,Z,R,Honey(.85*Alpha));
        B.Stroke(A,Z,R*.42,Ivory(Alpha*(.34+.66*Glint)));
    };
    // Slip loop over the two pads, then let the bight fall away from the open hand.
    const double Slip=Ease(T,1.18,1.40)*(1.-Ease(T,1.78,2.19));
    const V Lead=Lerp(Palm,P.tip[0],Slip);
    const double Twist=T*8.4+.9*sin(5.6*T);
    for(int J=0;J<2;++J)
    {
        const V Pad=P.tip[J], Axis=Unit(Pad-P.tip[2]);
        const V X=Unit(Cross(Axis,Up)),Y=Cross(X,Axis);
        const auto Turn=[&](double F)
        {
            const double A=F*2.45*Pi+Twist*.53+Pi*J;
            return Pad+(X*cos(A)+Y*sin(A))*(.0105+F*.004)+Axis*(.008-F*.015);
        };
        V Last=Lead;
        for(int I=0;I<=19;++I)
        {
            const V Q=Turn(I/19.);
            Strand(Last,Q,.00255*Scale,Draw*(1.-.79*Slip)*(.96-.027*I),.5+.5*sin(.46*I+Twist));
            Last=Q;
        }
    }
    B.Bead(Lead,.0155*Scale,Draw*(.75+.22*cos(Twist)+Flash+Tug));
    // A single loose thread between the right hand and the pendant.
    auto Control=[&](double U)
    {
        const double S=sin(Pi*U),A=6.*U-T*7.8;
        return Lerp(Lead,Loop,U)+(Face*(.078+.029*sin(A))+Across*(.022*cos(A))
            -Up*((.136+.056*sin(3.5*T+U*3.))*(1.-Taut)+.035))*S;
    };
    const double Winding=Ease(T,.12,.66);
    for(int I=0;I<36;++I)
    {
        const double U=I/36.,F=U*Winding;
        const double H=exp(-Sq((F-Fract(1.43*T))/.086));
        Strand(Control(F),Control((I+1)*Winding/36.),.0063*Scale,Draw*(.66+.33*H),H);
    }
    for(int I=0;I<(Far?5:25);++I)
    {
        const double U=Fract(Hash(I+1)+T*.76),A=I*2.4+T*4.;
        const V Q=Control(U*Winding)+(Across*cos(A)+Up*sin(A))*(.002+.016*Hash(I+74));
        B.Cloud(Q,.002+Hash(I+52)*.005,.003,A,Ivory(Draw*sin(U*Pi)*.83),Chip0+I%3);
    }

    // Woven eye. The outer rim stays at the actual hit radius, only loose ends contract.
    if(Warn>.002)
    {
        const double Pulse=exp(-Sq((T-StitchLock)/.079));
        for(int I=0;I<96;++I)
        {
            const double A=2*Pi*I/96.,D=2*Pi*(I+1)/96.;
            const double K=Warn*(.35+.33*Lock+.27*Pulse+.13*sin(7*A+3.*T));
            V L=Stone+Polar(A,EyeRadius,.005),R=Stone+Polar(D,EyeRadius,.005);
            B.Stroke(L,R,.014,Honey(K),Silk,true);
            B.Stroke(L,R,.060,Brass(K*.39),Haze,true);
            C OuterTint=Honey(.031*K),Core=Brass(.055*Warn);
            B.Quad(false,L,R,Stone+Polar(D,.055,.005),Stone+Polar(A,.055,.005),OuterTint,OuterTint,Core,Core);
            if(I%4==0)
            {
                const double U=Fract(Hash(I)+T*.86);
                const double Radius=EyeRadius*(.026+.938*(1.-U));
                auto Wick=[&](double X){return Stone+Polar(A+(X/EyeRadius)*.494*(1.-Lock),X,.008);};
                B.Stroke(Wick(Radius),Wick(Radius+.146*EyeRadius*sin(U*Pi)),.013,Ivory(.7*Warn*sin(U*Pi)),Silk,true,.08);
                B.Bead(Wick(Radius),.021,Warn*sin(U*Pi));
            }
        }
    }
    // A slit in the cast shadow, with torn penumbra and a narrow metallic lip.
    const double Dark=Ready*(1.-Ease(T,Stop+.03,Stop+.43));
    const V Centre=Stone+Face*(.42*Ease(T,2.42,2.56)*(Cut||Miss?0.:1.));
    // The damp-edged slit sits over the projected light but below the gilt lip.
    for(int I=0;I<44;++I)
    {
        auto Rag=[&](int Id,double R)
        {
            const double A=2.*Pi*Id/44.;
            return Centre+Up*.007+(Across*(.44*cos(A))+Face*((.84+.25*Pin)*sin(A)))*(R*(.96+.16*Hash(Id%44)));
        };
        const C Deep=Ink(Dark*.98),Edge=Ink(Dark*.0);
        B.Quad(true,Rag(I,.05),Rag(I+1,.05),Rag(I+1,1.),Rag(I,1.),Deep,Deep,Edge,Edge);
        B.Quad(true,Centre+Up*.007,Rag(I,.05),Rag(I+1,.05),Centre+Up*.007,Deep,Deep,Deep,Deep);
    }
    for(int J=-1;J<=1;J+=2)
    {
        V Prev=Stone-Face*.47;
        for(int I=1;I<=24;++I)
        {
            const double U=I/24.;
            const V Q=Stone+Face*((U-.5)*.94)+Across*(J*(.027+.083*Pin)*sin(U*Pi))+Up*.014;
            B.Stroke(Prev,Q,.009,Honey(.68*Warn+.30*Flash),Silk,true);
            Prev=Q;
        }
    }
    // Pool at the victim's feet. Fan out along the seam, then drag the torn
    // shadow ahead of the ankles for the first frames of the reel.
    if(Hit&&T<Stop+.48)
    {
        const double Bleed=Ease(T,PinTime,PinTime+.14)*Dark;
        const V Foot=Bind.Foot+Up*.048;
        const V Split=Centre+Up*.012;
        const V SlipDir=Unit(Loop-Foot);
        const V Forward=Unit(V{SlipDir.x,SlipDir.y,0});
        const V PullShadow=Forward*(.64*Ease(T,2.40,2.54)*(!Cut?1.:0.));
        const V Normal=Unit(Cross(Up,Forward));
        const V Rest=Lerp(Split,Foot+PullShadow,Ease(T,Stop,Stop+.14));
        for(int I=0;I<18;++I)
        {
            const double U=I/17.,S=Hash(791+I);
            const V Mid=Lerp(Foot+PullShadow,Rest,U)+Normal*((S-.5)*.16);
            const V X=Normal*(.23+S*.17),Y=Forward*(.31+.32*Hash(831+I));
            const C Black=Ink(Bleed*(.36+.29*S));
            B.Quad(true,Mid-X-Y,Mid+X-Y,Mid+X+Y,Mid-X+Y,Black,Black,Black,Black,Smoke0+I%4);
            V Fringe=Mid+Forward*(.09+.46*S)+Normal*(Hash(13+I)-.5)*.49;
            B.Stroke(Mid+Up*.004,Fringe+Up*.004,.0046,Honey(Bleed*(.27+.2*S)),Taper,true,.08);
        }
    }
    // Long faceted needle, asymmetric reflected line, hollow eye and a short wound ferrule.
    const double Spawn=Ease(T,.42,.91), Life=Spawn*(1.-Ease(T,Miss?1.4:1.56,Miss?1.56:1.90));
    const double Drop=Sq(Pin);
    const V Axis=Unit(Up+Across*(.118+.036*sin(T*6.)+.083*sin(67.*T)*Flash)+Face*.072);
    const V X=Unit(Cross(Axis,Face)),Y=Cross(Axis,X);
    const V Point=Stone+Up*((1.-Drop)*(1.94+.17*Lock+.043*sin(T*7.))-.068*Drop);
    const V Head=Point+Axis*(1.02*Spawn);
    if(Life>.002)
    {
        auto Facet=[&](double A,double H,double R){return Point+Axis*(H*Spawn)+(X*cos(A)+Y*sin(A))*R;};
        for(int I=0;I<8;++I)
        {
            const double A=I*.25*Pi+T*1.73, D=A+.25*Pi;
            const double G=.023+.43*std::pow(.5+.5*cos(A-.22),8.);
            const C Gold=Honey(G*Life), Tip=Ivory(.29*Life);
            B.Quad(false,Facet(A,0.,.00045),Facet(D,0.,.00045),Facet(D,.34,.022),Facet(A,.34,.022),Tip,Tip,Gold,Gold);
            B.Quad(false,Facet(A,.34,.022),Facet(D,.34,.022),Facet(D,.87,.018),Facet(A,.87,.018),Gold,Gold,Gold,Gold);
        }
        for(int J : {-1,1})
        {
            V Prev=Head;
            for(int I=1;I<=15;++I)
            {
                const double U=I/15.;
                V Q=Head-Axis*(.16*U*Spawn)+X*(J*.039*sin(U*Pi));
                Strand(Prev,Q,.0135,Life,.55);
                Prev=Q;
            }
        }
        for(int I=0;I<5;++I)
        {
            const V Q=Head-Axis*(.175+.010*I);
            B.Stroke(Q-X*.029,Q+X*.029,.007,Ivory(.85*Life));
        }
        B.Stroke(Point,Head,.071,Brass(.16*Life),Haze,false,.81);
        B.Bead(Point+Axis*.086,.066,.76*Life);
        B.Bead(Head,.045,.64*Life);
        for(int I=0;I<28;++I)
        {
            const double U=Fract(Hash(I+913)+T*.97),A=I*1.6+T*6.;
            V Q=Point+Axis*U+Polar(A,(1.-Pin)*(.023+.126*U),0);
            B.Stroke(Q,Q-Axis*.063,.006,Honey(.81*Life*sin(Pi*U)),Taper);
        }
    }
    // The flying needle draws thread from the fingers. On impact the load transfers
    // to the visible, destructible knot, not to the actor's collision origin.
    const double Transfer=Hit?Ease(T,PinTime,1.67):0.;
    const V Start=Lerp(Lead,Loop,Transfer);
    const V Anchor=Lerp(Head-Axis*.067,Bind.Foot+Up*.085,Transfer);
    const double Alpha=Ease(T,.39,.86)*(1.-Ease(T,Stop+.035,Stop+.32));
    const double Slack=(.23+.24*Transfer)*(1.-Taut);
    const V Side=Unit(Cross(Up,Anchor-Start));
    const double Tail=1.-Snap;
    auto Thread=[&](double U)
    {
        const double Wave=sin(U*Pi);
        const double Deflect=(.067+.043*sin(U*10.+T*6.))*(1.-Taut)+.013*Tug*sin(16.*U+T*75.);
        V Q=Lerp(Start,Anchor,U)+(Side*Deflect-Up*Slack)*Wave;
        return Q+Up*(Snap*.23*sin(3.*Pi*U+18.*T));
    };
    for(int I=0;I<64;++I)
    {
        const double U=I/64., V1=(I+1)/64.;
        const double Travel=T<Cinch?Fract((T-.36)*.96):1.-Ease(T,Cinch,PullTime);
        const double H=exp(-Sq((U-Travel)/.070));
        const V A=Thread(U*Tail),Z=Thread(V1*Tail);
        Strand(A,Z,(.009+.004*Taut+.004*H)*Scale,.81*Alpha,H);
        if(H>.019)B.Stroke(A,Z,.027*Scale,Ivory(H*.34*Alpha),Haze);
        if(Hit&&I%3==0&&T<Stop+.06)
        {
            const double D=.043*(1.-Taut)+.008;
            B.Cloud(A+Side*(D*sin(7.*I+T*10.)),.015,.006,T+I,Honey(Alpha*.67),Chip0+I%3);
        }
    }
    if(Hit)
    {
        const double Open=Ease(T,1.40,1.56)*FadeOut;
        B.Bead(Loop,.084,Open*(.45+.18*Taut+.73*Tug));
        for(int J=0;J<3;++J)
        {
            const auto Arc=[&](double U)
            {
                const double A=2*Pi*(U+J/3.)+T*.59,R=(.068+.035*cos(U*2*Pi))*(1.-.48*Snap);
                return Loop+Across*(cos(A)*R)+Up*(sin(A)*R)+Face*(.041*sin(4*Pi*U));
            };
            for(int I=0;I<24;++I)
                Strand(Arc(I/24.),Arc((I+1)/24.),.009*Scale,Open*.82,.42+.37*cos(T*6.+I*.4));
        }
        B.Cloud(P.jewel,.156,.21,0,Glass(Open*.23),Bloom);
        for(int I=0;I<(Far?15:54);++I)
        {
            const double U=Fract(Hash(I)+T*(.76+.23*Hash(I+11)));
            const double D=(.028+.082*Hash(I+71))*sin(U*Pi);
            const double A=I*3.32+T*7.;
            const V Q=Thread((1.-U)*Tail)+(Up*cos(A)+Side*sin(A))*D;
            B.Stroke(Q,Q+Unit(Start-Anchor)*(.035+.17*Taut),.009,Ivory(Alpha*sin(U*Pi)*(.37+.62*Taut)),Taper);
        }
    }
    if(T>=PinTime)
    {
        B.Cloud(Stone,.60,.14,.035,Ivory(.61*Flash),Bloom);
        B.Bead(Stone+Up*.032,.31,Flash);
        for(int I=0;I<(Far?20:72);++I)
        {
            const double A=I*2.4+Hash(I)*.31,D=T-PinTime-.041*Hash(543+I);
            if(D<0.)continue;
            const double Speed=.36+2.45*Hash(I+64),H=.48+2.25*Hash(I+41);
            auto Fly=[&](double F){return Stone+Polar(A,F*Speed,F*(H-5.7*F));};
            V Q=Fly(D);
            if(Q.z<Stone.z||D>.5)continue;
            B.Stroke(Q,Fly(D-.021),.005+.006*Hash(I+552),Honey(.85*(1.-2.*D)),Taper);
            B.Cloud(Q,.015,.007,A+19.*D,Ivory(.87*(1.-2.*D)),Chip0+I%3);
        }
        for(int I=0;I<13;++I)
        {
            const double F=Clamp01((T-PinTime-.04*Hash(I+11))/.62);
            const V Q=Stone+Polar(I*2.4,F*(.17+.43*Hash(I+63)),.05+.16*F);
            B.Cloud(Q,.11+.32*F,.114+.20*F,I+.94*F,{.075,.062,.047,.44*sin(Pi*F)},Smoke0+I%4,true);
        }
    }
    if(Hit&&T>=Stop)
    {
        for(int I=0;I<38;++I)
        {
            const double F=Clamp01((T-Stop)/(.24+.28*Hash(I+72)));
            V Q=Loop+Polar(I*2.4,F*(.23+.44*Hash(I+32)),F*(Hash(I)*.86-.43-F*.21));
            B.Cloud(Q,.018,.008,I+F*12.,Honey(1.-F),Chip0+I%3);
        }
    }
}
}
