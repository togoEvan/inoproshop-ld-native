# @py3
# -*- coding: utf-8 -*-
"""把工站流程写进工站自动 POU 的动作槽 A04_（槽位下标 4）。

依据（2026-11-28 用户纠正，替代「新建 PROGRAM 再挂任务」的旧写法）：
  宿主 STN1_02_Auto 的 ST 体里已经无条件调用 A00_上料移栽() ... A09_()，
  动作槽天然被调用，写流程 = 往动作里的空「流程」网络补步序，不需要任何接线。
动作没有自己的声明区（ActionEntry，无 Interface/VAR），只能用宿主 POU 与全局符号。

用法：
  python scripts/examples/gen_a04.py            # 输出 prg_A04_slot4.native 到本目录
  LDTPL=<A04_ 导出> LDOUT=<输出路径> python scripts/examples/gen_a04.py
"""
import io, os, re, sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(sys.argv[0]))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import ldgen as L

TPL_A04 = os.environ.get("LDTPL") or os.path.join(ROOT, "assets", "natives", "a04-action-skeleton.native")
# 功能框片段取自成品样本 A04_slot4.native（自包含）。
# 原先依赖 assets/natives/a00-fragments/fc_*.xml，该目录已在 2026-11-28 精简时删除，
# 导致本脚本 FileNotFoundError；改为按 BoxType 现场从样本里切完整框。
FRAG_SRC = os.environ.get("LDFRAG") or os.path.join(ROOT, "assets", "natives", "A04_slot4.native")
OUT = os.environ.get("LDOUT") or os.path.join(HERE, "prg_A04_slot4.native")

G_NET = u'<Single Type="{d9a99d73-b633-47db-b876-a752acb25871}"'
G_BOX = u'<Single Type="{acfc6f68-8e3a-4af5-bf81-3dd512095a46}"'

_FRAG_CACHE = {}


def extract_box(boxtype):
    """从 FRAG_SRC 里按 BoxType 切出第一个完整框的 XML 文本（带缓存）。

    用 ElementTree 精确定位，不用正则做标签深度配对 —— 框是深度嵌套的
    （框里还套 AND/框），正则的 `<Single ...>` 计数会把父框整段吃进来。
    """
    if boxtype in _FRAG_CACHE:
        return _FRAG_CACHE[boxtype]
    root = ET.fromstring(io.open(FRAG_SRC, "r", encoding="utf-8").read())
    for el in root.iter("Single"):
        if el.get("Type") != u"{acfc6f68-8e3a-4af5-bf81-3dd512095a46}":
            continue
        bt = [c for c in el if c.get("Name") == u"BoxType"]
        if bt and bt[0].text == boxtype:
            xml = ET.tostring(el, encoding="unicode")
            _FRAG_CACHE[boxtype] = xml
            return xml
    raise RuntimeError("BoxType %s not found in %s" % (boxtype, FRAG_SRC))


def fc_box(boxtype, operands):
    """取一个功能框片段，按文档顺序替换所有 Single Name="Operand" Type="string" 的文本。"""
    root = ET.fromstring(extract_box(boxtype))
    els = [e for e in root.iter()
           if e.tag == "Single" and e.get("Name") == "Operand" and e.get("Type") == "string"]
    if len(els) < len(operands):
        raise RuntimeError("%s: operands %d > slots %d" % (boxtype, len(operands), len(els)))
    for el, val in zip(els, operands):
        el.text = val
    return ET.tostring(root, encoding="unicode")


def cyl(name, val):
    return fc_box(u"FC_CylinderExe", [name, val])


def axis(name, pos):
    return fc_box(u"FC_AxisAbsGo", [name, pos, u"0"])


def cdone(c):
    return L.contact(u"G_astCylinder[%s].xDone" % c)


def adone(a):
    return L.contact(u"G_astAxis[%s].o_xAbsDone" % a)


# 工站 1（STNControl[1]）的第 4 号动作槽 = 数组下标 4
STN = u"STNControl[1]."
L.AUTOING = STN + u"xAutoing"
L.STEP = STN + u"aiAutoStep[4]"
L.BUF = STN + u"aiAutoStepBuffer[4]"
L.DESC = STN + u"awstrAutoDescription[4]"

