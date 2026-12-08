# @py3
# -*- coding: utf-8 -*-
"""生成 prg_StnAutoSeq_slot4.native —— A04_ 动作槽，按 A00 的「有无料运行状态分类」架构。

v2 修正（2026-12-08）：用户指出 v1「没有按照 A00 的有无料运行状态分类」。

v1 的病灶：
    骨架自带的第 5 个网络就叫「工位判断跳转」，内容是 100 -> 1000 一条直线。
    v1 把前 5 个网络原样保留，于是 A04 每周期都「取完料立刻放料」，
    完全没有「这次该取料还是该放料」的判断，100 步形同虚设。

A00 的真实做法（f21_a00_load.native 网络 8 实测，触点极性逐个核对）：
    100 工位判断跳转，按 Gr_stS1上料移栽工位状态.ui产品状态（0-无料 / 1-有料）分流：
        产品状态==0 且 无料感应(常闭)              -> 1000  取料段
        产品状态==1 且 有料感应(常开)              -> 2000  放料段
        产品状态==1 且 空跑模式(常开)              -> 2000  放料段
        产品状态==0 且 有料感应  -> 多料报警（卡 100 等人工）
        产品状态==1 且 非空跑 且 无料感应 -> 少料报警（卡 100 等人工）
    1000 段取料，末尾把 ui产品状态 置 1
    2000 段放料：工位状态交给下游、自己清空，末尾把 ui产品状态 清 0
    两段末尾都无条件跳回 100

本版只做「控制流程」层：分类 / 步门控 / 描述 / 动作 / 状态赋值 / 跳步。
不写弹窗、不写 TON 消抖、不写产品码搬运（属 IO 细节语义，用户明确不要）。

用法：
    python make_stn_slot4.py
    LDTPL=<骨架导出> LDOUT=<输出路径> python make_stn_slot4.py
"""
import io
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(sys.argv[0]))
REPO = r"D:\小艺Work工作空间\20261123160323\inoproshop-ld-native"
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "scripts", "examples"))
import ldgen as L

TPL = os.environ.get("LDTPL") or os.path.join(REPO, "assets", "natives", "a04-action-skeleton.native")
FRAG = os.environ.get("LDFRAG") or os.path.join(REPO, "assets", "natives", "A04_slot4.native")
OUT = os.environ.get("LDOUT") or os.path.join(HERE, "prg_StnAutoSeq_slot4.native")

G_NET = u'<Single Type="{d9a99d73-b633-47db-b876-a752acb25871}"'
G_BOX_T = u"{acfc6f68-8e3a-4af5-bf81-3dd512095a46}"  # 已含花括号

_FRAG = {}


def extract_box(boxtype):
    """从 FRAG 里按 BoxType 取第一个完整框（ElementTree 精确定位，避开嵌套陷阱）。"""
    if boxtype in _FRAG:
        return _FRAG[boxtype]
    root = ET.fromstring(io.open(FRAG, "r", encoding="utf-8").read())
    for el in root.iter("Single"):
        if el.get("Type") != G_BOX_T:
            continue
        bt = [c for c in el if c.get("Name") == u"BoxType"]
        if bt and bt[0].text == boxtype:
            xml = ET.tostring(el, encoding="unicode")
            _FRAG[boxtype] = xml
            return xml
    raise RuntimeError("BoxType %s not found in %s" % (boxtype, FRAG))


def fc_box(boxtype, operands):
    """按文档顺序替换 Operand 字符串。"""
    root = ET.fromstring(extract_box(boxtype))
    els = [e for e in root.iter()
           if e.tag == "Single" and e.get("Name") == "Operand" and e.get("Type") == "string"]
    if len(els) < len(operands):
        raise RuntimeError("%s: need %d operands, only %d slots" % (boxtype, len(operands), len(els)))
    for el, val in zip(els, operands):
        el.text = val
    return ET.tostring(root, encoding="unicode")


# ── 语义全局：动作槽 4 号 ──────────────────────────────────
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

# 有无料分类符号（均已在本工程核对存在）
T_PRODUCT = u"Struct_产品加工信息"
WS = u"Gr_stS1上料移栽工位状态"           # 本工位 : Struct_产品加工信息
WS_DOWN = u"Gr_stS2擦拭A1平台1工位状态"    # 下游 : Struct_产品加工信息
WS_EMPTY = u"G_stS0空产品信息"             # 空产品常量
P_STATE = WS + u".ui产品状态"              # UINT 0-无料 1-有料
SENSOR = u"G_xS1上料移载有无料检测感应"     # BOOL 有料=TRUE
EMPTY_MODE = u"STNControl[0].xEmptyMode"   # 整机空跑模式
AL_OVER = u"HAL_stStation1Alarm.x上料移栽异常多料报警"
AL_LESS = u"HAL_stStation1Alarm.x上料移栽异常少料报警"


