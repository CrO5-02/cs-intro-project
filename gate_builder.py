"""通过画布上的逻辑门和连线生成表达式。"""

from dataclasses import dataclass
from heapq import heappop, heappush
from itertools import count
import math
import tkinter as tk
from tkinter import ttk

from circuit_view import (
    GATE_NAMES, GATE_FILLS, GATE_INNER_PIXELS, GATE_LABEL_OFFSET, TEXT_PIXELS,
    HIGH, LOW, INK, OUTLINE, gate_inner_offset,
)
from expr_parser import MAX_GATES, VARIABLES, parse_expression
from gate_art import GATE_IMAGE_WIDTH, gate_png


INPUTS = tuple(sorted(VARIABLES))
W, H, GRID = 800, 440, 10
GATE_PORT_OFFSET = 70
OUT_Y = (760, 220)
A_POS = {key: (50, 60 + i * 80) for i, key in enumerate(INPUTS)}


@dataclass(frozen=True)
class Node:
    kind: str
    x: int
    y: int

    @property
    def arity(self):
        return 1 if self.kind == "NOT" else 2


def _gate_bounds(n):
    return (n.x - 60, n.y - 43, n.x + 60, n.y + 53)


class Board:
    def __init__(self):
        self.nodes = {}
        self.edges = {}
        self.paths = {}

    def source_xy(self, source):
        if source in A_POS:
            return A_POS[source]
        node = self.nodes[source]
        return node.x + GATE_PORT_OFFSET, node.y

    def input_xy(self, dest):
        node_id, pin = dest
        if node_id == "Y":
            return OUT_Y
        n = self.nodes[node_id]
        return n.x - GATE_PORT_OFFSET, n.y + (0 if n.arity == 1 else (-10, 10)[pin])

    def _snap(self, kind, x, y, ignore=None):
        node = Node(kind, min(650, max(140, round(x / GRID) * GRID)),
                    min(380, max(60, round(y / GRID) * GRID)))
        for i, n in self.nodes.items():
            if i != ignore and abs(n.x - node.x) < 150 and abs(n.y - node.y) < 100:
                raise ValueError("两个逻辑门太近，请留出连线空间。")
        return node

    def _edit(self, nodes, edges):
        old = self.nodes, self.edges
        self.nodes, self.edges = nodes, edges
        try:
            paths = self._route()
        except ValueError:
            self.nodes, self.edges = old
            raise
        self.paths = paths

    def add(self, kind, x, y):
        if kind not in GATE_NAMES:
            raise ValueError("请选择逻辑门。")
        if len(self.nodes) >= MAX_GATES:
            raise ValueError(f"最多放置 {MAX_GATES} 个逻辑门。")
        i = max(self.nodes, default=0) + 1
        self._edit({**self.nodes, i: self._snap(kind, x, y)}, self.edges.copy())
        return i

    def move(self, i, x, y):
        n = self.nodes[i]
        self._edit({**self.nodes, i: self._snap(n.kind, x, y, ignore=i)}, self.edges.copy())

    def remove(self, i):
        nodes = self.nodes.copy()
        del nodes[i]
        self.nodes = nodes
        for pin, source in tuple(self.edges.items()):
            if pin[0] == i or source == i:
                self.disconnect(pin)

    def disconnect(self, dest):
        self.edges.pop(dest, None)
        self.paths.pop(dest, None)

    def connect(self, source, dest):
        i, pin = dest
        if source not in A_POS and source not in self.nodes:
            raise ValueError("请选择有效的输出端。")
        if not (i == "Y" and pin == 0) and (i not in self.nodes or not 0 <= pin < self.nodes[i].arity):
            raise ValueError("请选择有效的输入端。")
        edges = {**self.edges, dest: source}

        def depends_on(start, target, seen):
            if start == target:
                return True
            if start in seen or start not in self.nodes:
                return False
            seen.add(start)
            return any(depends_on(edges.get((start, p)), target, seen)
                       for p in range(self.nodes[start].arity))

        if i != "Y" and depends_on(source, i, set()):
            raise ValueError("这条线会形成回路，不能连接。")
        self._edit(self.nodes.copy(), edges)

    def expression(self):
        if ("Y", 0) not in self.edges:
            raise ValueError("先把最终信号接到右侧的输出 Y。")

        # 仅遍历通向 Y 的门，按实际节点编号判断共用，不能按表达式合并不同的门。
        names = {}
        definitions = []
        shared = False

        def formula(kind, args):
            if kind == "NOT":
                return "!" + args[0]
            if kind in ("AND", "OR"):
                return ("&" if kind == "AND" else "|").join(args)
            return kind + "(" + ",".join(args) + ")"

        def visit(source):
            nonlocal shared
            if source in A_POS:
                return source
            if source in names:
                shared = True
                return names[source]
            node = self.nodes[source]
            args = []
            for p in range(node.arity):
                if (source, p) not in self.edges:
                    raise ValueError(f"门 {source}（{GATE_NAMES[node.kind]}）的输入 {p+1} 还没有接线。")
                args.append(visit(self.edges[(source, p)]))
            name = f"S{len(names) + 1}"
            names[source] = name
            definitions.append((name, node.kind, args))
            return name

        output = visit(self.edges[("Y", 0)])
        if shared:
            result = "; ".join(f"{'Y' if name == output else name}={formula(kind, args)}"
                               for name, kind, args in definitions)
        else:
            expressions = {key: key for key in A_POS}
            for name, kind, args in definitions:
                value = formula(kind, [expressions[arg] for arg in args])
                if name != output and kind in ("AND", "OR"):
                    value = f"({value})"
                expressions[name] = value
            result = expressions[output]
        parse_expression(result)
        return result

    def _route(self):
        blocked = set()
        for node in self.nodes.values():
            x1, y1, x2, y2 = _gate_bounds(node)
            blocked.update((x, y) for x in range(x1, x2 + 1, GRID)
                           for y in range(math.ceil(y1 / GRID) * GRID, y2 + 1, GRID))
        ports = {**{self.source_xy(i): i for i in (*A_POS, *self.nodes)}}
        dests = [(i, p) for i, n in self.nodes.items() for p in range(n.arity)] + [("Y", 0)]
        reserved = {}
        paths = {}
        for dest, source in self.edges.items():
            start, end = self.source_xy(source), self.input_xy(dest)
            external = blocked | {self.input_xy(d) for d in dests if d != dest}
            external |= {p for p, owner in ports.items() if owner != source}
            external |= {p for p, owner in reserved.items() if owner != source}
            route = _find_path(start, end, external)
            if route is None:
                raise ValueError("目前没有不交叉的走线空间，请挪开逻辑门再试。")
            paths[dest] = route
            reserved.update((p, source) for p in route)
        return paths