AX0 = u"A0_上料移栽直线电机轴"
AX1 = u"A1_上料移栽R轴"
C0 = u"C0_上料移载夹紧气缸"
C1 = u"C1_上料移载升降气缸"
C2 = u"C2_上料移载伸出气缸"

# ── 有无料运行状态分类（A00 网络 8 形，见 mode-cards/station-state-classify.md）──
# 搬运类工位二态：0 无料 -> 1000 取料；1 有料 -> 1080 放料。
# 骨架自带的第 5 个网络「工位判断跳转」是 100->1000 直线，必须丢掉换成这个。
L.set_state_var(u"Gr_stS1上料移栽工位状态.ui产品状态")
SENSOR = u"G_xS1上料移载有无料检测感应"
EMPTY_MODE = u"STNControl[0].xEmptyMode"
WS = u"Gr_stS1上料移栽工位状态"
WS_DOWN = u"Gr_stS2擦拭A1平台1工位状态"
WS_EMPTY = u"G_stS0空产品信息"

nets = []
nets.append(L.note_net(u"*工位4：上料机取料 -> 擦拭A1平台1放料*"))
nets.append(L.classify_net(
    100, u"工位判断跳转--搬运类(0无料/1有料)",
    routes=[
        (0, [L.contact(SENSOR, neg=True)], 1000),
        (1, [L.or_branch([L.contact(SENSOR), L.contact(EMPTY_MODE)])], 2000),
    ],
    alarms={0: u"HAL_stStation1Alarm.x上料移栽异常多料报警",
            1: u"HAL_stStation1Alarm.x上料移栽异常少料报警"},
))
# 取料段 1000-1070
nets.append(L.step_net(1000, u"C0_上料移载夹紧气缸复位、A0_上料移栽直线电机轴去取料位",
                       [cyl(C0, u"0"), axis(AX0, u"A0P_上料机取料位")], 1010,
                       L.and_box([cdone(C0), adone(AX0)])))
nets.append(L.step_net(1010, u"A1_上料移栽R轴去取料位",
                       [axis(AX1, u"A1P_上料机取料位")], 1020, adone(AX1)))
nets.append(L.step_net(1020, u"等待上料机请求取料", [], 1030,
                       done_contact=L.contact(u"G_xS1上料机请求取料")))
nets.append(L.step_net(1030, u"C2_上料移载伸出气缸伸出", [cyl(C2, u"1")], 1040, cdone(C2)))
nets.append(L.step_net(1040, u"C1_上料移载升降气缸伸出", [cyl(C1, u"1")], 1050, cdone(C1)))
nets.append(L.step_net(1050, u"C0_上料移载夹紧气缸伸出（抓料）", [cyl(C0, u"1")], 1060, cdone(C0)))
nets.append(L.step_net(1060, u"C1_上料移载升降气缸复位", [cyl(C1, u"0")], 1070, cdone(C1)))
nets.append(L.step_net(1070, u"C2_上料移载伸出气缸缩回", [cyl(C2, u"0")], 1080, cdone(C2)))
nets.append(L.step_net(1080, u"C0_上料移载夹紧气缸复位、A0_上料移栽直线电机轴回安全位",
                       [cyl(C0, u"0"), axis(AX0, u"A0P_安全位")], 1090,
                       L.and_box([cdone(C0), adone(AX0)])))
# 取料完成：产品状态置「有料」，回分类步重新判断（不直接进放料段）
nets.append(L.step_net(1090, u"取料完成，产品状态置有料",
                       [L.state_to(u"Gr_stS1上料移栽工位状态.ui产品状态", 1)], 100))

# 放料段 2000-2080（A00 约定：1000 段取料、2000 段放料）
nets.append(L.step_net(2000, u"A0/A1 去擦拭A1平台1放料位",
                       [axis(AX0, u"A0P_擦拭A1放料位"), axis(AX1, u"A1P_擦拭A1放料位")], 2010,
                       L.and_box([adone(AX0), adone(AX1)])))
