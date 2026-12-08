# @ipy2
import io
import sys


def main():
    app = projects.primary.active_application
    names = []

    def walk(o, path, d=0):
        if d > 3:
            return
        try:
            kids = o.get_children()
        except Exception:
            return
        for k in kids:
            try:
                n = k.get_name()
            except Exception:
                continue
            names.append(path + "/" + n)
            walk(k, path + "/" + n, d + 1)

    walk(app, "")
    hits = [x for x in names if "Cylinder" in x or "FC_" in x]
    f = io.open(r"D:\小艺Work工作空间\20261126162921\test_out\fc_list.txt", "w", encoding="utf-8")
    f.write(u"\n".join(hits))
    f.close()
    f2 = io.open(r"D:\小艺Work工作空间\20261126162921\test_out\all_names.txt", "w", encoding="utf-8")
    f2.write(u"\n".join(names))
    f2.close()


main()