def _find_path(start, end, blocked):
    if start in blocked or end in blocked:
        return None
    if end == (start[0] + GRID, start[1]):
        return [start, end]
    src = (start[0] + GRID, start[1])
    dst = (end[0] - GRID, end[1])
    forbidden = blocked | {start, end}
    if src in forbidden or dst in forbidden:
        return None
    if src == dst:
        return [start, src, end]
    sequence = count()
    first = (src, (GRID, 0))
    queue = [(0, 0, next(sequence), first)]
    scores = {first: 0}
    parents = {}
    while queue:
        _, cost, _, state = heappop(queue)
        if cost != scores.get(state):
            continue
        (x, y), prev = state
        if (x, y) == dst:
            trail = [state[0]]
            while state != first:
                state = parents[state]
                trail.append(state[0])
            return [start, *reversed(trail), end]
        for move in ((GRID, 0), (0, GRID), (0, -GRID), (-GRID, 0)):
            p = x + move[0], y + move[1]
            if not 60 <= p[0] <= 750 or not 20 <= p[1] <= H - 20 or p in forbidden:
                continue
            candidate = (p, move)
            val = cost + GRID + (8 if move != prev else 0)
            if val >= scores.get(candidate, math.inf):
                continue
            scores[candidate] = val
            parents[candidate] = state
            h = abs(dst[0] - p[0]) + abs(dst[1] - p[1])
            heappush(queue, (val + h, val, next(sequence), candidate))
    return None


