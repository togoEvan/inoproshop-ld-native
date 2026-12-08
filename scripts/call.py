# -*- coding: utf-8 -*-
# @py3
"""bridge 调用包装器：避免 bash 里转义中文路径与反斜杠。

用法：
  python call.py eval_file path=<脚本绝对路径>
  python call.py ping
  python call.py <action> key=value key2=value2

值若是 JSON 字面量（{...} / [...] / true / false / 数字）会自动解析，否则按字符串。
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(sys.argv[0]))
sys.path.insert(0, HERE)
import bridge


def parse(v):
    s = v.strip()
    if s and s[0] in "[{":
        try:
            return json.loads(s)
        except Exception:
            return v
    if s in ("true", "false", "null"):
        return json.loads(s)
    try:
        return int(s)
    except Exception:
        pass
    try:
        return float(s)
    except Exception:
        return v


def main():
    if len(sys.argv) < 2:
        print("usage: call.py <action> [key=value ...]")
        return 1
    act = sys.argv[1]
    kw = {}
    for a in sys.argv[2:]:
        if "=" not in a:
            print("bad arg (need key=value): %s" % a)
            return 1
        k, v = a.split("=", 1)
        kw[k] = parse(v)
    try:
        r = bridge.call(act, **kw)
    except bridge.BridgeError as e:
        r = e.as_dict()
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
