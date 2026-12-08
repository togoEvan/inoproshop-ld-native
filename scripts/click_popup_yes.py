# @py3
# -*- coding: utf-8 -*-
"""点掉 InoProShop 的「导出的文件已经存在，是否希望替换？」模态框：点「是(&Y)」。

和 click_overwrite_all.py 的区别（别混用）：
    导出覆盖框：Static「导出的文件已经存在…是否希望替换？」 + Button 是(&Y) / 否(&N)
    导入覆盖框：Static「已经存在」                          + Button 全部(&A) / 确定
本脚本认「是否希望替换」并点「是」，导出场景专用。

只用 SendMessageW(BM_CLICK)，不动鼠标、不抢焦点。

用法：
    python click_popup_yes.py            # 点一次（清掉当前这一个）
    python click_popup_yes.py --watch    # 持续点，直到没有框（适合批量导出正在跑）
"""
import ctypes
import sys
import time

u = ctypes.windll.user32
BM_CLICK = 0x00F5
TEXT_KEY = u"是否希望替换"


def _kids(h):
    res = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(k, l):
        b = ctypes.create_unicode_buffer(1024)
        u.GetWindowTextW(k, b, 1024)
        c = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(k, c, 64)
        res.append((k, c.value, b.value))
        return True

    u.EnumChildWindows(h, cb, None)
    return res


def find_yes():
    """返回当前所有导出覆盖框的「是」按钮句柄。"""
    hits = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(h, l):
        c = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(h, c, 64)
        if c.value != "#32770" or not u.IsWindowVisible(h):
            return True
        kids = _kids(h)
        if not any(TEXT_KEY in t for _, _, t in kids):
            return True
        for k, cls, t in kids:
            tt = (t or "").replace(u"&", u"").replace(u"(", u"").replace(u")", u"")
            if cls == "Button" and tt.startswith(u"是"):
                hits.append(k)
        return True

    u.EnumWindows(cb, None)
    return hits


def click_once(verbose=True):
    n = 0
    for h in find_yes():
        u.SendMessageW(h, BM_CLICK, 0, 0)
        n += 1
    if verbose:
        print("clicked 是 x %d" % n)
    return n


def watch(max_seconds=600, idle_stop=3.0):
    """持续点，连续 idle_stop 秒没有框就收工。"""
    t0 = time.time()
    n = 0
    idle = 0.0
    while time.time() - t0 < max_seconds:
        if click_once(verbose=False):
            n += 1
            idle = 0.0
            time.sleep(0.08)
        else:
            idle += 0.2
            time.sleep(0.2)
            if idle > idle_stop:
                break
    print("clicked 是 x %d in %.1fs" % (n, time.time() - t0))
    return n


if __name__ == "__main__":
    if "--watch" in sys.argv:
        watch()
    else:
        sys.exit(0 if click_once() else 1)