def cyl(name, val):
    return fc_box(u"FC_CylinderExe", [name, val])


def axis(name, pos):
    return fc_box(u"FC_AxisAbsGo", [name, pos, u"0"])


def cdone(c):
    return L.contact(u"G_astCylinder[%s].xDone" % c)


def adone(a):
    return L.contact(u"G_astAxis[%s].o_xAbsDone" % a)


def p_state_is(v):
    """ui产品状态 == v（UINT 比较）。"""
    return L.eq_box(L.value_pin(P_STATE, u"UINT"), L.value_pin(u"%d" % v, u"UINT"))


def state_to(v):
    """ui产品状态 := v。"""
    return L.move_box(L.value_pin(u"%d" % v, u"UINT"), P_STATE, u"UINT")


nets = []

# ═══════════════════════════════════════════════════════════
# 100 工位判断跳转 —— A00 网络 8 的嵌套 BRANCH 分类层（v1 缺的就是这一层）
#
# A00 原始结构（实测 Trees=3）：
#   BRANCH[ Input=EQ(xAutoing, aiAutoStep, 100) ]
#     tree0: 描述 MOVE
#     tree1: BRANCH[ Input=EQ(ui产品状态, 0) ]
#              tree0: MOVE(1000)  <- 无料，去取料
#              tree1: NETITEM{ RValue=无料感应触点, OutputItems=多料报警线圈 }
#     tree2: BRANCH[ Input=EQ(ui产品状态, 1) ]
#              tree0: BRANCH(或)[ 有料感应触点 | 空跑模式触点 ] -> MOVE(2000)
#              tree1: NETITEM{ RValue=AND(空跑常闭, 无料感应常闭), OutputItems=少料报警线圈 }
# 即：报警线圈嵌在分类分支内部，不做顶层裸 NETITEM。
# ═══════════════════════════════════════════════════════════
def or_branch(items):
    """并联（或）：BRANCH{ Null Input, Trees=[各触点] }。A00 网络 8 tree2 实测。"""
    nl = u"\n"
    body = nl.join(items)
    head = (u'<Single Type="' + L.G_BRANCH + u'" Method="IArchivable">' + nl
            + u'  <Null Name="Input" />' + nl
            + u'  <List2 Name="Trees">' + nl + body + nl + u'  </List2>' + nl
            + u'  <Single Name="Mode" Type="' + L.G_MODE + u'">Sequential</Single>' + nl
            + u'  <Single Name="Id" Type="long">' + str(L.nid()) + u'</Single>' + nl
            + u'</Single>')
    return head


def branch_of(cond, trees):
    """以 cond 为 Input 的 BRANCH（trees 至少 2 条）。"""
    return L.branch(cond, trees)


# tree1：产品状态 == 0 -> 取料；否则多料报警
tree_state0 = branch_of(p_state_is(0), [
    L.jump_tree(1000),
    L.netitem(L.contact(SENSOR), [L.coil(AL_OVER)]),
])

# tree2：产品状态 == 1 -> 放料；否则少料报警
tree_state1 = branch_of(p_state_is(1), [
    L.jump_tree(2000, or_branch([L.contact(SENSOR), L.contact(EMPTY_MODE)])),
    L.netitem(L.and_box([L.contact(EMPTY_MODE, neg=True), L.contact(SENSOR, neg=True)]),
              [L.coil(AL_LESS)]),
])

nets.append(L.network([L.branch(L.step_gate(100), [
    L.desc_tree(u"工位判断跳转"),
    tree_state0,
    tree_state1,
])], u"工位判断跳转"))

# ═══════════════════════════════════════════════════════════
# 1000 段：无料 -> 取料
# ═══════════════════════════════════════════════════════════
nets.append(L.note_net(u"*无料，取料流程*"))
nets.append(L.step_net(1000, u"C0夹紧缸复位、A0去上料机取料位",
                       [cyl(C0, u"0"), axis(AX0, u"A0P_上料机取料位")], 1010,
                       L.and_box([cdone(C0), adone(AX0)])))
nets.append(L.step_net(1010, u"A1去上料机取料位",
                       [axis(AX1, u"A1P_上料机取料位")], 1020, adone(AX1)))
nets.append(L.step_net(1020, u"等待上料机请求取料", [], 1030,
                       done_contact=L.contact(u"G_xS1上料机请求取料")))
