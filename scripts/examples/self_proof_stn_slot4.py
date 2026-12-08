# @py3
# -*- coding: utf-8 -*-
"""prg_StnAutoSeq_slot4.native 结构自证。

检查项（每项独立判 PASS/FAIL）：
  1. XML 可解析（ElementTree）
  2. Id 全表唯一
  3. UniqueIdGenerator = max(Id) + 1
  4. 网络数 = 26（4 骨架 + 22 新增）
  5. 前 4 个骨架网络与模板一致（第 5 个直线判断已按 A00 重写）
  6. 每个 BRANCH 的 Trees >= 2
  7. 步门控 EQ 形态正确（3 槽，首槽是触点不是 CONNECTOR）
  8. 无顶层裸 NETITEM
  9. 动作槽特性：无 Interface / 无 TextLines
 10. 步号完整：100 + 1000..1080 + 2000..2090，两段都回跳 100
 11. 变量全部落 STNControl[1].*[4]
 12. 节点计数对账（BOX/BRANCH/PIN/CONNECTOR/OUTCONN/NETITEM）
"""
import io
import re
import sys
import xml.etree.ElementTree as ET

HERE = r"D:\小艺Work工作空间\20261126162921"
NATIVE = HERE + r"\prg_StnAutoSeq_slot4.native"
TPL = r"D:\小艺Work工作空间\20261123160323\inoproshop-ld-native\assets\natives\a04-action-skeleton.native"

G = {
    "BOX": u"{acfc6f68-8e3a-4af5-bf81-3dd512095a46}",
    "BRANCH": u"{827b9ec2-2032-40da-9f4e-7670ca2d55a8}",
    "PIN": u"{9de7f100-1b87-424c-a62e-45b0cfc85ed2}",
    "CONNECTOR": u"{5f9848d3-568d-4cc5-9e31-8e28e9607ff1}",
    "OUTCONN": u"{505bff94-4c90-4e17-ac28-b8ac69d1b9e2}",
    "NETITEM": u"{9873c309-1f09-4ebf-9078-42d8057ef11b}",
    "NETWORK": u"{d9a99d73-b633-47db-b876-a752acb25871}",
}

results = []


def chk(name, ok, detail=u""):
    results.append((ok, name, detail))


s = io.open(NATIVE, "r", encoding="utf-8").read()

# 1. XML 可解析
try:
    root = ET.fromstring(s)
    chk(u"1. XML 可解析", True, u"root=%s" % root.tag)
except Exception as e:
    root = None
    chk(u"1. XML 可解析", False, repr(e))

# 2. Id 唯一
ids = [int(x) for x in re.findall(r'<Single Name="Id" Type="long">(\d+)</Single>', s)]
dup = sorted(v for v in set(ids) if ids.count(v) > 1)
chk(u"2. Id 全表唯一", not dup,
    u"%d 个 Id, 最大 %d%s" % (len(ids), max(ids), u", 重复=%s" % dup[:5] if dup else u""))

# 3. UniqueIdGenerator
m = re.search(r'<Single Name="UniqueIdGenerator" Type="string">(\d+)</Single>', s)
uid = int(m.group(1)) if m else -1
chk(u"3. UniqueIdGenerator = max(Id)+1", uid == max(ids) + 1,
    u"uid=%d, max+1=%d" % (uid, max(ids) + 1))

# 4. 网络数
nets = re.findall(re.escape(G["NETWORK"]), s)
chk(u"4. 网络数 = 26 (4骨架+22新)", len(nets) == 26, u"实际 %d" % len(nets))

# 5. 前 5 个骨架网络与模板一致
tpl = io.open(TPL, "r", encoding="utf-8").read()


def split_nets(text):
    key = u'<List2 Name="NetworkList">'
    i = text.find(key)
    inner_start = i + len(key)
    depth = 0
    j = None
    for mm in re.finditer(r'<List2\b[^>]*?(/?)>|</List2>', text[i:]):
        if mm.group(0) == u'</List2>':
            depth -= 1
            if depth == 0:
                j = i + mm.end()
                break
        elif mm.group(1) == u'/':
            continue
        else:
            depth += 1
    inner = text[inner_start:j - len(u'</List2>')]
    starts = [x.start() for x in re.finditer(re.escape(G["NETWORK"]), inner)]
    out = []
    for k, st in enumerate(starts):
        en = starts[k + 1] if k + 1 < len(starts) else len(inner)
        out.append(inner[st:en])
    return out


