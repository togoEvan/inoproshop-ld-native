# @py3
# -*- coding: utf-8 -*-
"""工位「有无料运行状态分类」两种形态的生成样例。

背景（2026-12-08 用户指出）：
    A00_上料移栽 在 100 步做的是「按 <工位状态>.ui产品状态 分流」，
    不是一条直线进取料段。分类步写错，整个工位就变成「取完立刻放」的单链条。

两种工位类型：

  搬运类工位（上料 / 中转 / 下料移栽）—— 二态
      0 无料    ：手上空 -> 去上游取料
      1 有料    ：手上有料 -> 去下游放料
      取完置 1，放完清 0，两段末尾都回跳 100。

  加工类工位（擦拭 / 点胶 / 检测 / 压合）—— 三态
      0 无料        ：台上空 -> 先取料进来（或等上游送料）
      1 加工中      ：料在台上、工艺未完成 -> 执行加工动作，完成后置 2
      2 加工完成待放料：料已加工好 -> 等下游请求，放料后清 0
      注意 1 和 2 都是「台上有料」，区别是**工艺有没有做完**；
      只有 2 才能放走，1 放走就是漏加工（NG）。

本脚本按 CLI 参数生成其中一种，用于对照学习与自证：
    python gen_stn_classify_demo.py transfer     # 搬运类二态
    python gen_stn_classify_demo.py process      # 加工类三态
    python gen_stn_classify_demo.py both         # 两个都生成

产物只是「分类 + 步门控 + 描述 + 跳步 + 状态推进」的骨架，
具体气缸/轴动作按工位实际填进 step 的 act 列表即可。
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(sys.argv[0]))
REPO = r"D:\小艺Work工作空间\20261123160323\inoproshop-ld-native"
sys.path.insert(0, os.path.join(REPO, "scripts", "examples"))
import ldgen as L

TPL = os.path.join(REPO, "assets", "natives", "a04-action-skeleton.native")
G_NET = u'<Single Type="{d9a99d73-b633-47db-b876-a752acb25871}"'

# ── 工位符号（换成目标工位即可复用）──────────────────────────
STN = u"STNControl[1]."
L.AUTOING = STN + u"xAutoing"
L.STEP = STN + u"aiAutoStep[4]"
L.BUF = STN + u"aiAutoStepBuffer[4]"
L.DESC = STN + u"awstrAutoDescription[4]"

WS = u"Gr_stS1上料移栽工位状态"
WS_DOWN = u"Gr_stS2擦拭A1平台1工位状态"
WS_EMPTY = u"G_stS0空产品信息"
P_STATE = WS + u".ui产品状态"
SENSOR = u"G_xS1上料移载有无料检测感应"
EMPTY_MODE = u"STNControl[0].xEmptyMode"
AL_OVER = u"HAL_stStation1Alarm.x上料移栽异常多料报警"
AL_LESS = u"HAL_stStation1Alarm.x上料移栽异常少料报警"
AL_NG = u"HAL_stStation1Alarm.x上料移栽异常少料报警"   # 加工位「未加工就想放」复用少料报警

L.set_state_var(P_STATE)


def build_transfer():
    """搬运类工位：0 无料 / 1 有料。"""
    nets = []
    nets.append(L.classify_net(
        100, u"工位判断跳转--搬运类(0无料/1有料)",
        routes=[
            # 0 无料 且 确实空 -> 取料段
            (0, [L.contact(SENSOR, neg=True)], 1000),
            # 1 有料 且 (确实有料 或 空跑) -> 放料段
            (1, [L.or_branch([L.contact(SENSOR), L.contact(EMPTY_MODE)])], 2000),
        ],
        alarms={0: AL_OVER, 1: AL_LESS},
    ))

    nets.append(L.note_net(u"*无料，取料流程*"))
    nets.append(L.step_net(1000, u"取料准备", [], 1010))
    nets.append(L.step_net(1010, u"取料完成，产品状态置有料",
                           [L.state_to(P_STATE, 1)], 100))

    nets.append(L.note_net(u"*有料，放料流程*"))
    nets.append(L.step_net(2000, u"等待下游请求放料", [], 2010))
    nets.append(L.step_net(2010, u"工位状态交给下游、自己清空",
                           [L.move_box(L.value_pin(WS, u"Struct_产品加工信息"),
                                       WS_DOWN, u"Struct_产品加工信息"),
                            L.move_box(L.value_pin(WS_EMPTY, u"Struct_产品加工信息"),
                                       WS, u"Struct_产品加工信息")], 2020))
    nets.append(L.step_net(2020, u"放料完成，产品状态清空",
                           [L.state_to(P_STATE, 0)], 100))
    return nets


def build_process():
    """加工类工位：0 无料 / 1 加工中 / 2 加工完成待放料。"""
    nets = []
    nets.append(L.classify_net(
        100, u"工位判断跳转--加工类(0无料/1加工中/2待放料)",
        routes=[
            # 0 无料 且 确实空 -> 取料进来
            (0, [L.contact(SENSOR, neg=True)], 1000),
            # 1 加工中 且 确实有料 -> 执行加工
            (1, [L.or_branch([L.contact(SENSOR), L.contact(EMPTY_MODE)])], 2000),
            # 2 待放料 且 确实有料 -> 放料给下游
            (2, [L.or_branch([L.contact(SENSOR), L.contact(EMPTY_MODE)])], 3000),
        ],
        alarms={0: AL_OVER, 1: AL_LESS, 2: AL_NG},
    ))

    nets.append(L.note_net(u"*0 无料，取料进台*"))
    nets.append(L.step_net(1000, u"取料进台", [], 1010))
    # 取进来 -> 置 1「加工中」（不是 2！料进来还没加工）
    nets.append(L.step_net(1010, u"料已进台，产品状态置加工中",
                           [L.state_to(P_STATE, 1)], 100))

    nets.append(L.note_net(u"*1 加工中，执行工艺*"))
    nets.append(L.step_net(2000, u"执行加工动作", [], 2010))
    nets.append(L.step_net(2010, u"加工完成，产品状态置待放料",
                           [L.state_to(P_STATE, 2)], 100))

    nets.append(L.note_net(u"*2 加工完成待放料*"))
    nets.append(L.step_net(3000, u"等待下游请求放料", [], 3010))
    nets.append(L.step_net(3010, u"工位状态交给下游、自己清空",
                           [L.move_box(L.value_pin(WS, u"Struct_产品加工信息"),
                                       WS_DOWN, u"Struct_产品加工信息"),
                            L.move_box(L.value_pin(WS_EMPTY, u"Struct_产品加工信息"),
                                       WS, u"Struct_产品加工信息")], 3020))
    nets.append(L.step_net(3020, u"放料完成，产品状态清空",
                           [L.state_to(P_STATE, 0)], 100))
    return nets


def assemble(nets, out_path):
    """保留骨架前 4 个网络，第 5 个直线判断丢掉，换成分类 + 步序。"""
    s = io.open(TPL, "r", encoding="utf-8").read()
    key = u'<List2 Name="NetworkList">'
    i = s.find(key)
    inner_start = i + len(key)
    j = L.find_list2_end(s, i)
    inner_end = j - len(u'</List2>')
    inner = s[inner_start:inner_end]

    starts = [m.start() for m in re.finditer(re.escape(G_NET), inner)]
    blocks = []
    for k, st in enumerate(starts):
        en = starts[k + 1] if k + 1 < len(starts) else len(inner)
        blocks.append(inner[st:en])
    kept = blocks[:4]

    s2 = s[:inner_start] + u"\n" + u"\n".join(kept + nets) + u"\n  " + s[inner_end:]
    s2 = L.renumber(s2, [0])

    ids = [int(x.group(1)) for x in re.finditer(
        r'<Single Name="Id" Type="long">(\d+)</Single>', s2)]
    dup = [v for v in set(ids) if ids.count(v) > 1]
    if dup:
        raise RuntimeError("duplicate Id: %s" % dup[:5])
    uid = max(ids) + 1
    s2 = re.sub(r'<Single Name="UniqueIdGenerator" Type="string">\d+</Single>',
                u'<Single Name="UniqueIdGenerator" Type="string">%d</Single>' % uid, s2, count=1)

    f = io.open(out_path, "w", encoding="utf-8", newline=u"")
    try:
        f.write(s2)
    finally:
        f.close()
    return len(kept) + len(nets), len(ids), uid


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else "both"
    jobs = []
    if what in ("transfer", "both"):
        jobs.append(("transfer", build_transfer()))
    if what in ("process", "both"):
        jobs.append(("process", build_process()))
    for name, nets in jobs:
        out = os.path.join(HERE, "demo_classify_%s.native" % name)
        n_net, n_id, uid = assemble(nets, out)
        print({"kind": name, "out": out, "networks": n_net,
               "ids": n_id, "uid_gen": uid})


if __name__ == "__main__":
    main()