nets.append(L.step_net(1030, u"C2伸出", [cyl(C2, u"1")], 1040, cdone(C2)))
nets.append(L.step_net(1040, u"C1伸出", [cyl(C1, u"1")], 1050, cdone(C1)))
nets.append(L.step_net(1050, u"C0夹紧抓料", [cyl(C0, u"1")], 1060, cdone(C0)))
nets.append(L.step_net(1060, u"C1复位", [cyl(C1, u"0")], 1070, cdone(C1)))
nets.append(L.step_net(1070, u"C2缩回", [cyl(C2, u"0")], 1080, cdone(C2)))
# 取料完成：产品状态置 1（手上变有料），回 100 重新判断
nets.append(L.step_net(1080, u"取料完成，产品状态置有料",
                       [state_to(1)], 100))

# ═══════════════════════════════════════════════════════════
# 2000 段：有料 -> 放料
# ═══════════════════════════════════════════════════════════
nets.append(L.note_net(u"*有料，放料流程*"))
nets.append(L.step_net(2000, u"等待擦拭A1平台1请求放料", [], 2010,
                       done_contact=L.contact(u"G_xS2擦拭A1平台1请求上料移栽放料")))
nets.append(L.step_net(2010, u"A0/A1去擦拭A1平台1放料位",
                       [axis(AX0, u"A0P_擦拭A1放料位"), axis(AX1, u"A1P_擦拭A1放料位")], 2020,
                       L.and_box([adone(AX0), adone(AX1)])))
nets.append(L.step_net(2020, u"C2伸出", [cyl(C2, u"1")], 2030, cdone(C2)))
nets.append(L.step_net(2030, u"C1伸出", [cyl(C1, u"1")], 2040, cdone(C1)))
nets.append(L.step_net(2040, u"C0复位放料", [cyl(C0, u"0")], 2050, cdone(C0)))
# 工位状态赋值：料交给下游、自己清空（A00 网络 34 同形）
nets.append(L.step_net(2050, u"工位状态赋值",
                       [L.move_box(L.value_pin(WS, T_PRODUCT), WS_DOWN, T_PRODUCT),
                        L.move_box(L.value_pin(WS_EMPTY, T_PRODUCT), WS, T_PRODUCT)],
                       2060))
nets.append(L.step_net(2060, u"C1复位", [cyl(C1, u"0")], 2070, cdone(C1)))
nets.append(L.step_net(2070, u"C2缩回", [cyl(C2, u"0")], 2080, cdone(C2)))
nets.append(L.step_net(2080, u"A0/A1回安全位",
                       [axis(AX0, u"A0P_安全位"), axis(AX1, u"A1P_安全位")], 2090,
                       L.and_box([adone(AX0), adone(AX1)])))
# 放料完成：产品状态清 0（手上变没料），回 100 重新判断
nets.append(L.step_net(2090, u"放料完成，产品状态清空",
                       [state_to(0)], 100))


# ── 拼进骨架：保留前 4 个，第 5 个直线「工位判断跳转」丢掉 ──
s = io.open(TPL, "r", encoding="utf-8").read()
key = u'<List2 Name="NetworkList">'
i = s.find(key)
if i < 0:
    raise RuntimeError("template: NetworkList not found")
inner_start = i + len(key)
j = L.find_list2_end(s, i)
inner_end = j - len(u'</List2>')
inner = s[inner_start:inner_end]

starts = [m.start() for m in re.finditer(re.escape(G_NET), inner)]
if len(starts) < 5:
    raise RuntimeError("template: networks=%d (need >=5)" % len(starts))
blocks = []
for k, st in enumerate(starts):
    en = starts[k + 1] if k + 1 < len(starts) else len(inner)
    blocks.append(inner[st:en])

# 前 4 个：步序号记录器 / 步序号缓存处理 / 流程开始 / 安全自检
# 第 5 个「工位判断跳转」是 100->1000 直线，必须丢（v1 的病灶）
kept = blocks[:4]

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
if d and not os.path.isdir(d):
    os.makedirs(d)
f = io.open(OUT, "w", encoding="utf-8", newline=u"")
try:
    f.write(s2)
finally:
    f.close()

print({
    "out": OUT,
    "bytes": len(s2.encode("utf-8")),
    "networks": len(kept) + len(nets),
    "kept_skeleton": len(kept),
    "new_nets": len(nets),
    "ids": len(ids),
    "uid_gen": uid,
    "AND": len(re.findall(r'Name="BoxType" Type="string">AND<', s2)),
    "MOVE": len(re.findall(r'Name="BoxType" Type="string">MOVE<', s2)),
    "EQ": len(re.findall(r'Name="BoxType" Type="string">EQ<', s2)),
    "FC_Cyl": len(re.findall(r'Name="BoxType" Type="string">FC_CylinderExe<', s2)),
    "FC_Axis": len(re.findall(r'Name="BoxType" Type="string">FC_AxisAbsGo<', s2)),
    "branch": len(re.findall(r'Type="\{827b9ec2', s2)),
})