class GateBuilderView(ttk.Frame):
    def __init__(self, parent, board, apply, font_family, gate_scale):
        super().__init__(parent, style="Card.TFrame")
        self.board, self.apply = board, apply
        self.font_family = font_family
        self._opening_scale = gate_scale
        self._opening_size = None
        self.gate_width = 0
        self.canvas_font = (font_family, 11)
        self.pin_font = (font_family, 11, "bold")
        self.pending = self.tool = self.selected = self.pressed = None
        self.photos = {}
        self._view_transform = (1., 1., 0., 0.)
        self._dots = {}
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()

        panel = ttk.Frame(self, padding=14, style="Card.TFrame")
        panel.grid(sticky="nsew")
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(3, weight=1)
        ttk.Label(panel, text="选门、连线，再生成表达式", style="Section.TLabel").grid(
            row=0, column=0, sticky="w")
        ttk.Label(panel, text="拖门到画布，或点门后点画布放置。输出端接到输入端，可点击两端也可直接拖线。",
                  style="Card.TLabel", wraplength=730).grid(row=1, column=0, sticky="w", pady=(4, 8))

        palette = ttk.Frame(panel, style="Card.TFrame")
        palette.grid(row=2, column=0, sticky="w", pady=(0, 8))
        for kind, label in GATE_NAMES.items():
            tile = tk.Label(palette, text=f"{kind}  {label}", padx=8, pady=5,
                            bg=GATE_FILLS[kind], fg=INK, cursor="hand2", relief="solid", bd=1,
                            font=self.canvas_font)
            tile.pack(side="left", padx=(0, 5))
            tile.bind("<ButtonPress-1>", lambda e, k=kind: self._choose(k))
            tile.bind("<B1-Motion>", self._palette_drag)
            tile.bind("<ButtonRelease-1>", self._palette_drop)

        surface = ttk.Frame(panel, style="Card.TFrame")
        surface.grid(row=3, column=0, sticky="nsew")
        surface.columnconfigure(0, weight=1)
        surface.rowconfigure(0, weight=1)
        self.canvas = tk.Canvas(surface, width=min(W, screen_width - 100),
                                height=min(H, max(255, screen_height - 275)),
                                bg="#f7faff", highlightthickness=1,
                                highlightbackground="#cbd9eb")
        self.canvas.grid(row=0, column=0, sticky="nsew")

        self.canvas.bind("<ButtonPress-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._motion)
        self.canvas.bind("<ButtonRelease-1>", self._release)
        self.canvas.bind("<Button-3>", self._right_click)
        self.canvas.bind("<Delete>", lambda _e: self._delete())
        self.canvas.bind("<Escape>", lambda _e: self._cancel())

        self.info = tk.StringVar(self)
        self.preview = tk.StringVar(self)
        ttk.Label(panel, textvariable=self.preview, style="Card.TLabel", wraplength=720).grid(
            row=4, column=0, sticky="w", pady=(7, 0))
        ttk.Label(panel, textvariable=self.info, style="Card.TLabel", wraplength=720).grid(
            row=5, column=0, sticky="w", pady=(2, 5))
        actions = ttk.Frame(panel, style="Card.TFrame")
        actions.grid(row=6, column=0, sticky="ew")
        self.delete_button = ttk.Button(actions, text="删除选中门", command=self._delete)
        self.delete_button.pack(side="left")
        ttk.Button(actions, text="取消连线", command=self._cancel).pack(side="left", padx=(7, 0))
        self.show = ttk.Button(actions, text="显示表达式和真值表", style="Primary.TButton",
                               command=self._show)
        self.show.pack(side="right")
        self.info.set("右键点击已连的输入端可断线；拖动门体可以调整位置。")
        self._refresh()
        self.canvas.bind("<Configure>", lambda _event: self._refresh())

    def _fit_symbols(self, width, height, sx, sy):
        # 相对打开时的画布计算绝对比例，反复缩放不会累积舍入误差。
        if self._opening_size is None and self.canvas.winfo_width() > 1 and self.canvas.winfo_height() > 1:
            self._opening_size = (width, height)
        ref_w, ref_h = self._opening_size or (width, height)
        ratio = min(width / ref_w, height / ref_h, 1.0)
        # 门体、标注都须落在布线预留区内，尤其是最下方一排。
        # 以较缓的速度缩小，保持小窗口中的文字可读。按门的轮廓和标注留出边距。
        self.gate_scale = min(self._opening_scale * math.sqrt(ratio), 1.1 * sx, 1.08 * sy)
        width_px = max(1, round(GATE_IMAGE_WIDTH * self.gate_scale))
        if width_px != self.gate_width:
            self.gate_width = width_px
            self.photos.clear()
        self.symbol_font = (self.font_family, -max(1, round(GATE_INNER_PIXELS * self.gate_scale)), "bold")
        self.gate_label_font = (self.font_family, -max(1, round(TEXT_PIXELS * self.gate_scale)), "bold")

    def _pixel(self, x, y):
        sx, sy, ox, oy = self._view_transform
        return sx*x + ox, sy*y + oy

    def _world(self, x, y):
        sx, sy, ox, oy = self._view_transform
        return (x-ox)/sx, (y-oy)/sy

    def _choose(self, kind):
        self.tool, self.pending = kind, None
        self.info.set(f"已选 {GATE_NAMES[kind]}，请放到画布上。")
        self._refresh()

    def _screen_coords(self, event):
        x = event.x_root - self.canvas.winfo_rootx()
        y = event.y_root - self.canvas.winfo_rooty()
        if not (0 <= x < self.canvas.winfo_width() and 0 <= y < self.canvas.winfo_height()):
            return None
        return self._world(x, y)

    def _palette_drag(self, event):
        pt = self._screen_coords(event)
        if pt and self.tool:
            self.canvas.delete("guide")
            self.canvas.create_text(*self._pixel(*pt), text=GATE_NAMES[self.tool], fill=HIGH,
                                    font=self.pin_font, tags="guide")

    def _palette_drop(self, event):
        self.canvas.delete("guide")
        pt = self._screen_coords(event)
        if pt and self.tool:
            self._place(*pt)

    def _place(self, x, y):
        kind = self.tool
        self.tool = None
        try:
            self.selected = self.board.add(kind, x, y)
        except ValueError as error:
            self.info.set(str(error))
        else:
            self.info.set(f"已放置 {GATE_NAMES[kind]}。点击右侧圆点选中输出端。")
        self._refresh()

    def _port(self, x, y):
        inputs = [(i, p) for i, n in self.board.nodes.items() for p in range(n.arity)] + [("Y", 0)]
        sx, sy, _, _ = self._view_transform
        candidates = [(math.hypot((x-px)*sx, (y-py)*sy), "in", dest) for dest in inputs
                      for px, py in [self.board.input_xy(dest)]]
        candidates += [(math.hypot((x-px)*sx, (y-py)*sy), "out", s) for s in (*INPUTS, *self.board.nodes)
                       for px, py in [self.board.source_xy(s)]]
        distance, direction, item = min(candidates, key=lambda entry: entry[0])
        return (direction, item) if distance <= 9 else None

    def _body(self, x, y):
        for i, n in self.board.nodes.items():
            sx, sy, _, _ = self._view_transform
            if abs(x-n.x)*sx <= self.gate_width*.5 + 5 and (
                -self.gate_width*.3 - 3 <= (y-n.y)*sy <= GATE_LABEL_OFFSET*self.gate_scale + 7
            ):
                return i
        return None

    def _press(self, event):
        self.canvas.focus_set()
        x, y = self._world(event.x, event.y)
        self.pressed = x, y, self._port(x, y), self._body(x, y)

    def _motion(self, event):
        if not self.pressed or self.tool:
            return
        x, y = self._world(event.x, event.y)
        x0, y0, port, body = self.pressed
        self.canvas.delete("guide")
        if port and port[0] == "out":
            start = self._pixel(*self.board.source_xy(port[1]))
            self.canvas.create_line(*start, event.x, event.y, fill=HIGH, dash=(4, 3), width=2, tags="guide")
        elif body is not None and not self.pending:
            w = self.gate_width / 2
            self.canvas.create_rectangle(event.x-w, event.y-.6*w, event.x+w, event.y+w,
                                         outline=HIGH, dash=(4, 3), tags="guide")

    def _release(self, event):
        self.canvas.delete("guide")
        if not self.pressed:
            return
        x0, y0, start, body = self.pressed
        self.pressed = None
        x, y = self._world(event.x, event.y)
        end = self._port(x, y)
        target = self._body(x, y)
        px0, py0 = self._pixel(x0, y0)
        dragged = math.hypot(event.x-px0, event.y-py0) > 8
        if self.tool:
            self._place(x, y)
        elif start and start[0] == "out":
            self.pending = start[1]
            if dragged and end and end[0] == "in":
                self._connect(end[1])
            elif dragged and target is not None:
                self._connect_to_body(target)
            else:
                self.info.set("已选输出端。点另一个门的左侧输入端，或点门体自动选空输入。")
                self._refresh()
        elif end and end[0] == "in":
            if self.pending is not None:
                self._connect(end[1])
            else:
                self.info.set("先选输出端，再点这里。")
        elif dragged and body is not None and self.pending is None:
            try:
                self.board.move(body, x, y)
            except ValueError as error:
                self.info.set(str(error))
            else:
                self.info.set("已调整逻辑门位置。")
            self.selected = body
            self._refresh()
        elif target is not None:
            self.selected = target
            if self.pending is not None:
                self._connect_to_body(target)
            else:
                self.pending = target
                self.info.set("已选这个门的输出。接到另一个门或输出 Y；也可取消再移动。")
                self._refresh()
        else:
            self._cancel()

    def _connect_to_body(self, node):
        free = next(((node, p) for p in range(self.board.nodes[node].arity)
                     if (node, p) not in self.board.edges), None)
        if free is None:
            self.info.set("这个门的输入已接满。要改线，请直接点击要替换的输入圆点。")
            return
        self._connect(free)

    def _connect(self, dest):
        try:
            self.board.connect(self.pending, dest)
        except ValueError as error:
            self.info.set(str(error))
        else:
            self.pending = None
            self.info.set("已连线。把最后一级接到 Y 后，就可以显示真值表。")
        self._refresh()

    def _right_click(self, event):
        port = self._port(*self._world(event.x, event.y))
        if port and port[0] == "in":
            self.board.disconnect(port[1])
            self.info.set("已断开该输入端。")
            self._refresh()

    def _cancel(self):
        self.pending = self.tool = None
        self.info.set("可继续放门或连线。")
        self._refresh()

    def _delete(self):
        if self.selected in self.board.nodes:
            self.board.remove(self.selected)
            self.pending = self.selected = None
            self.info.set("已删除逻辑门和相连的线。")
            self._refresh()

    def _show(self):
        try:
            expression = self.board.expression()
        except ValueError as error:
            self.info.set(str(error))
        else:
            self.apply(expression)

    def _dot(self, p, fill, large=False):
        x, y = p
        r = 6 if large else 4.5
        item = self.canvas.create_oval(x-r,y-r,x+r,y+r, fill=fill, outline=HIGH, width=1)
        self._dots[item] = (x, y, r)

    def _refresh(self):
        c = self.canvas
        c.delete("all")
        self._dots.clear()
        width, height = c.winfo_width(), c.winfo_height()
        if width <= 1:
            width = int(c.cget("width"))
        if height <= 1:
            height = int(c.cget("height"))
        # Fit grid coordinates to the viewport. Routes stay orthogonal while their
        # endpoints sit near the two edges on any supported window size.
        sx = max(0.1, (width - 91) / (OUT_Y[0] - A_POS["A"][0]))
        sy = max(0.1, (height - 7) / H)
        self._view_transform = (sx, sy, 54 - sx*A_POS["A"][0], 3)
        self._fit_symbols(width, height, sx, sy)
        for x in range(20, W, 20):
            for y in range(20, H, 20):
                c.create_rectangle(x,y,x+1,y+1, outline="", fill="#dce7f4")
        input_heading = c.create_text(25, 20, text="输入", anchor="center", fill=LOW, font=self.canvas_font)
        output_heading = c.create_text(765, 20, text="输出", anchor="center",
                                       fill=LOW, font=self.canvas_font)
        for dest, trail in self.board.paths.items():
            src = self.board.edges[dest]
            c.create_line(*(z for p in trail for z in p), fill=HIGH if src == self.pending else LOW,
                          width=2, joinstyle="round")
        for s in INPUTS:
            x, y = A_POS[s]
            c.create_text(x - 17 / sx, y, text=s, anchor="e", fill=INK, font=self.pin_font)
            self._dot((x,y), HIGH if self.pending == s else "#ffffff", self.pending == s)
        gate_labels = []
        for i, n in self.board.nodes.items():
            if i == self.selected:
                c.create_rectangle(*_gate_bounds(n), outline="#a0b9ed", dash=(3, 3))
            if n.kind not in self.photos:
                self.photos[n.kind] = tk.PhotoImage(master=c, data=gate_png(
                    n.kind, self.gate_width, GATE_FILLS[n.kind], OUTLINE), format="png")
            # Draw the stems behind the filled image so they meet the actual gate contour.
            for p in range(n.arity):
                x,y = self.board.input_xy((i,p))
                # 画布可纵横独立拉伸，但引脚内侧必须始终落在门的轮廓内。
                stem_y = n.y + (y - n.y) * min(1, 1.5 * self.gate_scale / sy)
                elbow = n.x - 55 * self.gate_scale / sx
                c.create_line(x, y, elbow, y, elbow, stem_y, n.x, stem_y, fill=LOW)
                self._dot((x,y), "#c2d9ff" if (i,p) in self.board.edges else "#ffffff")
            x,y = self.board.source_xy(i)
            c.create_line(n.x, y, x, y, fill=LOW)
            self._dot((x,y), HIGH if self.pending == i else "#ffffff", self.pending == i)
            c.create_image(n.x, n.y, image=self.photos[n.kind], tags=("builder_gate_symbol",))
            english = c.create_text(n.x,n.y, text=n.kind, fill=INK, font=self.symbol_font,
                                    tags=("builder_gate_inner",))
            chinese = c.create_text(n.x,n.y, text=GATE_NAMES[n.kind], fill=INK,
                                    font=self.gate_label_font, tags=("builder_gate_label",))
            gate_labels.append((n, english, chinese))
        x,y = OUT_Y
        self._dot(OUT_Y, "#c2d9ff" if ("Y",0) in self.board.edges else "#ffffff", True)
        output_label = c.create_text(x+16,y, text="Y", anchor="w", fill=INK, font=self.pin_font)
        sx, sy, ox, oy = self._view_transform
        c.scale("all", 0, 0, sx, sy)
        c.move("all", ox, oy)
        # Tk 画布缩放只改变锚点。图像、文字和标注间距使用同一个等比缩放系数。
        for node, english, chinese in gate_labels:
            gx, gy = self._pixel(node.x, node.y)
            c.coords(english, gx + gate_inner_offset(node.kind)*self.gate_scale, gy)
            c.coords(chinese, gx, gy + GATE_LABEL_OFFSET*self.gate_scale)
        for item, (cx, cy, radius) in self._dots.items():
            px, py = self._pixel(cx, cy)
            c.coords(item, px-radius, py-radius, px+radius, py+radius)
        px, py = self._pixel(*OUT_Y)
        c.coords(output_label, px+16, py)
        heading_y = max(16, self._pixel(x, 20)[1])
        c.coords(input_heading, 37, heading_y)
        c.coords(output_heading, px, heading_y)
        self.delete_button.configure(state="normal" if self.selected in self.board.nodes else "disabled")
        try:
            value = self.board.expression()
        except ValueError as error:
            self.preview.set("表达式： " + str(error))
        else:
            self.preview.set("表达式： " + value)
