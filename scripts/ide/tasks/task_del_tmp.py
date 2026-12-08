# @ipy2
import io


def main():
    app = projects.primary.active_application
    log = []

    def kids():
        try:
            return app.get_children()
        except Exception as e:
            log.append(u"get_children fail: %s" % e)
            return []

    for k in kids():
        try:
            n = k.get_name()
        except Exception:
            continue
        if n in ("prg_TestCylMachine", "prg_TestCylMachine_old_tmp",
                 "prg_CylMachineST"):
            log.append(u"remove %s" % n)
            try:
                k.remove()
            except Exception as e:
                log.append(u"  fail: %s" % e)

    f = io.open(r"D:\小艺Work工作空间\20261126162921\test_out\del_log.txt", "w", encoding="utf-8")
    f.write(u"\n".join(log))
    f.close()


main()