nets.append(L.step_net(2010, u"等待擦拭A1平台1请求放料", [], 2020,
                       done_contact=L.contact(u"G_xS2擦拭A1平台1请求上料移栽放料")))
nets.append(L.step_net(2020, u"C2_上料移载伸出气缸伸出", [cyl(C2, u"1")], 2030, cdone(C2)))
nets.append(L.step_net(2030, u"C1_上料移载升降气缸伸出", [cyl(C1, u"1")], 2040, cdone(C1)))
nets.append(L.step_net(2040, u"C0_上料移载夹紧气缸复位（放料）", [cyl(C0, u"0")], 2050, cdone(C0)))
nets.append(L.step_net(2050, u"C1_上料移载升降气缸复位", [cyl(C1, u"0")], 2060, cdone(C1)))
nets.append(L.step_net(2060, u"C2_上料移载伸出气缸缩回", [cyl(C2, u"0")], 2070, cdone(C2)))
# 放料完成：工位状态交给下游、自己清空，产品状态清「无料」，再回分类步
nets.append(L.step_net(2070, u"工位状态交给下游、自己清空",
                       [L.move_box(L.value_pin(u"Gr_stS1上料移栽工位状态", u"Struct_产品加工信息"),
                                   u"Gr_stS2擦拭A1平台1工位状态", u"Struct_产品加工信息"),
                        L.move_box(L.value_pin(u"G_stS0空产品信息", u"Struct_产品加工信息"),
                                   u"Gr_stS1上料移栽工位状态", u"Struct_产品加工信息")], 2080))
nets.append(L.step_net(2080, u"放料完成，产品状态清无料",
                       [L.state_to(u"Gr_stS1上料移栽工位状态.ui产品状态", 0)], 100))

# ── 拼进模板：保留前 4 个网络（骨架），第 5 个直线判断丢弃，换成分类层 ──
s = io.open(TPL_A04, "r", encoding="utf-8").read()
key = u'<List2 Name="NetworkList">'
i = s.find(key)
if i < 0:
    raise RuntimeError("template: NetworkList not found")
inner_start = i + len(key)
j = L.find_list2_end(s, i)
inner_end = j - len(u'</List2>')
inner = s[inner_start:inner_end]
starts = [m.start() for m in re.finditer(re.escape(G_NET), inner)]
if len(starts) < 6:
    raise RuntimeError("template: networks = %d (need >=6)" % len(starts))
kept = []
for k, st in enumerate(starts):
    en = starts[k + 1] if k + 1 < len(starts) else len(inner)
    kept.append(inner[st:en])
kept = kept[:4]   # 只留前 4 个骨架；第 5 个「工位判断跳转」是直线，必须重写成分类

s2 = s[:inner_start] + u"\n" + u"\n".join(kept + nets) + u"\n  " + s[inner_end:]
s2 = L.renumber(s2, [0])
ids = [int(x.group(1)) for x in re.finditer(r'<Single Name="Id" Type="long">(\d+)</Single>', s2)]
dup = [v for v in set(ids) if ids.count(v) > 1]
if dup:
    raise RuntimeError("duplicate Id: %s" % dup[:5])
uid = max(ids) + 1
s2 = re.sub(r'<Single Name="UniqueIdGenerator" Type="string">\d+</Single>',
            u'<Single Name="UniqueIdGenerator" Type="string">%d</Single>' % uid, s2, count=1)

d = os.path.dirname(OUT)
if not os.path.isdir(d):
    os.makedirs(d)
f = io.open(OUT, "w", encoding="utf-8", newline=u"")
try:
    f.write(s2)
finally:
    f.close()

stat = {
    "out": OUT,
    "bytes": len(s2.encode("utf-8")),
    "networks": len(kept) + len(nets),
    "ids": len(ids),
    "max_id": max(ids),
    "AND": len(re.findall(r'Name="BoxType" Type="string">AND<', s2)),
    "MOVE": len(re.findall(r'Name="BoxType" Type="string">MOVE<', s2)),
    "EQ": len(re.findall(r'Name="BoxType" Type="string">EQ<', s2)),
    "branch": len(re.findall(r'Type="\{827b9ec2', s2)),
}
print(stat)