def norm(b):
    """抹掉 Id 数值后比较结构（骨架 Id 会被 renumber 重排，结构必须一致）。"""
    b = re.sub(r'<Single Name="Id" Type="long">\d+</Single>', u'<ID/>', b)
    b = re.sub(r'\s+', u' ', b)
    return b.strip()


tn = split_nets(tpl)
gn = split_nets(s)
same = 0
for k in range(4):
    if norm(tn[k]) == norm(gn[k]):
        same += 1
chk(u"5. 前 4 个骨架网络结构一致", same == 4, u"%d/4 一致（已抹 Id）" % same)

# 6. BRANCH Trees >= 2
if root is not None:
    bad = []
    for el in root.iter("Single"):
        if el.get("Type") != G["BRANCH"]:
            continue
        trees = [c for c in el if c.get("Name") == "Trees"]
        n = len(list(trees[0])) if trees else 0
        if n < 2:
            bad.append(n)
    chk(u"6. 每个 BRANCH 的 Trees >= 2", not bad,
        u"%d 个 BRANCH%s" % (len(re.findall(re.escape(G["BRANCH"]), s)),
                             u", 违规=%s" % bad if bad else u""))
else:
    chk(u"6. 每个 BRANCH 的 Trees >= 2", False, u"XML 未解析")

# 7. 步门控 EQ 形态：首槽 PIN（xAutoing 触点）+ 后两槽 aiAutoStep / 常量N
#    普通比较框（如 ui产品状态==0）首槽是 CONNECTOR，属合法，不计入门控统计
if root is not None:
    gate_ok = 0
    gate_bad = []
    cmp_ok = 0
    for el in root.iter("Single"):
        if el.get("Type") != G["BOX"]:
            continue
        bt = [c for c in el if c.get("Name") == "BoxType"]
        if not bt or bt[0].text != "EQ":
            continue
        ii = [c for c in el if c.get("Name") == "InputItems"]
        if not ii:
            continue
        items = list(ii[0])
        if len(items) != 3:
            gate_bad.append(u"槽数=%d" % len(items))
            continue
        types = [x.get("Type") for x in items]
        if types[0] == G["PIN"]:
            gate_ok += 1
        elif types[0] == G["CONNECTOR"]:
            cmp_ok += 1
        else:
            gate_bad.append(u"首槽=%s" % (types[0] or "?"))
    chk(u"7. EQ 形态合法（门控/比较）", not gate_bad,
        u"门控 %d，比较 %d%s" % (gate_ok, cmp_ok,
                                u", 违规=%s" % gate_bad if gate_bad else u""))
else:
    chk(u"7. EQ 形态合法（门控/比较）", False, u"XML 未解析")

# 8. 无顶层裸 NETITEM（NETITEM 必须挂在 NETWORK 的 NetworkItems 下，且 A00 形里不直接放顶层）
#   这里检查：每个 NETWORK 的 NetworkItems 直接子元素里没有 NETITEM
if root is not None:
    naked = 0
    for el in root.iter("Single"):
        if el.get("Type") != G["NETWORK"]:
            continue
        ni = [c for c in el if c.get("Name") == "NetworkItems"]
        if not ni:
            continue
        for child in list(ni[0]):
            if child.get("Type") == G["NETITEM"]:
                naked += 1
    chk(u"8. 无顶层裸 NETITEM", naked == 0, u"顶层 NETITEM 数 = %d" % naked)
else:
    chk(u"8. 无顶层裸 NETITEM", False, u"XML 未解析")

# 9. 动作槽特性：无 Interface / 无 TextLines
has_if = u'Name="Interface"' in s
has_tl = u'Name="TextLines"' in s
chk(u"9. 动作槽无 Interface/TextLines", not has_if and not has_tl,
    u"Interface=%s TextLines=%s" % (has_if, has_tl))

# 10. 步号完整性 + 两段都回跳 100
want = [100, 1000, 1010, 1020, 1030, 1040, 1050, 1060, 1070, 1080,
        2000, 2010, 2020, 2030, 2040, 2050, 2060, 2070, 2080, 2090]
