"""在 Tkinter 画布绘制电路，并单独刷新信号显示。"""

import math
import tkinter as tk
from collections import defaultdict
from tkinter import ttk

from evaluator import Evaluation
from expr_parser import Circuit


GATE_NAMES = {
    "AND": "与门",
    "OR": "或门",
    "NOT": "非门",
    "NAND": "与非门",
    "NOR": "或非门",
    "XOR": "异或门",
    "XNOR": "同或门",
}
HIGH = "#1558cf"
LOW = "#465c77"
INK = "#15283f"
WHITE = "#ffffff"
PALE = "#f1f5fa"
OUTLINE = "#405875"
COLUMN_WIDTH = 150
ROW_HEIGHT = 80
INPUT_X = 46
FIRST_GATE_X = 163
TEXT_PIXELS = 13
ZOOM_STEP = 1.25
INITIAL_FIT_RATIO = 0.9


def _column_x(depth: int) -> int:
    return FIRST_GATE_X + (depth - 1) * COLUMN_WIDTH if depth else INPUT_X


class CircuitView(ttk.Frame):
    def __init__(self, parent, font_family: str, display_scale: float):
        super().__init__(parent, style="Card.TFrame")
        self._display_scale = display_scale
        self._preferred_scale = display_scale * 1.12
        self._bounds = None
        self._scale = self._fit_scale = self._opening_scale = 1.0
        self._origin = (0.0, 0.0)
        self._strokes = {}
        self.canvas = tk.Canvas(self, background=WHITE, highlightthickness=0,
                                width=round(290 * display_scale), height=round(148 * display_scale))
        self.canvas.pack(fill="both", expand=True)
        self.label_font = (font_family, -TEXT_PIXELS, "bold")
        self.signal_font = ("Consolas", -TEXT_PIXELS, "bold")
        self.canvas.bind("<Configure>", self.fit)
        for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.canvas.bind(event, self._wheel)

    def fit(self, _event=None):
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        if self._bounds is None or min(width, height) <= 1:
            return
        x1, y1, x2, y2 = self._bounds
        padding = min(round(14 * self._display_scale), min(width, height) // 5)
        self._fit_scale = min((width - 2 * padding) / (x2 - x1),
                              (height - 2 * padding) / (y2 - y1))
        self._opening_scale = min(self._preferred_scale, self._fit_scale * INITIAL_FIT_RATIO)
        self._apply_transform(self._opening_scale)

    def _fitted_origin(self, scale):
        x1, y1, x2, y2 = self._bounds
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        left = (width - (x2 - x1) * scale) / 2
        largest_height = (y2 - y1) * self._fit_scale
        top_at_limit = min((height - largest_height) / 2, 54 * self._display_scale)
        top = top_at_limit + (largest_height - (y2 - y1) * scale) / 2
        return left - x1 * scale, top - y1 * scale

    def zoom(self, steps: int):
        if self._bounds is None:
            return
        scale = max(self._opening_scale / 2, min(self._scale * ZOOM_STEP ** steps, self._fit_scale))
        if scale != self._scale:
            self._apply_transform(scale)

    def _apply_transform(self, scale):
        # 以画布坐标变换同一批图元，信号联动继续使用原有图元和标签。
        origin = self._fitted_origin(scale)
        ratio = scale / self._scale
        self.canvas.scale("all", 0, 0, ratio, ratio)
        self.canvas.move("all", origin[0] - self._origin[0] * ratio, origin[1] - self._origin[1] * ratio)
        self._scale, self._origin = scale, origin
        size = -max(1, round(TEXT_PIXELS * scale))
        self.canvas.itemconfigure("gate_text", font=(self.label_font[0], size, "bold"))
        self.canvas.itemconfigure("signal_text", font=(self.signal_font[0], size, "bold"))
        for item, stroke in self._strokes.items():
            self.canvas.itemconfigure(item, width=max(0.7, stroke * scale))

    def _wheel(self, event):
        if event.num in (4, 5):
            steps = 1 if event.num == 4 else -1
        elif event.delta:
            steps = max(1, abs(event.delta) // 120) * (1 if event.delta > 0 else -1)
        else:
            return "break"
        self.zoom(steps)
        return "break"

    def draw(self, circuit: Circuit) -> None:
        self.canvas.delete("all")
        depths = {name: 0 for name in circuit.variables}
        layers = defaultdict(list)
        for gate in circuit.gates:
            depth = 1 + max(depths[source] for source in gate.inputs)
            depths[gate.id] = depth
            layers[depth].append(gate)

        row_count = max(len(circuit.variables), max(map(len, layers.values()), default=0))
        height = max(250, ROW_HEIGHT * row_count + 24)
        positions = {
            name: (INPUT_X, round(height * (index + 1) / (len(circuit.variables) + 1)))
            for index, name in enumerate(circuit.variables)
        }
        pins = defaultdict(lambda: defaultdict(list))
        for depth, gates in layers.items():
            ranked = sorted(
                ((sum(positions[source][1] for source in gate.inputs) / len(gate.inputs), index, gate)
                 for index, gate in enumerate(gates)),
                key=lambda placement: placement[:2],
            )
            next_y = 45
            for index, (preferred, _, gate) in enumerate(ranked):
                max_y = height - 45 - (len(ranked) - index - 1) * ROW_HEIGHT
                y = max(next_y, min(round(preferred), max_y))
                x = _column_x(depth)
                positions[gate.id] = (x, y)
                pin_offset = {
                    "AND": -37, "NAND": -37, "NOT": -34,
                    "OR": -29, "NOR": -29, "XOR": -37, "XNOR": -37,
                }[gate.kind]
                pin_heights = (y,) if gate.kind == "NOT" else (y - 15, y + 15)
                for source, pin_y in zip(gate.inputs, pin_heights):
                    pins[source][depth].append((x + pin_offset, pin_y))
                next_y = y + ROW_HEIGHT

        output_depth = depths[circuit.output] + 1
        lamp_x = _column_x(output_depth)
        lamp_y = positions[circuit.output][1]
        pins[circuit.output][output_depth].append((lamp_x - 17, lamp_y))

        origins = dict(positions)
        for gate in circuit.gates:
            x, y = positions[gate.id]
            offset = 37 if gate.kind == "NOT" else 46 if gate.kind in {"NAND", "NOR", "XNOR"} else 35
            origins[gate.id] = (x + offset, y)
        self._draw_wires(pins, depths, positions, origins, layers, height)

        for name in circuit.variables:
            x, y = positions[name]
            self.canvas.create_text(x - 15, y, text=name, font=self.label_font, fill=INK, tags=("gate_text",))
            self.canvas.create_oval(x - 4, y - 4, x + 4, y + 4, outline="", tags=(f"wire_{name}",))
        for gate in circuit.gates:
            self._draw_gate(gate.kind, *positions[gate.id])

        self.canvas.create_oval(lamp_x - 17, lamp_y - 17, lamp_x + 17, lamp_y + 17,
                                fill=PALE, width=2, tags=("lamp_border",))
        self.canvas.create_oval(lamp_x - 8, lamp_y - 8, lamp_x + 8, lamp_y + 8,
                                outline="", tags=("lamp_light",))
        self.canvas.create_text(lamp_x, lamp_y + 32, text="Y = 0 · 灭", font=self.label_font,
                                tags=("lamp_label", "gate_text"))
        self._scale = 1.0
        self._origin = (0.0, 0.0)
        self._bounds = self.canvas.bbox("all")
        self._strokes = {item: float(self.canvas.itemcget(item, "width"))
                         for item in self.canvas.find_all() if self.canvas.type(item) != "text"}
        self.fit()

    def update_signals(self, evaluation: Evaluation) -> None:
        for values in (evaluation.inputs, evaluation.gate_outputs):
            for signal, value in values.items():
                color = HIGH if value else LOW
                self.canvas.itemconfigure(f"wire_{signal}", fill=color)
                self.canvas.itemconfigure(f"value_{signal}", fill=color)
                self.canvas.itemconfigure(f"label_{signal}", text=f"{signal}={value}")
                self.canvas.itemconfigure(f"bit_{signal}", text=str(value))
        output = evaluation.output
        color = HIGH if output else LOW
        self.canvas.itemconfigure("lamp_border", outline=color, fill="#e8f0ff" if output else PALE)
        self.canvas.itemconfigure("lamp_light", fill=color)
        self.canvas.itemconfigure("lamp_label", fill=color, text=f"Y = {output} · {'亮' if output else '灭'}")

    def _draw_wires(self, pins, depths, positions, origins, layers, height: int) -> None:
        # 每个列间空隙给经过它的各个信号分配独立的竖向走线位置。
        channels = defaultdict(set)
        for source, targets in pins.items():
            channels[depths[source] + 1].add(source)
            for depth in targets:
                channels[depth].add(source)

        tracks = {}
        for depth, sources in channels.items():
            start_x = _column_x(depth - 1) + (12 if depth == 1 else 50)
            end_x = _column_x(depth) - 57
            ordered = sorted(sources, key=lambda source: (origins[source][1], source))
            for index, source in enumerate(ordered, 1):
                tracks[depth, source] = start_x + (end_x - start_x) * index / (len(ordered) + 1)

        detours = 0
        used_heights = set()
        labels = []
        for source, targets in pins.items():
            x, y = origins[source]
            first_depth = depths[source] + 1
            start_x = tracks[first_depth, source]
            farthest = max(targets)
            adjacent = targets.get(first_depth, [])
            bypass_y = y
            if farthest > first_depth:
                intervening = (
                    gate for depth in range(first_depth, farthest) for gate in layers.get(depth, ())
                )
                if y in used_heights or any(abs(positions[gate.id][1] - y) < 51 for gate in intervening):
                    detours += 1
                    bypass_y = height - 8 + 23 * detours
                used_heights.add(bypass_y)

            segments = [((x, y), (start_x, y))]
            branch_heights = [y, bypass_y, *(pin_y for _, pin_y in adjacent)]
            segments.append(((start_x, min(branch_heights)), (start_x, max(branch_heights))))
            if farthest > first_depth:
                segments.append(((start_x, bypass_y), (tracks[farthest, source], bypass_y)))
            for depth, connections in targets.items():
                track_x = tracks[depth, source]
                if depth != first_depth:
                    heights = [bypass_y, *(pin_y for _, pin_y in connections)]
                    segments.append(((track_x, min(heights)), (track_x, max(heights))))
                for pin_x, pin_y in connections:
                    segments.append(((track_x, pin_y), (pin_x, pin_y)))
                    if depth != first_depth or len(connections) > 1 or abs(pin_y - y) > 10:
                        if pin_x - track_x >= 15:
                            labels.append(((track_x + pin_x) / 2, pin_y - 11, source, False))
            labels.append((x + 3, y - 12, source, True))
            self._paint_wire(source, segments)

        for x, y, source, full_label in labels:
            tag = f"label_{source}" if full_label else f"bit_{source}"
            self.canvas.create_text(x, y, anchor="w" if full_label else "center",
                                    text=f"{source}=0" if full_label else "0", font=self.signal_font,
                                    tags=(tag, f"value_{source}", "signal_text"))

    def _paint_wire(self, source, segments) -> None:
        tag = f"wire_{source}"
        segments = [(start, end) for start, end in segments if start != end]
        for start, end in segments:
            self.canvas.create_line(*start, *end, width=2.4, tags=(tag,))
        # 只有同一个信号的三向接点才画实心圆，跨越其他信号时不画圆。
        endpoints = {point for segment in segments for point in segment}
        for x, y in endpoints:
            directions = set()
            for (x1, y1), (x2, y2) in segments:
                if y == y1 == y2 and min(x1, x2) <= x <= max(x1, x2):
                    if min(x1, x2) < x:
                        directions.add("left")
                    if max(x1, x2) > x:
                        directions.add("right")
                if x == x1 == x2 and min(y1, y2) <= y <= max(y1, y2):
                    if min(y1, y2) < y:
                        directions.add("up")
                    if max(y1, y2) > y:
                        directions.add("down")
            if len(directions) >= 3:
                self.canvas.create_oval(x - 3.5, y - 3.5, x + 3.5, y + 3.5, outline="", tags=(tag,))

    def _draw_gate(self, kind: str, x: int, y: int) -> None:
        stroke = 1.8
        shape = {"fill": PALE, "outline": OUTLINE, "width": stroke}
        if kind == "NOT":
            self.canvas.create_polygon(x - 35, y - 24, x - 35, y + 24, x + 25, y, **shape)
        elif kind in {"AND", "NAND"}:
            points = [(x - 38, y - 25)]
            points.extend((x + 8 + 27 * math.cos(angle), y + 25 * math.sin(angle))
                          for angle in (math.pi * step / 16 for step in range(-8, 9)))
            points.append((x - 38, y + 25))
            self.canvas.create_polygon(points, **shape)
        else:
            self.canvas.create_polygon(
                x - 39, y - 25, x - 4, y - 27, x + 22, y - 18, x + 35, y,
                x + 22, y + 18, x - 4, y + 27, x - 39, y + 25,
                x - 21, y + 13, x - 21, y - 13, x - 39, y - 25,
                smooth="raw", splinesteps=20, **shape,
            )
            if kind in {"XOR", "XNOR"}:
                self.canvas.create_line(
                    x - 47, y + 25, x - 29, y + 13, x - 29, y - 13, x - 47, y - 25,
                    smooth="raw", splinesteps=20, fill=OUTLINE, width=stroke,
                )
        if kind in {"NOT", "NAND", "NOR", "XNOR"}:
            tip = x + (25 if kind == "NOT" else 35)
            self.canvas.create_oval(tip, y - 6, tip + 12, y + 6, fill=WHITE, outline=OUTLINE, width=stroke)
        self.canvas.create_text(x, y + 39, text=f"{GATE_NAMES[kind]} {kind}", fill=INK,
                                font=self.label_font, tags=("gate_text",))
