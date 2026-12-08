# -*- coding: utf-8 -*-
# @ipy2
"""探测 ScriptPouObjectList 可用方法，找出添加 POU 的正确 API。"""
import io
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(sys.argv[0]))))
import _base

BASE = _base.resolve_base()
IPC = _base.ensure_ipc(BASE)
LOG = os.path.join(IPC, u"probe_pous.log")
_lf = io.open(LOG, "w", encoding="utf-8")


def L(m):
    _lf.write(u"%s\n" % unicode(m))
    _lf.flush()


try:
    app = projects.primary.active_application
    tc = None
    for o in app.get_children():
        if unicode(o.get_name()) == u"Task Configuration":
            tc = o
            break
    mt = None
    for t in tc.get_children():
        if unicode(t.get_name()) == u"MainTask":
            mt = t
            break
    L(u"task=%s" % unicode(mt.get_name()))
    p = mt.pous
    L(u"type=%s" % unicode(type(p)))
    L(u"dir=%s" % u", ".join(sorted([x for x in dir(p) if not x.startswith(u"_")])))
    L(u"current=%s" % u", ".join([unicode(x) for x in p]))
    L(u"len=%d" % len(p))
except Exception, e:
    L(u"FATAL %s\n%s" % (e, traceback.format_exc()))

L(u"=== done ===")
_lf.close()
