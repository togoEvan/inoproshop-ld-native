# -*- coding: utf-8 -*-
# @ipy2
"""把指定 POU 挂进 MainTask 的调用列表（幂等：已挂则跳过）。

参数：ipc/mount_args.json {"names": ["prg_StnAutoSeq"], "task": "MainTask"}
输出：ipc/mount.log + ipc/mount_result.json
"""
import io
import json
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(sys.argv[0]))))
import _base

BASE = _base.resolve_base()
IPC = _base.ensure_ipc(BASE)
LOG = os.path.join(IPC, u"mount.log")
ARGS = os.path.join(IPC, u"mount_args.json")
RESULT = os.path.join(IPC, u"mount_result.json")
_lf = io.open(LOG, "w", encoding="utf-8")


def L(m):
    _lf.write(u"%s\n" % unicode(m))
    _lf.flush()


def dump(res):
    f = io.open(RESULT, "w", encoding="utf-8")
    try:
        f.write(unicode(json.dumps(res, ensure_ascii=False)))
    finally:
        f.close()


def snapshot(t):
    return [unicode(x) for x in t.pous]


try:
    names, task_name = [], u"MainTask"
    if os.path.isfile(ARGS):
        af = io.open(ARGS, "r", encoding="utf-8")
        try:
            d = json.load(af)
            names = d.get("names") or []
            task_name = d.get("task") or u"MainTask"
        finally:
            af.close()
    if not names:
        raise RuntimeError(u"mount_args.json 里没有 names")

    proj = projects.primary
    app = proj.active_application
    tc = None
    for o in app.get_children():
        if unicode(o.get_name()) == u"Task Configuration":
            tc = o
            break
    if tc is None:
        raise RuntimeError(u"没找到 Task Configuration")
    mt = None
    for t in tc.get_children():
        if unicode(t.get_name()) == task_name:
            mt = t
            break
    if mt is None:
        raise RuntimeError(u"没找到任务 %s" % task_name)

    L(u"task=%s before: %s" % (task_name, u", ".join(snapshot(mt))))
    added, skipped = [], []
    for n in names:
        if n in snapshot(mt):
            skipped.append(n)
            L(u"SKIP %s 已在调用列表" % n)
            continue
        ok = False
        for how in (u"add", u"insert"):
            try:
                if how == u"add":
                    mt.pous.add(n)
                else:
                    mt.pous.insert(len(mt.pous), n)
                if n in snapshot(mt):
                    added.append(n)
                    L(u"ADD  %s ok (via %s)" % (n, how))
                    ok = True
                    break
                L(u"ADD  %s via %s 返回但未生效" % (n, how))
            except Exception, e:
                L(u"ERR  %s via %s : %s" % (n, how, unicode(e)[:200]))
        if not ok:
            L(u"FAIL %s 未能挂入" % n)
    L(u"after: %s" % u", ".join(snapshot(mt)))
    proj.save()
    L(u"saved")
    dump({"ok": True, "added": added, "skipped": skipped,
          "pous": snapshot(mt)})
except Exception, e:
    L(u"FATAL %s\n%s" % (e, traceback.format_exc()))
    dump({"ok": False, "fatal": unicode(e)})

L(u"=== done ===")
_lf.close()
