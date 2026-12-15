import tkinter as tk
import unittest

from app import LogicGateApp, PRESETS
from circuit_view import HIGH, LOW
from gate_art import LAMP_LIT_CENTER


class DesktopIntegrationTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"Tk 无法打开窗口：{error}")
        self.addCleanup(self.root.destroy)
        self.addCleanup(self.root.update_idletasks)
        self.app = LogicGateApp(self.root)
        # 直接点击表格的用例要求双栏可见，独立的窄窗口用例会主动切换页签。
        width, height = self.app.px(1280), self.app.px(790)
        self.root.maxsize(max(width, self.root.maxsize()[0]), max(height, self.root.maxsize()[1]))
        self.root.geometry(f"{width}x{height}+0+0")
        self.root.update()

    def generate(self, expression):
        self.app.expression.set(expression)
        self.app.generate()
        self.root.update()

    def click_row(self, row_id):
        position = self.app.table.bbox(row_id)
        self.assertTrue(position, f"表格行 {row_id} 应处于可见范围")
        x, y, width, height = position
        for event in ("<Button-1>", "<ButtonRelease-1>"):
            self.app.table.event_generate(event, x=x + width // 2, y=y + height // 2)
        self.root.update()

    def step_formulas(self):
        canvas = self.app.steps.canvas
        return [canvas.itemcget(item, "text") for item in canvas.find_withtag("step_formula")]

    def lamp_center(self):
        canvas = self.app.circuit_view.canvas
        photo = canvas.itemcget("lamp_image", "image")
        center = int(canvas.tk.call("image", "width", photo)) // 2
        return tuple(map(int, canvas.tk.call(photo, "get", center, center)))

    def assert_circuit_fits(self):
        canvas = self.app.circuit_view.canvas
        x1, y1, x2, y2 = canvas.bbox("all")
        self.assertGreaterEqual(x1, 0)
        self.assertGreaterEqual(y1, 0)
        self.assertLessEqual(x2, canvas.winfo_width())
        self.assertLessEqual(y2, canvas.winfo_height())
        self.assertEqual(canvas.cget("yscrollcommand"), "")

    def test_default_switches_table_and_chart_stay_in_sync(self):
        self.assertEqual(len(self.app.table.get_children()), 8)
        self.assertEqual(self.app.table.selection(), ("000",))
        canvas = self.app.circuit_view.canvas
        self.assert_circuit_fits()
        self.assertEqual(canvas.itemcget("lamp_label", "text"), "Y = 0 · 灭")
        self.assertEqual(self.lamp_center(), tuple(bytes.fromhex(LOW[1:])))
        items = canvas.find_all()
        for index, row, signals in ((0, "100", (1, 1, 1)), (1, "110", (0, 0, 0))):
            switch = self.app.input_switches[index]
            switch.event_generate("<Button-1>", x=switch.winfo_width() // 2, y=switch.winfo_height() // 2)
            self.root.update()
            self.assertEqual(self.app.table.selection(), (row,))
            self.assertEqual(tuple(self.app.current_evaluation.gate_outputs.values()), signals)
            self.assertEqual(canvas.itemcget("wire_Y", "fill"), HIGH if signals[-1] else LOW)
            lamp_color = LAMP_LIT_CENTER if signals[-1] else LOW
            self.assertEqual(self.lamp_center(), tuple(bytes.fromhex(lamp_color[1:])))
        self.click_row("111")
        self.assertEqual(self.app.current_inputs, (1, 1, 1))
        self.assertEqual([switch.value for switch in self.app.input_switches], [1, 1, 1])
        self.assertEqual(canvas.itemcget("lamp_label", "text"), "Y = 1 · 亮")
        self.assertIn("Y = S2(0) | C(1) = 1", self.step_formulas())
        steps_canvas = self.app.steps.canvas
        placements = [steps_canvas.coords(item) for item in steps_canvas.find_withtag("step_formula")]
        self.assertEqual(len({y for _, y in placements}), 1)
        self.assertTrue(all(left[0] < right[0] for left, right in zip(placements, placements[1:])))
        self.assertEqual(canvas.find_all(), items)
        self.generate(PRESETS["三级门电路"])
        self.assertEqual(self.app.table.selection(), ("000",))
        self.assertEqual(canvas.find_all(), items)

    def test_repeated_variable_branches_change_together(self):
        self.generate("A | (A & B)")
        canvas = self.app.circuit_view.canvas
        segments = canvas.find_withtag("wire_A")
        self.assertTrue(any(canvas.type(item) == "oval" for item in segments[1:]))
        self.assertTrue(all(canvas.itemcget(item, "fill") == LOW for item in segments))
        self.app.input_switches[0].invoke()
        self.assertTrue(all(canvas.itemcget(item, "fill") == HIGH for item in segments))
        labels = canvas.find_withtag("bit_A")
        self.assertTrue(labels)
        self.assertTrue(all(canvas.itemcget(item, "text") == "1" for item in labels))

    def test_invalid_draft_leaves_previous_circuit_operable(self):
        self.click_row("111")
        circuit = self.app.circuit
        for expression, message in (
            ("A &", "缺少操作数"),
            ("(A | B", "缺少右括号"),
            ("A + B", "不受支持"),
            ("F & A", "未知变量"),
            ("!!!!!!!!(A & B)", "门数量上限"),
            ("XOR(A)", "两个参数"),
            ("NOR(A B)", "逗号"),
            ("NAND(A, B, C)", "多余的参数"),
        ):
            with self.subTest(expression=expression):
                self.generate(expression)
                self.assertIn(message, self.app.error.get())
                self.assertIs(self.app.circuit, circuit)
                self.assertEqual(self.app.table.selection(), ("111",))
        self.app.reset_inputs()
        self.root.update()
        self.assertEqual(self.app.table.selection(), ("000",))
        self.assertEqual(self.app.current_inputs, (0, 0, 0))
        self.assertEqual(self.app.current_evaluation.output, 0)
        self.assertEqual(self.app.expression.get(), "NAND(A, B, C)")
        self.assertIn(PRESETS["三级门电路"], self.app.active_expression.get())

    def test_gate_symbols_and_xor_comparison(self):
        canvas = self.app.circuit_view.canvas
        for expression, bubble, arc, expected in (
            ("NAND(A, B)", True, False, [1, 1, 1, 0]),
            ("NOR(A, B)", True, False, [1, 0, 0, 0]),
            ("XOR(A, B)", False, True, [0, 1, 1, 0]),
            ("XNOR(A, B)", True, True, [1, 0, 0, 1]),
        ):
            with self.subTest(expression=expression):
                self.generate(expression)
                self.assertEqual(len(self.app.circuit.gates), 1)
                symbols = canvas.find_withtag("gate_symbol")
                self.assertEqual(len(symbols), 1)
                self.assertTrue(canvas.itemcget(symbols[0], "image"))
                self.assertEqual(canvas.find_withtag("gate_inversion"), symbols if bubble else ())
                self.assertEqual(canvas.find_withtag("gate_xor_arc"), symbols if arc else ())
                self.assertEqual([self.app.table.item(row, "values")[-1]
                                  for row in self.app.table.get_children()], list(map(str, expected)))
                self.click_row("01")
                self.assertEqual(self.app.current_evaluation.output, expected[1])

    def test_column_order_and_five_input_auto_scroll(self):
        self.generate("(A | B) & (D | E)")
        self.assertEqual(self.app.table["columns"], ("A", "B", "D", "E", "Y"))
        self.assertEqual(len(self.app.table.get_children()), 16)
        self.app.table.see("1001")
        self.root.update()
        self.click_row("1001")
        self.assertEqual(self.app.current_evaluation.output, 1)

        self.app.preset.set("五输入电路")
        self.app._select_preset(None)
        self.root.update()
        rows = self.app.table.get_children()
        self.assertEqual((len(rows), rows[0], rows[-1]), (32, "00000", "11111"))
        self.assertEqual(len(self.app.input_switches), 5)
        self.assertEqual(self.app.current_inputs, (0, 0, 0, 0, 0))
        self.assertFalse(self.app.table.bbox("11100"))
        for index in (0, 1, 2):
            self.app.input_switches[index].invoke()
            self.root.update()
        self.assertEqual(self.app.table.selection(), ("11100",))
        self.assertTrue(self.app.table.bbox("11100"))
        self.assertGreater(self.app.table.yview()[0], 0)
        self.assertEqual(self.app.current_evaluation.output, 0)
        self.click_row("11101")
        self.assertEqual(self.app.current_inputs, (1, 1, 1, 0, 1))
        self.assertEqual(self.app.current_evaluation.output, 1)

    def test_nested_and_repeated_input_presets(self):
        self.generate("XNOR(NAND(A, B), C)")
        for row, expected in (("110", 1), ("111", 0)):
            self.click_row(row)
            self.assertEqual(self.app.current_evaluation.gate_outputs, {"S1": 0, "Y": expected})
        for expression in ("NAND(A, A)", "!A"):
            self.generate(expression)
            self.assertEqual(len(self.app.input_switches), 1)
            self.assertEqual(self.app.table.get_children(), ("0", "1"))
            self.assertEqual(self.app.current_evaluation.output, 1)
            self.click_row("1")
            self.assertEqual(self.app.current_evaluation.output, 0)

    def test_direct_output_and_zoomable_eight_gate_chain(self):
        self.generate("E")
        self.click_row("1")
        self.assertEqual(self.step_formulas(), ["Y = E = 1"])
        view = self.app.circuit_view
        canvas = view.canvas
        initial = canvas.bbox("all")
        view.zoom(-1)
        smaller = canvas.bbox("all")
        self.assertLess(smaller[2] - smaller[0], initial[2] - initial[0])
        self.assert_circuit_fits()

        self.root.geometry("790x620")
        self.generate("!!!!!!!!A")
        self.assert_circuit_fits()
        fitted = canvas.bbox("all")
        canvas.event_generate("<MouseWheel>", delta=120, x=10, y=10)
        enlarged = canvas.bbox("all")
        self.assertGreater(enlarged[2] - enlarged[0], fitted[2] - fitted[0])
        self.assert_circuit_fits()
        self.assertAlmostEqual(enlarged[0] + enlarged[2], fitted[0] + fitted[2], delta=4)
        self.assertAlmostEqual(enlarged[1] + enlarged[3], fitted[1] + fitted[3], delta=4)
        view.zoom(12)
        self.assertEqual(canvas.bbox("all"), enlarged)
        canvas.event_generate("<MouseWheel>", delta=-120, x=canvas.winfo_width() - 1, y=10)
        reduced = canvas.bbox("all")
        self.assertLess(reduced[2] - reduced[0], enlarged[2] - enlarged[0])
        self.assert_circuit_fits()
        view.fit()
        self.assertEqual(canvas.bbox("all"), fitted)
        self.assert_circuit_fits()
        self.assertEqual(canvas.itemcget("lamp_label", "text"), "Y = 0 · 灭")
        steps_canvas = self.app.steps.canvas
        self.assertEqual(len(self.step_formulas()), 8)
        self.assertLess(steps_canvas.xview()[1], 1)
        steps_canvas.event_generate("<MouseWheel>", delta=-120)
        self.assertGreater(steps_canvas.xview()[0], 0)
        steps_canvas.xview_moveto(1)
        self.assertEqual(steps_canvas.xview()[1], 1)

    def test_panel_sizes_survive_long_expressions_and_narrow_windows(self):
        self.root.geometry(f"{self.app.px(1240)}x{self.app.px(790)}")
        self.root.update()
        if self.app._single_board:
            self.skipTest("当前桌面宽度不足以检查并排布局")
        canvas = self.app.circuit_view.canvas
        canvas_height = canvas.winfo_height()
        table_width = self.app.table.winfo_width()
        expression = "!!!!!!((A | B) & C)".replace(" | ", " " * 22 + "|" + " " * 22)
        self.generate(expression)
        self.assertEqual(len(self.app.circuit.gates), 8)
        self.assertGreaterEqual(canvas.winfo_height(), canvas_height - self.app.px(14))
        self.generate(PRESETS["五输入电路"])
        self.assertAlmostEqual(self.app.table.winfo_width(), table_width, delta=self.app.px(8))
        for index in (0, 1, 2):
            self.app.input_switches[index].invoke()
        self.root.update()
        self.root.geometry(f"{self.app.px(800)}x{self.app.px(680)}")
        self.root.update()
        self.assertTrue(canvas.winfo_ismapped())
        self.assertGreaterEqual(canvas.winfo_width(), self.app.px(525))
        self.app.tab_buttons["truth"].invoke()
        self.root.update()
        self.assertTrue(self.app.table.winfo_ismapped())
        self.assertGreaterEqual(self.app.table.winfo_width(), self.app.px(525))
        self.assertTrue(self.app.table.bbox("11100"))
        self.app.table.see("11101")
        self.click_row("11101")
        self.app.tab_buttons["diagram"].invoke()
        self.root.update()
        self.assertEqual([switch.value for switch in self.app.input_switches], [1, 1, 1, 0, 1])
        self.assertEqual(self.app.table.selection(), ("11101",))
        self.assert_circuit_fits()
        self.generate("XNOR(!(A & B), ((C & D) | E) & !(A | C))")
        self.assertEqual(len(self.app.circuit.gates), 8)
        self.assert_circuit_fits()
