#pragma once

#include "CoreTypes.h"

namespace CarpenterLessonText
{
inline const TCHAR* Quality()
{
    return TEXT("先做一把学徒长杖。")
        TEXT("木芯定底子，走锯干净，做成的杖就能多几分魔法攻击。")
        TEXT("换好芯、把边缘修准，木芯和加工加在一起，最高能多 25%。");
}

inline const TCHAR* Learn()
{
    return TEXT("备好十六份木材和一枚原木芯。还没学过、也没带图纸的话，我会给你一卷。")
        TEXT("按 Tab 打开背包，右键使用「制作图纸·学徒长杖」。学会后，图册和木工台才会添上这份图样。");
}

inline const TCHAR* Materials()
{
    return TEXT("到工坊一楼，靠近木工台按 E，选「学徒长杖」。")
        TEXT("第一次先用我给的木材 ×16 和原木芯 ×1。选好木芯后点「开始加工」。");
}

inline const TCHAR* Working()
{
    return TEXT("浅色是杖身，要留，先让红色虚线落在外面的废料上。")
        TEXT("用 Q、E 转木板，按空格开锯，再按住左键慢慢送板。")
        TEXT("要换个角度就按空格停锯，稳了再走，别锯断连接处。");
}

inline const TCHAR* Finish()
{
    return TEXT("外圈清干净、杖身留完整，点「完成加工」看结果。")
        TEXT("等合格的长杖进了你的背包，这门手艺就算入门了。")
        TEXT("失手可以拆料重来，每种实付材料退一半，零头舍去。");
}
}
