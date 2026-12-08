# -*- coding: utf-8 -*-
# @ipy2
"""打开指定 POU 的编辑器并切到 LD 图形视图，供截图检查。

参数（ipc/open_editor_args.json）：
  {"name": "prg_StnAutoSeq", "network": 23}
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
ARGS = os.path.join(IPC, u"open_editor_args.json")
_lf = io.open(os.path.join(IPC, u"open_editor.log"), "w", encoding="utf-8")


def L(m):
    _lf.write(u"%s\n" % unicode(m))
    _lf.flush()


try:
    _af = io.open(ARGS, "r", encoding="utf-8")
    try:
        a = json.load(_af)
    finally:
        _af.close()
    name = a.get("name")
    net = a.get("network")
    L(u"args: name=%s network=%s" % (name, net))

    app = projects.primary.active_application
    obj = None
    for o in app.get_children():
        if unicode(o.get_name()) == name:
            obj = o
            break
    if obj is None:
        raise RuntimeError(u"找不到对象 %s" % name)
    L(u"found object: %s" % unicode(obj.get_name()))

    # 打开编辑器
    obj.open()
    L(u"opened")
    ed = obj.get_editor()
    L(u"editor: %r" % unicode(ed))

    # 试切语言/视图
    for attr in ("set_language", "set_view_language", "switch_language"):
        if hasattr(ed, attr):
            try:
                getattr(ed, attr)(u"LD")
                L(u"%s(LD) ok" % attr)
            except Exception, e:
                L(u"%s(LD) ERR %s" % (attr, unicode(e)[:120]))

    # 定位网络
    if net:
        try:
            ed.select_network(int(net) - 1)
            L(u"select_network(%s) ok" % net)
        except Exception, e:
            L(u"select_network ERR %s" % unicode(e)[:160])

    L(u"=== done ===")
except Exception, e:
    L(u"FATAL %s\n%s" % (e, traceback.format_exc()))

_lf.close()
