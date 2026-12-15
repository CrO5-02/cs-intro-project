"""在 Tkinter 画布绘制电路，并单独刷新信号显示。"""

import tkinter as tk
from tkinter import ttk

from evaluator import Evaluation
from expr_parser import Circuit
from gate_art import EXCLUSIVE_GATES, GATE_IMAGE_WIDTH, INVERTED_GATES, LAMP_IMAGE_WIDTH, gate_png, lamp_png


GATE_NAMES = {
    "AND": "与门",
    "OR": "或门",
    "NOT": "非门",
    "NAND": "与非门",
    "NOR": "或非门",
    "XOR": "异或门",
    "XNOR": "同或门",
}
# 仅门体使用浅色填充；信号线和数字仍由 HIGH / LOW 区分。
GATE_FILLS = {
    "AND": "#dceafe",
    "OR": "#dcf3e8",
    "NOT": "#eee3fa",
    "NAND": "#fbe9cb",
    "NOR": "#ffe4e5",
    "XOR": "#d9f1f4",
    "XNOR": "#ede9fc",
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
GATE_INNER_PIXELS = 11
GATE_LABEL_OFFSET = 39
ZOOM_STEP = 1.25
INITIAL_FIT_RATIO = 0.9


def gate_inner_offset(kind: str) -> int:
    return -12 if kind == "NOT" else 2 if kind in {"OR", "NOR", "XOR", "XNOR"} else -2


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
        self._gate_symbols = []
        self._gate_images = {}
        self._gate_image_width = GATE_IMAGE_WIDTH
        self._lamp_images = {}
        self._lamp_output = 0
        self.canvas = tk.Canvas(self, background=WHITE, highlightthickness=0,
                                width=round(290 * display_scale), height=round(148 * display_scale))
        self.canvas.pack(fill="both", expand=True)
        self.label_font = (font_family, -TEXT_PIXELS, "bold")
        self.signal_font = ("Consolas", -TEXT_PIXELS, "bold")
        self.canvas.bind("<Configure>", self.fit)
        for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.canvas.bind(event, self._wheel)

    @property
    def opening_gate_scale(self):
        """The renderer's normal fit scale, before optional manual zoom."""
        return self._opening_scale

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
        # Canvas.scale 只移动图像锚点，因此按目标像素尺寸重新绘制符号和输出灯。
        image_width = max(1, round(GATE_IMAGE_WIDTH * scale))
        if self._gate_symbols and image_width != self._gate_image_width:
            self._gate_image_width = image_width
            self._gate_images.clear()
            for item, kind in self._gate_symbols:
                self.canvas.itemconfigure(item, image=self._gate_photo(kind))
        self.canvas.itemconfigure("lamp_image", image=self._lamp_photo())
        size = -max(1, round(TEXT_PIXELS * scale))
        self.canvas.itemconfigure("gate_text", font=(self.label_font[0], size, "bold"))
        self.canvas.itemconfigure("signal_text", font=(self.signal_font[0], size, "bold"))
        inner_size = -max(1, round(GATE_INNER_PIXELS * scale))
        self.canvas.itemconfigure("gate_inner_text", font=(self.label_font[0], inner_size, "bold"))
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
        self._gate_symbols.clear()
        self._gate_images.clear()
        self._gate_image_width = GATE_IMAGE_WIDTH
        self._scale = 1.0
        self._origin = (0.0, 0.0)
        self._lamp_output = 0
        # 按表达式的输入顺序给每棵子树分配独立的纵向区域。
        # 重复变量必要时显示多个同名输入端，但仍然只对应同一个开关。
        gates = {gate.id: gate for gate in circuit.gates}
        terminals = []
        placements = []
        drawn = set()
        next_row = 0

        def terminal(signal):
            nonlocal next_row
            y = 45 + next_row * ROW_HEIGHT
            next_row += 1
            point = (INPUT_X, y)
            terminals.append((signal, point))
            return signal, point, 0

        def place(signal):
            gate = gates.get(signal)
            # 跨门共用时，后续分支使用同名信号端，避免复制上游门或穿线。
            if gate is None or signal in drawn:
                return terminal(signal)
            drawn.add(signal)
            if len(gate.inputs) == 2 and gate.inputs[0] == gate.inputs[1]:
                branch = place(gate.inputs[0])
                children = [branch, branch]
            else:
                children = [place(child) for child in gate.inputs]
            depth = max(child[2] for child in children) + 1
            x = _column_x(depth)
            y = round(sum(child[1][1] for child in children) / len(children))
            placements.append((gate, x, y, children))
            tip_offset = 37 if gate.kind == "NOT" else 46 if gate.kind in {"NAND", "NOR", "XNOR"} else 35
            return signal, (x + tip_offset, y), depth

        output, output_point, depth = place(circuit.output)
        lamp_x, lamp_y = _column_x(depth + 1), output_point[1]
        self._paint_wire(output, [(output_point, (lamp_x - 17, lamp_y))])
        self._signal_label(output, output_point[0] + 4, lamp_y - 12)

        for gate, x, y, children in placements:
            pin_offset = {
                "AND": -37, "NAND": -37, "NOT": -34,
                "OR": -29, "NOR": -29, "XOR": -37, "XNOR": -37,
            }[gate.kind]
            pin_x = x + pin_offset
            track_x = pin_x - 32
            pin_heights = (y,) if gate.kind == "NOT" else (y - 15, y + 15)
            if len(children) == 2 and children[0] == children[1]:
                source, (source_x, source_y), _ = children[0]
                top, bottom = pin_heights
                self._paint_wire(source, [
                    ((source_x, source_y), (track_x, source_y)),
                    ((track_x, top), (track_x, source_y)),
                    ((track_x, source_y), (track_x, bottom)),
                    ((track_x, top), (pin_x, top)),
                    ((track_x, bottom), (pin_x, bottom)),
                ])
                if children[0][2]:
                    self._signal_label(source, source_x + 4, source_y - 12)
                self._gate_input_labels(source, track_x, pin_x, pin_heights)
            else:
                for (source, (source_x, source_y), child_depth), pin_y in zip(children, pin_heights):
                    self._paint_wire(source, [
                        ((source_x, source_y), (track_x, source_y)),
                        ((track_x, source_y), (track_x, pin_y)),
                        ((track_x, pin_y), (pin_x, pin_y)),
                    ])
                    if child_depth:
                        self._signal_label(source, source_x + 4, source_y - 12)
                    self._gate_input_labels(source, track_x, pin_x, (pin_y,))

        for name, (x, y) in terminals:
            self.canvas.create_text(x - 15, y, text=name, font=self.label_font, fill=INK, tags=("gate_text",))
            self.canvas.create_oval(x - 4, y - 4, x + 4, y + 4, outline="", tags=(f"wire_{name}",))
            if depth:
                self._signal_label(name, x + 4, y - 12)
        for gate, x, y, _ in placements:
            self._draw_gate(gate.kind, x, y)

        self.canvas.create_image(lamp_x, lamp_y, image=self._lamp_photo(), tags=("lamp_image",))
        self.canvas.create_text(lamp_x, lamp_y + 32, text="Y = 0 · 灭", font=self.label_font,
                                tags=("lamp_label", "gate_text"))
        self._bounds = self.canvas.bbox("all")
        self._strokes = {item: float(self.canvas.itemcget(item, "width"))
                         for item in self.canvas.find_all() if self.canvas.type(item) in ("line", "oval")}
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
        self._lamp_output = output
        self.canvas.itemconfigure("lamp_image", image=self._lamp_photo())
        self.canvas.itemconfigure("lamp_label", fill=color, text=f"Y = {output} · {'亮' if output else '灭'}")

    def _signal_label(self, signal, x, y):
        self.canvas.create_text(x, y, anchor="w", text=f"{signal}=0", font=self.signal_font,
                                tags=(f"label_{signal}", f"value_{signal}", "signal_text"))

    def _gate_input_labels(self, signal, track_x, pin_x, pin_heights):
        for y in pin_heights:
            self.canvas.create_text((track_x + pin_x) / 2, y - 11, text="0", font=self.signal_font,
                                    tags=(f"bit_{signal}", f"value_{signal}", "signal_text"))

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

    def _lamp_photo(self):
        width = max(1, round(LAMP_IMAGE_WIDTH * self._scale))
        image = self._lamp_images.get(self._lamp_output)
        if image is None or image.width() != width:
            png = lamp_png(width, self._lamp_output, LOW, PALE)
            image = tk.PhotoImage(master=self.canvas, data=png, format="png")
            self._lamp_images[self._lamp_output] = image
        return image

    def _gate_photo(self, kind):
        if kind not in self._gate_images:
            png = gate_png(kind, self._gate_image_width, GATE_FILLS[kind], OUTLINE)
            self._gate_images[kind] = tk.PhotoImage(master=self.canvas, data=png, format="png")
        return self._gate_images[kind]

    def _draw_gate(self, kind: str, x: int, y: int) -> None:
        tags = ["gate_symbol"]
        if kind in EXCLUSIVE_GATES:
            tags.append("gate_xor_arc")
        if kind in INVERTED_GATES:
            tags.append("gate_inversion")
        item = self.canvas.create_image(x, y, image=self._gate_photo(kind), tags=tags)
        self._gate_symbols.append((item, kind))
        inner_x = x + gate_inner_offset(kind)
        self.canvas.create_text(inner_x, y, text=kind, fill=INK,
                                font=(self.label_font[0], -GATE_INNER_PIXELS, "bold"),
                                tags=("gate_inner_text",))
        self.canvas.create_text(x, y + GATE_LABEL_OFFSET, text=GATE_NAMES[kind], fill=INK,
                                font=self.label_font, tags=("gate_text",))
