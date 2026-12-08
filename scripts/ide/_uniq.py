# -*- coding: utf-8 -*-
# @ipy2
# =====================================================================
#  导出文件名唯一化（IronPython 2.7，IDE 内运行）
#
#  InoProShop 的 export_native(path) 在目标文件已存在时会弹模态框：
#      「导出的文件已经存在：… 是否希望替换？」（是(&Y) / 否(&N)）
#  无人值守场景会卡死；批量循环里对同一个文件名导出会弹到天荒地老。
#
#  铁律：export_native 的路径必须每轮唯一。用 uniq() 生成。
#
#  用法：
#      import _uniq
#      p = _uniq.uniq(IPC, u"scan")          # -> IPC/scan_20261208_093512_1.native
#      obj.export_native(p)
# =====================================================================
import os
import time

_SEQ = [0]


def _safe(name):
    s = u"%s" % (name or u"obj")
    for ch in u'\\/:*?"<>|':
        s = s.replace(ch, u"_")
    return s[:60]


def uniq(folder, tag=u"exp", ext=u".native"):
    """生成一个当前必然不存在的路径：<folder>/<tag>_<时间戳>_<序号>.native"""
    _SEQ[0] += 1
    base = u"%s_%s_%d" % (_safe(tag), time.strftime(u"%Y%m%d_%H%M%S"), _SEQ[0])
    p = os.path.join(folder, base + ext)
    n = 1
    while os.path.exists(p):
        n += 1
        p = os.path.join(folder, u"%s_r%d%s" % (base, n, ext))
    return p


def fresh(folder, tag=u"tmp", ext=u".native"):
    """固定路径 + 先删再给：适合循环里反复导出同一批对象（不堆垃圾文件）。

    只要目标不存在，export_native 就不会弹覆盖框。
    """
    p = os.path.join(folder, _safe(tag) + ext)
    try:
        if os.path.exists(p):
            os.remove(p)
    except Exception:
        # 删不掉就退回唯一名，宁可有垃圾文件也不能弹框
        return uniq(folder, tag, ext)
    return p


def export(obj, folder, tag=u"exp", ext=u".native"):
    """导出到唯一路径，返回路径；失败返回 None（不抛异常）。"""
    p = uniq(folder, tag, ext)
    try:
        obj.export_native(p)
        return p
    except Exception:
        return None


def silence_prompts():
    """可选兜底：把 IDE 的提示改为「只记日志、不弹框」。

    注意：这是**会话级**设置，会影响 IDE 里其它脚本和人工操作期间的提示，
    只在完全无人值守的批处理脚本里用，用完不要依赖它恢复。
    首选做法仍然是文件名唯一（uniq/fresh）。
    """
    try:
        import System
        system.prompt_handling = System.Enum.Parse(
            System.Type.GetType(
                u"_3S.CoDeSys.ScriptEngine.BasicFunctionality.PromptHandling, ScriptEngine"),
            u"LogSimplePrompts")
        system.process_messageloop()
        return True
    except Exception:
        return False
