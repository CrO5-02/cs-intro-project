"""成员 6 专项审计：9 个预设 + 归零 + 五输入 32 行 + 真值表联动。

在仓库根目录运行：
    python tools/member6_audit.py
"""

import os
import sys
import tkinter as tk

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from app import LogicGateApp, PRESETS  # noqa: E402


def main():
    root = tk.Tk()
    root.update()
    app = LogicGateApp(root)
    root.update()

    checks = []

    def check(name, condition, detail=""):
        checks.append((name, bool(condition), detail))
        print(("PASS" if condition else "FAIL"), name, detail)

    for preset_name, expression in PRESETS.items():
        app.preset.set(preset_name)
        app._select_preset(None)
        root.update()
        n = len(app.circuit.variables)
        expected_rows = 2 ** n
        rows = len(app.table.get_children())
        zeros = "0" * n
        first_output = int(app.table.item(zeros, "values")[-1])
        ok = (
            app.expression.get() == expression
            and rows == expected_rows
            and app.current_inputs == (0,) * n
            and app.table.selection() == (zeros,)
            and app.current_evaluation.output == first_output
            and not app.error.get()
        )
        check("预设 %s" % preset_name, ok,
              "变量=%d 行数=%d/%d 选中=%s Y=%d" % (
                  n, rows, expected_rows, app.table.selection(),
                  app.current_evaluation.output))

        if app.input_switches:
            app.input_switches[-1].invoke()
            root.update()
            switched = app.current_inputs[-1] == 1
            app.reset_inputs()
            root.update()
            reset_ok = (
                app.current_inputs == (0,) * n
                and app.table.selection() == (zeros,)
                and all(switch.value == 0 for switch in app.input_switches)
                and app.current_evaluation.output == first_output
            )
            check("归零 %s" % preset_name, switched and reset_ok,
                  "切换=1 后归零=%s 选中=%s Y=%d" % (
                      app.current_inputs, app.table.selection(),
                      app.current_evaluation.output))

    app.preset.set("五输入电路")
    app._select_preset(None)
    root.update()
    rows = app.table.get_children()
    check("五输入 32 行", len(rows) == 32 and rows[0] == "00000" and rows[-1] == "11111",
          "行数=%d 首=%s 尾=%s" % (len(rows), rows[0], rows[-1]))

    for index in (0, 1, 2):
        app.input_switches[index].invoke()
        root.update()
    check("五输入切到 11100", app.current_inputs == (1, 1, 1, 0, 0)
          and app.table.selection() == ("11100",),
          "输入=%s 选中=%s 输出=%d" % (
              app.current_inputs, app.table.selection(),
              app.current_evaluation.output))

    app.table.selection_set("11101")
    root.update()
    check("点击真值表 11101 回填", app.current_inputs == (1, 1, 1, 0, 1)
          and app.current_evaluation.output == 1,
          "输入=%s 输出=%d" % (
              app.current_inputs, app.current_evaluation.output))

    app.reset_inputs()
    root.update()
    check("五输入归零", app.current_inputs == (0, 0, 0, 0, 0)
          and app.table.selection() == ("00000",)
          and app.current_evaluation.output == 0,
          "输入=%s 选中=%s 输出=%d" % (
              app.current_inputs, app.table.selection(),
              app.current_evaluation.output))

    print("-" * 60)
    passed = sum(1 for _, ok, _ in checks if ok)
    print("合计 %d/%d 项通过" % (passed, len(checks)))
    root.destroy()
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
