import unittest

from evaluator import build_truth_table
from expr_parser import parse_expression
from gate_builder import Board


class BoardTests(unittest.TestCase):
    def test_seven_gates(self):
        expected = {
            "AND": [0, 0, 0, 1], "OR": [0, 1, 1, 1], "NOT": [1, 0],
            "NAND": [1, 1, 1, 0], "NOR": [1, 0, 0, 0],
            "XOR": [0, 1, 1, 0], "XNOR": [1, 0, 0, 1],
        }
        for kind, values in expected.items():
            with self.subTest(kind=kind):
                b = Board()
                i = b.add(kind, 250, 100)
                b.connect("A", (i, 0))
                if kind != "NOT":
                    b.connect("B", (i, 1))
                b.connect(i, ("Y", 0))
                self.assertEqual([r.output for r in build_truth_table(parse_expression(b.expression()))], values)

    def test_two_stage_circuit_and_routes(self):
        b = Board()
        a = b.add("AND", 240, 100)
        o = b.add("OR", 450, 210)
        b.connect("A", (a, 0))
        b.connect("B", (a, 1))
        b.connect(a, (o, 0))
        b.connect("C", (o, 1))
        b.connect(o, ("Y", 0))
        self.assertEqual(b.expression(), "(A&B)|C")
        used = set()
        for wire in b.paths.values():
            self.assertFalse(used.intersection(wire))
            used.update(wire)
            for x, y in wire:
                self.assertFalse(any(abs(x-n.x) <= 40 and n.y-30 <= y <= n.y+30
                                     for n in b.nodes.values()))
        for row in build_truth_table(parse_expression(b.expression())):
            a0, b0, c0 = row.inputs
            self.assertEqual(row.output, (a0 & b0) | c0)

    def test_shared_chain_round_trip(self):
        b = Board()
        previous = "C"
        for kind, x in zip(("NOT", "AND", "OR", "AND"), (150, 310, 470, 630)):
            node = b.add(kind, x, 220)
            for pin in range(b.nodes[node].arity):
                b.connect(previous, (node, pin))
            previous = node
        b.connect(previous, ("Y", 0))
        self.assertEqual(b.expression(), "S1=!C; S2=S1&S1; S3=S2|S2; Y=S3&S3")
        circuit = parse_expression(b.expression())
        self.assertEqual(len(circuit.gates), 4)
        self.assertEqual([r.output for r in build_truth_table(circuit)], [1, 0])

    def test_separate_gates_and_shared_signal(self):
        b = Board()
        a = b.add("NOT", 200, 120)
        d = b.add("NOT", 200, 300)
        out = b.add("XOR", 500, 200)
        b.connect("C", (a, 0))
        b.connect("C", (d, 0))
        b.connect(a, (out, 0))
        b.connect(d, (out, 1))
        b.connect(out, ("Y", 0))
        self.assertEqual(b.expression(), "XOR(!C,!C)")
        self.assertEqual(len(parse_expression(b.expression()).gates), 3)
        b.connect(a, (out, 1))
        self.assertEqual(len(parse_expression(b.expression()).gates), 2)

    def test_definitions_limits_and_invalid_references(self):
        parts = ["S1=NAND(A,B)"] + [f"S{i}=XNOR(S{i-1},S{i-1})" for i in range(2, 8)]
        circuit = parse_expression("; ".join(parts + ["Y=XOR(S7,S7)"]))
        self.assertEqual(len(circuit.gates), 8)
        self.assertTrue(all(row.output == 0 for row in build_truth_table(circuit)))
        for bad in ("S1=!S1; Y=!S1", "S1=!S2; S2=!A; Y=S1&S2", "S1=!C; Y=!D",
                    "S1=!!A; Y=!S1", "S1=!A;", "S1=!B; S1=!A; Y=S1&S1",
                    "; ".join(parts + ["S8=!S7", "Y=!S8"])):
            with self.subTest(expression=bad), self.assertRaises(ValueError):
                parse_expression(bad)

    def test_cycle_overlap_and_missing_input(self):
        b = Board()
        a = b.add("NOT", 260, 120)
        o = b.add("NOT", 470, 170)
        b.connect(a, (o, 0))
        with self.assertRaisesRegex(ValueError, "回路"):
            b.connect(o, (a, 0))
        b.connect(o, ("Y", 0))
        with self.assertRaisesRegex(ValueError, "没有接线"):
            b.expression()
        with self.assertRaisesRegex(ValueError, "太近"):
            b.move(o, 260, 120)
        self.assertEqual(b.nodes[o].x, 470)
        b.connect("A", (a, 0))
        self.assertEqual(b.expression(), "!!A")
        b.remove(a)
        self.assertNotIn((o, 0), b.edges)
        b.disconnect(("Y", 0))
        with self.assertRaisesRegex(ValueError, "输出 Y"):
            b.expression()


