"""成员 6 验收测试：预设、输入归零、真值表联动。

放进仓库 tests/ 后可直接运行：
    python -m unittest discover -s tests
"""

import tkinter as tk
import unittest

from app import LogicGateApp, PRESETS


class Member6AcceptanceTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"Tk 无法打开窗口：{error}")
        self.addCleanup(self._destroy_root)
        self.app = LogicGateApp(self.root)
        # Member 6 cares about values, not the auto-scroll animation.
        self.app._reveal_current_row = lambda *args, **kwargs: None
        self.root.update()

    def _destroy_root(self):
        # Cancel the app's pending after_idle scroll before destroying Tk.
        try:
            for after_id in self.root.tk.splitlist(self.root.tk.call("after", "info")):
                script = str(self.root.tk.call("after", "info", after_id))
                if "scroll_to_row" in script:
                    self.root.after_cancel(after_id)
            self.root.update_idletasks()
            self.root.update()
        except tk.TclError:
            pass
        self.root.destroy()

    def load_preset(self, name):
        self.app.preset.set(name)
        self.app._select_preset(None)
        self.root.update()

    def test_all_presets_load_with_correct_rows_and_reset(self):
        """9 个预设：2^n 行、默认全 0、归零后仍全 0。"""
        for name, expression in PRESETS.items():
            with self.subTest(preset=name):
                self.load_preset(name)
                variables = self.app.circuit.variables
                zeros = "0" * len(variables)
                expected = 2 ** len(variables)
                self.assertEqual(self.app.expression.get(), expression)
                self.assertEqual(len(self.app.table.get_children()), expected)
                self.assertEqual(self.app.current_inputs, (0,) * len(variables))
                self.assertEqual(self.app.table.selection(), (zeros,))
                first_output = int(self.app.table.item(zeros, "values")[-1])
                self.assertEqual(self.app.current_evaluation.output, first_output)

                self.app.input_switches[-1].invoke()
                self.root.update()
                self.assertEqual(self.app.current_inputs[-1], 1)

                self.app.reset_inputs()
                self.root.update()
                self.assertEqual(self.app.current_inputs, (0,) * len(variables))
                self.assertEqual(self.app.table.selection(), (zeros,))
                self.assertEqual([switch.value for switch in self.app.input_switches],
                                 [0] * len(variables))
                self.assertEqual(self.app.current_evaluation.output, first_output)

    def test_five_input_has_32_rows_and_truth_table_sets_inputs(self):
        """五输入 32 行；点 11101 能反向设置输入并更新输出。"""
        self.load_preset("五输入电路")
        rows = self.app.table.get_children()
        self.assertEqual(len(rows), 32)
        self.assertEqual((rows[0], rows[-1]), ("00000", "11111"))
        self.assertEqual(len(self.app.input_switches), 5)

        for index in (0, 1, 2):
            self.app.input_switches[index].invoke()
            self.root.update()
        self.assertEqual(self.app.current_inputs, (1, 1, 1, 0, 0))
        self.assertEqual(self.app.table.selection(), ("11100",))
        self.assertEqual(self.app.current_evaluation.output, 0)

        self.app.table.selection_set("11101")
        self.root.update()
        self.assertEqual(self.app.current_inputs, (1, 1, 1, 0, 1))
        self.assertEqual(self.app.current_evaluation.output, 1)
        self.assertEqual([switch.value for switch in self.app.input_switches],
                         [1, 1, 1, 0, 1])

        self.app.reset_inputs()
        self.root.update()
        self.assertEqual(self.app.current_inputs, (0, 0, 0, 0, 0))
        self.assertEqual(self.app.table.selection(), ("00000",))
        self.assertEqual(self.app.current_evaluation.output, 0)

    def test_switching_presets_does_not_keep_old_inputs(self):
        """从五输入切回三输入，不残留 11100 的输入。"""
        self.load_preset("五输入电路")
        for index in (0, 1, 2):
            self.app.input_switches[index].invoke()
        self.root.update()
        self.assertEqual(self.app.current_inputs, (1, 1, 1, 0, 0))

        self.load_preset("三级门电路")
        self.assertEqual(len(self.app.table.get_children()), 8)
        self.assertEqual(self.app.current_inputs, (0, 0, 0))
        self.assertEqual(self.app.table.selection(), ("000",))
        self.assertEqual([switch.value for switch in self.app.input_switches], [0, 0, 0])

        self.load_preset("五输入电路")
        self.assertEqual(self.app.current_inputs, (0, 0, 0, 0, 0))
        self.assertEqual(self.app.table.selection(), ("00000",))

    def test_reset_button_clears_partial_input(self):
        """默认三级门：切 A/B 后归零，输出和选中行同步。"""
        self.assertEqual(self.app.current_inputs, (0, 0, 0))
        self.app.input_switches[0].invoke()
        self.app.input_switches[1].invoke()
        self.root.update()
        self.assertEqual(self.app.current_inputs, (1, 1, 0))
        self.assertEqual(self.app.table.selection(), ("110",))
        self.assertEqual(self.app.current_evaluation.output, 0)

        self.app.reset_inputs()
        self.root.update()
        self.assertEqual(self.app.current_inputs, (0, 0, 0))
        self.assertEqual(self.app.table.selection(), ("000",))
        self.assertEqual(self.app.current_evaluation.output, 0)
        self.assertEqual([switch.value for switch in self.app.input_switches], [0, 0, 0])


if __name__ == "__main__":
    unittest.main()
