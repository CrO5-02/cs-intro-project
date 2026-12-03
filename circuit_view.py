# 常量定义
GATE_NAMES = {
    "AND": "AND",
    "NAND": "NAND",
    "OR": "OR",
    "NOR": "NOR",
    "NOT": "NOT",
    "XOR": "XOR",
    "XNOR": "XNOR"
}
HIGH = "#22bb22"
LOW = "#666666"
INK = "#222222"
PALE = "#eeeeee"
WHITE = "#ffffff"
OUTLINE = "#333333"
LAMP_ON = "#22bb22"
LAMP_OFF = "#555555"

TEXT_PIXELS = 14
ROW_HEIGHT = 72
INPUT_X = 40
INITIAL_FIT_RATIO = 0.9
ZOOM_STEP = 1.25

SIGNAL_COLOR_LIST = [
    {"high": "#28a745", "low": "#666666"},
    {"high": "#007bff", "low": "#666666"},
    {"high": "#dc3545", "low": "#666666"},
    {"high": "#ffc107", "low": "#666666"},
    {"high": "#9400d3", "low": "#666666"},
]

def _column_x(d):
    return 120 + d * 130

import tkinter as tk
from tkinter import ttk
import math
from collections import defaultdict


class CircuitView(ttk.Frame):
    def __init__(self, parent, font_family, display_scale: float):
        super().__init__(parent, style="Card.TFrame")
        self._display_scale = display_scale
        self._preferred_scale = display_scale * 1.12
        self._bounds = None
        self._scale = 1.0
        self._fit_scale = 1.0
        self._origin_x = 0.0
        self._origin_y = 0.0
        self.circuit = None
        self._signal_color_map = {}

        self.canvas = tk.Canvas(
            self,
            bg="#f8fafc",
            highlightthickness=0,
            width=round(290 * display_scale),
            height=round(148 * display_scale),
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)

        self.label_font_base = (font_family, -TEXT_PIXELS, "bold")
        self.signal_font_base = (font_family, -TEXT_PIXELS)

        self.canvas.bind("<Configure>", self._on_configure)
        for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.canvas.bind(event, self._on_wheel)

    def _trans(self, x, y):
        return (self._origin_x + x * self._scale, self._origin_y + y * self._scale)

    def _on_configure(self, event):
        if self._bounds is None or min(event.width, event.height) <= 1:
            return
        x1, y1, x2, y2 = self._bounds
        pad = min(round(16 * self._display_scale), min(event.width, event.height) // 6)
        bw = x2 - x1
        bh = y2 - y1
        self._fit_scale = min((event.width - 2 * pad) / bw, (event.height - 2 * pad) / bh)
        self._recenter()
        if self.circuit is not None:
            self.redraw()

    def _recenter(self):
        if self._bounds is None:
            return
        x1, y1, x2, y2 = self._bounds
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        bw = (x2 - x1) * self._scale
        bh = (y2 - y1) * self._scale
        self._origin_x = (w - bw) / 2.0 - x1 * self._scale
        self._origin_y = (h - bh) / 2.0 - y1 * self._scale

    def redraw(self):
        if self.circuit is None:
            return
        self.canvas.delete("all")
        self.draw_raw(self.circuit)

    def fit(self):
        self._scale = self._fit_scale
        self._recenter()
        self.redraw()

    def zoom_at(self, screen_x, screen_y, factor: float):
        old_scale = self._scale
        new_scale = max(0.2, min(5.0, old_scale * factor))
        if abs(new_scale - old_scale) < 1e-4:
            return
        logic_x = (screen_x - self._origin_x) / old_scale
        logic_y = (screen_y - self._origin_y) / old_scale
        self._origin_x = screen_x - logic_x * new_scale
        self._origin_y = screen_y - logic_y * new_scale
        self._scale = new_scale
        self.redraw()

    def zoom_in(self):
        cx = self.canvas.winfo_width() / 2
        cy = self.canvas.winfo_height() / 2
        self.zoom_at(cx, cy, ZOOM_STEP)

    def zoom_out(self):
        cx = self.canvas.winfo_width() / 2
        cy = self.canvas.winfo_height() / 2
        self.zoom_at(cx, cy, 1.0 / ZOOM_STEP)

    def _on_wheel(self, event):
        if self._bounds is None or self.circuit is None:
            return
        if event.num == 5 or event.delta < 0:
            factor = 1.0 / ZOOM_STEP
        else:
            factor = ZOOM_STEP
        self.zoom_at(event.x, event.y, factor)

    def draw(self, circuit: Circuit) -> None:
        self.circuit = circuit
        self.draw_raw(circuit)
        if self._bounds is not None:
            self._fit_scale = self._preferred_scale * INITIAL_FIT_RATIO
            self._scale = self._fit_scale
            self._recenter()
            self.redraw()

    def draw_raw(self, circuit: Circuit) -> None:
        self._signal_color_map.clear()
        color_idx = 0
        all_signals = list(circuit.variables) + [g.id for g in circuit.gates]
        for sig in all_signals:
            self._signal_color_map[sig] = SIGNAL_COLOR_LIST[color_idx % len(SIGNAL_COLOR_LIST)]
            color_idx += 1

        depths = {name: 0 for name in circuit.variables}
        layers = defaultdict(list)
        for gate in circuit.gates:
            d = 1 + max(depths[s] for s in gate.inputs)
            depths[gate.id] = d
            layers[d].append(gate)

        row_count = max(len(circuit.variables), max((len(lst) for lst in layers.values()), default=0))
        height = max(320, ROW_HEIGHT * row_count + 40)

        positions = {
            name: (INPUT_X, round(height * (idx + 1) / (len(circuit.variables) + 1)))
            for idx, name in enumerate(circuit.variables)
        }

        pins = defaultdict(lambda: defaultdict(list))
        for d, gates in layers.items():
            gates_sorted = sorted(
                gates,
                key=lambda g: (sum(positions[s][1] for s in g.inputs) / len(g.inputs), g.id),
            )
            next_y = 50
            for g in gates_sorted:
                max_y = height - 50 - (len(gates_sorted) - gates_sorted.index(g) - 1) * ROW_HEIGHT
                y = max(next_y, min(round(sum(positions[s][1] for s in g.inputs) / len(g.inputs)), max_y))
                x = _column_x(d)
                positions[g.id] = (x, y)
                pin_offset = {
                    "AND": -38, "NAND": -38, "NOT": -34,
                    "OR": -30, "NOR": -30, "XOR": -38, "XNOR": -38,
                }[g.kind]
                pin_ys = (y,) if g.kind == "NOT" else (y - 18, y + 18)
                for src, py in zip(g.inputs, pin_ys):
                    pins[src][d].append((x + pin_offset, py))
                next_y = y + ROW_HEIGHT

        output_depth = depths[circuit.output] + 1
        lamp_x = _column_x(output_depth)
        lamp_y = positions[circuit.output][1]
        positions["__lamp__"] = (lamp_x, lamp_y)
        pins[circuit.output][output_depth].append((lamp_x - 18, lamp_y))

        origins = dict(positions)
        for g in circuit.gates:
            x, y = positions[g.id]
            off = 34 if g.kind == "NOT" else (44 if g.kind in {"NAND", "NOR", "XNOR"} else 36)
            origins[g.id] = (x + off, y)

        # ==========【重点修改：布局阶段手动计算逻辑包围盒，删掉canvas.bbox】==========
        xs = []
        ys = []
        for (x, y) in positions.values():
            xs.append(x)
            ys.append(y)
        # 向外预留边距，防止门贴边框
        x1 = min(xs) - 60
        y1 = min(ys) - 60
        x2 = max(xs) + 60
        y2 = max(ys) + 60
        self._bounds = (x1, y1, x2, y2)
        # ========================================================================

        self._draw_wires(pins, depths, positions, origins, layers, height)

        # 输入端子
        for name in circuit.variables:
            x, y = positions[name]
            tx, ty = self._trans(x - 22, y)
            font_size = -max(1, round(TEXT_PIXELS * self._scale))
            self.canvas.create_text(tx, ty, text=name, fill=INK, font=(self.label_font_base[0], font_size, "bold"), tags=("gate_text",))
            x1, y1 = self._trans(x - 6, y - 6)
            x2, y2 = self._trans(x + 6, y + 6)
            self.canvas.create_oval(x1, y1, x2, y2, fill=WHITE, outline=OUTLINE, width=2 * self._scale, tags=(f"wire_{name}", "input_pin"))

        # 绘制门
        for g in circuit.gates:
            self._draw_gate(g.kind, *positions[g.id])

        # 输出灯
        lx1, ly1 = self._trans(lamp_x - 22, lamp_y - 22)
        lx2, ly2 = self._trans(lamp_x + 22, lamp_y + 22)
        self.canvas.create_oval(lx1, ly1, lx2, ly2, fill=WHITE, outline=OUTLINE, width=2.6 * self._scale, tags=("lamp_border",))
        lx1i, ly1i = self._trans(lamp_x - 12, lamp_y - 12)
        lx2i, ly2i = self._trans(lamp_x + 12, lamp_y + 12)
        self.canvas.create_oval(lx1i, ly1i, lx2i, ly2i, fill="#555555", tags=("lamp_light",))
        tx, ty = self._trans(lamp_x, lamp_y + 38)
        font_size = -max(1, round(TEXT_PIXELS * self._scale))
        self.canvas.create_text(tx, ty, text="Y = 0 · 灭", fill=INK, font=(self.label_font_base[0], font_size, "bold"), tags=("lamp_label", "gate_text"))

    def update_signals(self, ev: Evaluation) -> None:
        sig_vals = {}
        sig_vals.update(ev.inputs)
        sig_vals.update(ev.gate_outputs)
        for sig, val in sig_vals.items():
            c = self._signal_color_map[sig]
            color = c["high"] if val else c["low"]
            self.canvas.itemconfigure(f"wire_{sig}", fill=color)
            self.canvas.itemconfigure(f"label_{sig}", fill=color)
            self.canvas.itemconfigure(f"bit_{sig}", fill=color)
            self.canvas.itemconfigure(f"label_bg_{sig}", outline=color)
            self.canvas.itemconfigure(f"bit_bg_{sig}", outline=color)

        out_color = LAMP_ON if ev.output else LAMP_OFF
        txt = f"Y = {int(ev.output)} · {'亮' if ev.output else '灭'}"
        self.canvas.itemconfigure("lamp_border", outline=out_color)
        self.canvas.itemconfigure("lamp_light", fill=out_color)
        self.canvas.itemconfigure("lamp_label", text=txt, fill=out_color)

    def _draw_wires(self, pins, depths, positions, origins, layers, height):
        channels = defaultdict(set)
        for src, targets in pins.items():
            for d in targets:
                channels[d].add(src)
        tracks = {}
        for d, sigs in channels.items():
            sx = _column_x(d - 1) + (14 if d == 1 else 54)
            ex = _column_x(d) - 62
            sorted_sig = sorted(sigs, key=lambda s: origins[s][1])
            for idx, s in enumerate(sorted_sig, 1):
                tracks[(d, s)] = sx + (ex - sx) * idx / (len(sorted_sig) + 1)

        detour_cnt = 0
        used_y = set()
        labels = []
        for src, targets in pins.items():
            x0, y0 = origins[src]
            first_d = min(targets.keys())
            tx0 = tracks[(first_d, src)]
            farthest_d = max(targets.keys())
            direct_targets = targets.get(first_d, [])
            by_y = y0
            if farthest_d > first_d:
                conflict = y0 in used_y or any(abs(y0 - positions[g.id][1]) < 54 for g in layers.get(first_d, []))
                if conflict:
                    detour_cnt += 1
                    by_y = height - 8 + detour_cnt * 26
                    used_y.add(by_y)
            segs = [((x0, y0), (tx0, y0))]
            branch_ys = [y0, by_y] + [py for (_, py) in direct_targets]
            segs.append(((tx0, min(branch_ys)), (tx0, max(branch_ys))))
            if farthest_d > first_d:
                segs.append(((tx0, by_y), (tracks[(farthest_d, src)], by_y)))
            for d, conns in targets.items():
                tx = tracks[(d, src)]
                if d != first_d:
                    ys = [by_y] + [py for _, py in conns]
                    segs.append(((tx, min(ys)), (tx, max(ys))))
                for px, py in conns:
                    segs.append(((tx, py), (px, py)))
                    if d != first_d or len(conns) > 1 or abs(py - y0) > 10:
                        if px - tx >= 16:
                            labels.append(((tx + px) / 2, py - 14, src, False))
                    labels.append((x0 + 4, y0 - 16, src, True))
            self._paint_wire(src, segs)

        for x, y, sig, full in labels:
            tag = f"label_{sig}" if full else f"bit_{sig}"
            bgtag = f"label_bg_{sig}" if full else f"bit_bg_{sig}"
            text = f"{sig}=0" if full else "0"
            rx1, ry1 = self._trans(x - 3, y - 10)
            rx2, ry2 = self._trans(x + 72, y + 8)
            self.canvas.create_rectangle(rx1, ry1, rx2, ry2, fill="#f4f4f4", outline="#555555", width=1 * self._scale, tags=(bgtag, "signal_label"))
            tx, ty = self._trans(x + 3, y)
            font_size = -max(1, round(TEXT_PIXELS * self._scale))
            self.canvas.create_text(tx, ty, text=text, anchor="w", fill="#555555", font=(self.signal_font_base[0], font_size), tags=(tag, "signal_text"))

    def _paint_wire(self, source, segments):
        tag = f"wire_{source}"
        c = self._signal_color_map[source]
        default_color = c["low"]
        for (s, e) in segments:
            x1, y1 = self._trans(*s)
            x2, y2 = self._trans(*e)
            self.canvas.create_line(x1, y1, x2, y2, fill=default_color, width=3 * self._scale, tags=(tag,))
        points = set()
        for (x1, y1), (x2, y2) in segments:
            points.add((x1, y1))
            points.add((x2, y2))
        for (x, y) in points:
            dirs = set()
            for (x1, y1), (x2, y2) in segments:
                if y == y1 == y2 and min(x1, x2) <= x <= max(x1, x2):
                    dirs.add("left" if x > x1 else "right")
                if x == x1 == x2 and min(y1, y2) <= y <= max(y1, y2):
                    dirs.add("up" if y > y1 else "down")
            if len(dirs) >= 3:
                ox1, oy1 = self._trans(x - 5, y - 5)
                ox2, oy2 = self._trans(x + 5, y + 5)
                self.canvas.create_oval(ox1, oy1, ox2, oy2, fill=WHITE, outline=OUTLINE, width=1.6 * self._scale, tags=(tag,))

    def _draw_gate(self, kind, x, y):
        stroke = 2.2 * self._scale
        fill = {
            "AND": "#d7e8ff",
            "NAND": "#ffe8e8",
            "OR": "#dbf8e8",
            "NOR": "#fff2cc",
            "NOT": "#f3e5ff",
            "XOR": "#ffe6f0",
            "XNOR": "#e8f8ff",
        }[kind]
        shape = {"fill": fill, "outline": OUTLINE, "width": stroke}
        if kind == "NOT":
            p1 = self._trans(x - 36, y - 26)
            p2 = self._trans(x - 36, y + 26)
            p3 = self._trans(x + 24, y)
            self.canvas.create_polygon(*p1, *p2, *p3, **shape)
            o1 = self._trans(x + 24, y - 6)
            o2 = self._trans(x + 36, y + 6)
            self.canvas.create_oval(*o1, *o2, fill=WHITE, outline=OUTLINE, width=stroke)
        elif kind in ("AND", "NAND"):
            pts = []
            pts.append(self._trans(x - 39, y - 26))
            for ang in (math.pi * i / 16 for i in range(-8, 9)):
                px = x + 7 + 28 * math.cos(ang)
                py = y + 26 * math.sin(ang)
                pts.append(self._trans(px, py))
            pts.append(self._trans(x - 39, y + 26))
            self.canvas.create_polygon(*pts, **shape)
            if kind == "NAND":
                o1 = self._trans(x + 35, y - 6)
                o2 = self._trans(x + 47, y + 6)
                self.canvas.create_oval(*o1, *o2, fill=WHITE, outline=OUTLINE, width=stroke)
        else:
            raw_pts = [
                (x - 40, y - 26),
                (x - 4, y - 28),
                (x + 23, y - 19),
                (x + 36, y),
                (x + 23, y + 19),
                (x - 4, y + 28),
                (x - 40, y + 26),
                (x - 22, y + 14),
                (x - 22, y - 14),
                (x - 40, y - 26),
            ]
            pts = [self._trans(px, py) for px, py in raw_pts]
            self.canvas.create_polygon(*pts, **shape)
            if kind in ("XOR", "XNOR"):
                l1 = self._trans(x - 48, y + 26)
                l2 = self._trans(x - 30, y + 14)
                l3 = self._trans(x - 30, y - 14)
                l4 = self._trans(x - 48, y - 26)
                self.canvas.create_line(*l1, *l2, *l3, *l4, fill=OUTLINE, width=stroke)
            if kind in ("NOR", "XNOR"):
                o1 = self._trans(x + 35, y - 6)
                o2 = self._trans(x + 47, y + 6)
                self.canvas.create_oval(*o1, *o2, fill=WHITE, outline=OUTLINE, width=stroke)
        tx, ty = self._trans(x, y)
        font_size = -max(1, round(TEXT_PIXELS * self._scale))
        self.canvas.create_text(tx, ty, text=GATE_NAMES[kind], fill=INK, font=(self.label_font_base[0], font_size, "bold"), tags=("gate_text",))
