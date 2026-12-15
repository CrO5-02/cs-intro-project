import unittest

from evaluator import build_truth_table
from expr_parser import MAX_GATES, parse_expression
from gate_builder import GateBuilder


class GateBuilderTests(unittest.TestCase):
    def outputs(self, expression):
        return [row.output for row in build_truth_table(parse_expression(expression))]

    def test_all_seven_gate_types(self):
        expected = {
            "AND": [0, 0, 0, 1], "OR": [0, 1, 1, 1], "NOT": [1, 0],
            "NAND": [1, 1, 1, 0], "NOR": [1, 0, 0, 0],
            "XOR": [0, 1, 1, 0], "XNOR": [1, 0, 0, 1],
        }
        for kind, expected_values in expected.items():
            with self.subTest(kind=kind):
                builder = GateBuilder()
                args = ("A",) if kind == "NOT" else ("A", "B")
                self.assertEqual(self.outputs(builder.add(kind, *args)), expected_values)

    def test_composed_steps_keep_precedence(self):
        builder = GateBuilder()
        self.assertEqual(builder.add("OR", "A", "B"), "A|B")
        expr = builder.add("AND", "步骤 1", "C")
        self.assertEqual(expr, "(A|B)&C")
        self.assertEqual(self.outputs(expr), [0, 0, 0, 1, 0, 1, 0, 1])
        self.assertEqual(builder.expression_at(0), "A|B")

    def test_nested_not_and_repeated_operand(self):
        builder = GateBuilder()
        builder.add("XOR", "A", "B")
        expr = builder.add("NOT", "步骤 1")
        self.assertEqual(self.outputs(expr), [1, 0, 0, 1])
        expr = builder.add("AND", "步骤 1", "步骤 1")
        self.assertEqual(self.outputs(expr), [0, 1, 1, 0])

    def test_bad_input_does_not_add_step(self):
        builder = GateBuilder()
        for args in (("NOT", "A", "B"), ("AND", "A"), ("OR", "步骤 1", "A"), ("OR", "A", "Z")):
            with self.subTest(args=args), self.assertRaises(ValueError):
                builder.add(*args)
        self.assertEqual(builder.steps, [])

    def test_builder_limits_match_parser(self):
        builder = GateBuilder()
        source = "A"
        for idx in range(1, MAX_GATES + 1):
            builder.add("NOT", source)
            source = f"步骤 {idx}"
        with self.assertRaises(ValueError):
            builder.add("NOT", source)
        self.assertEqual(len(builder.steps), MAX_GATES)

        builder = GateBuilder()
        builder.add("AND", "A", "B")
        builder.add("AND", "步骤 1", "步骤 1")
        builder.add("AND", "步骤 2", "步骤 2")
        with self.assertRaises(ValueError):
            builder.add("AND", "步骤 3", "步骤 3")
        self.assertEqual(len(builder.steps), 3)


class GateBuilderDesktopTests(unittest.TestCase):
    def test_from_main_window_to_circuit_and_truth_table(self):
        import tkinter as tk
        from tkinter import ttk
        from app import LogicGateApp
        from gate_builder import GateBuilderDialog

        try:
            root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"Tk 桌面不可用：{error}")
        self.addCleanup(root.destroy)
        app = LogicGateApp(root)
        root.update()

        def widgets(parent):
            for child in parent.winfo_children():
                yield child
                yield from widgets(child)

        open_button = next(w for w in widgets(root)
                           if isinstance(w, ttk.Button) and w.cget("text") == "逆向搭建")
        open_button.invoke()
        dialog = next(w for w in root.winfo_children() if isinstance(w, GateBuilderDialog))
        self.assertEqual(str(dialog.show.cget("state")), "disabled")
        dialog.add_button.invoke()
        self.assertEqual(dialog.preview.get(), "当前选择：A&B")
        dialog.kind.set("NOT · 非门")
        dialog.kind.event_generate("<<ComboboxSelected>>")
        root.update()
        self.assertEqual(str(dialog.right.cget("state")), "disabled")
        dialog.kind.set("OR · 或门")
        dialog.kind.event_generate("<<ComboboxSelected>>")
        root.update()
        dialog.right.set("C")
        dialog.add_button.invoke()
        self.assertEqual(dialog.preview.get(), "当前选择：(A&B)|C")
        dialog.show.invoke()
        root.update()

        self.assertEqual(app.expression.get(), "(A&B)|C")
        self.assertEqual([g.kind for g in app.circuit.gates], ["AND", "OR"])
        self.assertEqual(len(app.table.get_children()), 8)
        for iid, output in (("100", 0), ("110", 1)):
            app.table.selection_set(iid)
            root.update()
            self.assertEqual(app.current_inputs, tuple(map(int, iid)))
            self.assertEqual(app.current_evaluation.output, output)

        open_button.invoke()
        dialog = next(w for w in root.winfo_children() if isinstance(w, GateBuilderDialog))
        dialog.undo.invoke()
        self.assertEqual(dialog.preview.get(), "当前选择：A&B")
        dialog.destroy()