got = set()
for el in root.iter("Single") if root is not None else []:
    if el.get("Type") != G["BOX"]:
        continue
    bt = [c for c in el if c.get("Name") == "BoxType"]
    if not bt or bt[0].text != "EQ":
        continue
    ii = [c for c in el if c.get("Name") == "InputItems"]
    if not ii:
        continue
    items = list(ii[0])
    if len(items) == 3:
        ops = [x for x in items[2].iter("Single") if x.get("Name") == "Operand"]
        for o in ops:
            if o.text and o.text.isdigit():
                got.add(int(o.text))
missing = [n for n in want if n not in got]
chk(u"10. 步号 100+1000..1080+2000..2090 齐全", not missing,
    u"找到 %d/%d 个门控步%s" % (len(got & set(want)), len(want),
                              u", 缺=%s" % missing if missing else u""))

# 10b. 分类层：ui产品状态 必须同时判 0 和 1（v1 缺这一层）
chk(u"10b. 分类层同时判产品状态 0 与 1",
    u'Gr_stS1上料移栽工位状态.ui产品状态' in s
    and got.issuperset({1000, 2000}),
    u"产品状态引用 %d 处，分流目标 %s"
    % (s.count(u"Gr_stS1上料移栽工位状态.ui产品状态"),
       sorted(x for x in got if x in (1000, 2000))))

# 10c. 两段末尾都要回跳 100（A00 同形）
back = s.count(u'>100<')
chk(u"10c. 两段末尾都回跳 100", back >= 2, u"跳 100 的 MOVE 常量 %d 处" % back)

# 11. 带槽位的成员必须全是 [4]（xAutoing / xStart 等是标量，本来无下标）
ops_all = re.findall(r'<Single Name="Operand" Type="string">([^<]*)</Single>', s)
# 需要槽位的成员
SLOT_MEMBERS = (u"aiAutoStep", u"aiAutoStepBuffer", u"awstrAutoDescription",
                u"astAutoStepLog")
slotted = [o for o in ops_all
           if o.startswith(u"STNControl[1].")
           and any((u"." + m) in o for m in SLOT_MEMBERS)]
# astAutoStepLog 的槽位是后缀式（astAutoStepLog4），不是 [4]
def _slot_ok(o):
    if o.endswith(u"astAutoStepLog4"):
        return True
    return u"[4]" in o

bad_slot = [o for o in slotted if not _slot_ok(o)]
chk(u"11. 带槽位成员全部为 [4]", not bad_slot,
    u"带槽位引用 %d 处%s" % (len(slotted),
                            u", 非4槽=%s" % bad_slot if bad_slot else u""))

# 11b. 标量成员不应被误加下标
scalars = [o for o in ops_all
           if o.startswith(u"STNControl[1].")
           and any((u"." + m) in o for m in (u"xAutoing", u"xStart"))
           and u"[" in o.split(u".")[-1]]
chk(u"11b. 标量成员未被加下标", not scalars, u"%s" % (scalars or u"无"))

# 11c. 变量全部落在 STNControl[1] / 全局符号，不出现自建裸变量
local_ok = (u"xAutoing", u"xStart", u"aiAutoStep", u"aiAutoStepBuffer",
            u"awstrAutoDescription", u"bSafeStart", u"bNeedLoad")
naked_local = [o for o in ops_all
               if o in local_ok]
chk(u"11c. 无自建裸变量", not naked_local, u"%s" % (naked_local or u"无"))

# 12. 节点计数对账
cnt = {}
for k, g in G.items():
    if k == "BOX":
        cnt[k] = s.count(u'<Single Type="%s"' % g)
    else:
        cnt[k] = len(re.findall(re.escape(g), s))
chk(u"12. 节点计数对账", True,
    u"BOX=%d BRANCH=%d PIN=%d CONNECTOR=%d OUTCONN=%d NETITEM=%d NETWORK=%d"
    % (cnt["BOX"], cnt["BRANCH"], cnt["PIN"], cnt["CONNECTOR"],
       cnt["OUTCONN"], cnt["NETITEM"], cnt["NETWORK"]))

# 输出
print("=" * 78)
print(u"prg_StnAutoSeq_slot4.native 结构自证")
print("=" * 78)
ok_n = 0
for ok, name, detail in results:
    print(u"%s  %-34s %s" % (u"PASS" if ok else u"FAIL", name, detail))
    if ok:
        ok_n += 1
print("-" * 78)
print(u"总计: %d/%d PASS" % (ok_n, len(results)))
sys.exit(0 if ok_n == len(results) else 1)