class BoardDesktopTests(unittest.TestCase):
    def test_shared_render_and_resize(self):
        import tkinter as tk
        from app import LogicGateApp
        from circuit_view import GATE_LABEL_OFFSET, GATE_INNER_PIXELS, TEXT_PIXELS
        try:
            root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(str(error))
        self.addCleanup(root.destroy)
        app = LogicGateApp(root)
        root.maxsize(max(1320, root.maxsize()[0]), max(900, root.maxsize()[1]))
        root.geometry("1320x900+0+0")
        root.update()
        app._builder_button.invoke()
        root.update()
        view = app._builder_view
        b, canvas = view.board, view.canvas
        g = b.add("XNOR", 260, 380)
        b.add("AND", 260, 280)
        b.connect("D", (g, 0))
        b.connect("E", (g, 1))
        b.connect(g, ("Y", 0))
        view._refresh()
        root.update()

        def measure(geometry):
            root.geometry(geometry)
            root.update()
            self.assertEqual(b.expression(), "XNOR(D,E)")
            self.assertEqual(view.photos["XNOR"].width(), view.gate_width)
            heights = []
            for tag, size in (("builder_gate_inner", GATE_INNER_PIXELS), ("builder_gate_label", TEXT_PIXELS)):
                item = canvas.find_withtag(tag)[0]
                f = root.tk.splitlist(canvas.itemcget(item, "font"))
                heights.append(abs(int(f[1])))
                self.assertEqual(heights[-1], max(1, round(size * view.gate_scale)))
                self.assertLess(canvas.bbox(item)[3], canvas.winfo_height())
            label = canvas.find_withtag("builder_gate_label")[0]
            x, y = canvas.coords(label)
            cx, cy = view._pixel(260, 380)
            self.assertAlmostEqual(x, cx)
            self.assertAlmostEqual(y - cy, GATE_LABEL_OFFSET * view.gate_scale)
            self.assertEqual(view._body(*view._world(cx, cy)), g)
            return (view.gate_width, *heights, y - cy)

        original = measure("1320x900")
        for geometry in ("800x680", "800x900", "1320x680"):
            reduced = measure(geometry)
            self.assertTrue(all(a < b for a, b in zip(reduced, original)), (geometry, reduced, original))
            self.assertEqual(measure("1320x900"), original)
        app._builder_button.invoke()
        root.update()
        for expr, count in (("S1=!C; S2=S1&S1; S3=S2|S2; Y=S3&S3", 4),
                            ("S1=A&B; S2=S1|C; S3=XOR(S1,D); Y=S2&S3", 4)):
            app.expression.set(expr)
            app.generate()
            root.update()
            self.assertEqual(len(app.circuit_view.canvas.find_withtag("gate_symbol")), count)
            self.assertEqual(len(app.circuit.gates), count)
            for row in app.table.get_children():
                app.table.selection_set(row)
                root.update()
                if len(row) == 1:
                    expected = 1 - int(row)
                else:
                    a, b, c, d = map(int, row)
                    expected = ((a & b) | c) & ((a & b) ^ d)
                self.assertEqual(app.current_evaluation.output, expected)

    def test_place_drag_wire_click_wire_and_run(self):
        import tkinter as tk
        from tkinter import font, ttk
        from app import LogicGateApp
        from gate_builder import GateBuilderView

        try:
            root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"Tk 桌面不可用：{error}")
        self.addCleanup(root.destroy)
        app = LogicGateApp(root)
        # 给需要同时查看电路和表格的检查提供足够空间，避免依赖宿主机的屏幕宽度。
        root.maxsize(max(app.px(1420), root.maxsize()[0]), max(app.px(900), root.maxsize()[1]))
        root.geometry(f"{app.px(1320)}x{app.px(900)}+0+0")
        root.update()
        expected_gate_scale = app.circuit_view.opening_gate_scale
        expected_gate_width = next(iter(app.circuit_view._gate_images.values())).width()

        def all_widgets(w):
            for child in w.winfo_children():
                yield child
                yield from all_widgets(child)

        entry = next(w for w in all_widgets(root)
                     if isinstance(w, ttk.Button) and w.cget("text") == "逆向搭建")
        entry.invoke()
        d = next(w for w in all_widgets(root) if isinstance(w, GateBuilderView))
        root.update()
        self.assertIs(d.winfo_toplevel(), root)
        self.assertTrue(d.winfo_ismapped())
        self.assertEqual(entry.cget("text"), "返回电路演示")
        self.assertFalse(app.table.winfo_ismapped())

        def pointer(phase, p):
            x, y = d._pixel(*p)
            d.canvas.event_generate(phase, x=round(x), y=round(y))
            root.update()

        def click(p):
            pointer("<ButtonPress-1>", p)
            pointer("<ButtonRelease-1>", p)

        palette = next(w for w in all_widgets(d)
                       if isinstance(w, tk.Label) and w.cget("text").startswith("AND"))
        palette.event_generate("<ButtonPress-1>", x=8, y=8)
        px, py = d._pixel(240, 100)
        dropx = d.canvas.winfo_rootx() + round(px) - palette.winfo_rootx()
        dropy = d.canvas.winfo_rooty() + round(py) - palette.winfo_rooty()
        palette.event_generate("<ButtonRelease-1>", x=dropx, y=dropy)
        root.update()
        d._choose("OR")
        click((450, 210))
        a, o = d.board.nodes
        self.assertEqual(d.board.nodes[a].kind, "AND")
        self.assertEqual(d.board.nodes[o].kind, "OR")
        main_family = app.body_font.actual("family")
        for widget in (w for w in all_widgets(d) if isinstance(w, tk.Label)):
            self.assertEqual(font.Font(root=root, font=widget.cget("font")).actual("family"), main_family)
        for item in (i for i in d.canvas.find_all() if d.canvas.type(i) == "text"):
            self.assertEqual(font.Font(root=root, font=d.canvas.itemcget(item, "font")).actual("family"),
                             main_family)
        pointer("<ButtonPress-1>", d.board.source_xy("A"))
        pointer("<B1-Motion>", (155, 85))
        pointer("<ButtonRelease-1>", d.board.input_xy((a, 0)))
        click(d.board.source_xy("B"))
        click(d.board.input_xy((a, 1)))
        click((240, 100))
        click((450, 210))
        click(d.board.source_xy("C"))
        click(d.board.input_xy((o, 1)))
        click(d.board.source_xy(o))
        click(d.board.input_xy(("Y", 0)))
        self.assertEqual(d.board.expression(), "(A&B)|C")
        from circuit_view import GATE_LABEL_OFFSET
        from gate_builder import A_POS, OUT_Y
        self.assertEqual(d.gate_scale, expected_gate_scale)
        self.assertTrue(all(photo.width() == expected_gate_width for photo in d.photos.values()))
        for geometry in ("780x675", "1420x760"):
            root.geometry(geometry)
            root.update()
            self.assertAlmostEqual(d.canvas.winfo_width() - d._pixel(*OUT_Y)[0], 37)
            self.assertAlmostEqual(d._pixel(*A_POS["A"])[0], 54)
            self.assertLess(d._pixel(*A_POS["E"])[1], d.canvas.winfo_height() - 5)
            symbols = d.canvas.find_withtag("builder_gate_symbol")
            labels = d.canvas.find_withtag("builder_gate_label")
            self.assertEqual(len(symbols), 2)
            self.assertEqual(len(labels), 2)
            for symbol, label in zip(symbols, labels):
                sx, sy = d.canvas.coords(symbol)
                lx, ly = d.canvas.coords(label)
                self.assertAlmostEqual(lx, sx)
                self.assertAlmostEqual(ly - sy, GATE_LABEL_OFFSET * d.gate_scale)
            self.assertEqual(d.board.expression(), "(A&B)|C")
        x, y = d._pixel(*OUT_Y)
        d.canvas.event_generate("<Button-3>", x=round(x), y=round(y))
        root.update()
        self.assertNotIn(("Y", 0), d.board.edges)
        click(d.board.source_xy(o))
        click(OUT_Y)
        self.assertEqual(d.board.expression(), "(A&B)|C")
        entry.invoke()
        root.update()
        self.assertTrue(app.table.winfo_ismapped())
        self.assertEqual(app.expression.get(), "(A & !B) | C")
        entry.invoke()
        root.update()
        d = next(w for w in all_widgets(root) if isinstance(w, GateBuilderView))
        self.assertEqual(d.board.expression(), "(A&B)|C")
        d.show.invoke()
        root.update()
        self.assertEqual(app.expression.get(), "(A&B)|C")
        self.assertEqual(entry.cget("text"), "逆向搭建")
        self.assertTrue(app.table.winfo_ismapped())
        self.assertFalse(any(isinstance(w, tk.Toplevel) for w in root.winfo_children()))
        self.assertEqual(len(app.table.get_children()), 8)
        for row, y in [("100", 0), ("110", 1)]:
            app.table.selection_set(row)
            root.update()
            self.assertEqual(app.current_inputs, tuple(map(int, row)))
            self.assertEqual(app.current_evaluation.output, y)
