"""逻辑门电路与真值表联动演示器的桌面入口。"""

import sys
import tkinter as tk
from tkinter import font, messagebox, ttk

from gate_builder import Board, GateBuilderView

from circuit_view import CircuitView, GATE_NAMES, HIGH, INK, LOW, PALE, WHITE
from evaluator import build_truth_table, evaluate
from expr_parser import MAX_GATES, MAX_LENGTH, ExpressionError, parse_expression


PRESETS = {
    "三级门电路": "(A & !B) | C",
    "两输入电路": "!A | B",
    "括号改变顺序": "(A | B) & C",
    "与非门": "NAND(A, B)",
    "或非门": "NOR(A, B)",
    "异或门": "XOR(A, B)",
    "同或门": "XNOR(A, B)",
    "门的嵌套": "XNOR(NAND(A, B), C)",
    "五输入电路": "((A & B) | C) & (D | E)",
}
DEFAULT_PRESET = next(iter(PRESETS))
BACKGROUND = "#eaf0f7"
BORDER = "#d1dceb"
ERROR = "#ad263e"


class InputSwitch(tk.Canvas):
    """可用鼠标或键盘切换的 0/1 滑钮。"""

    def __init__(self, parent, px, switch_font, command):
        super().__init__(parent, width=px(74), height=px(36), background=WHITE,
                         borderwidth=0, highlightthickness=0, takefocus=True, cursor="hand2")
        self.value = 0
        self._command = command
        self._px = px
        self._switch_font = switch_font
        self.bind("<Button-1>", self._click)
        self.bind("<space>", self._activate)
        self.bind("<Return>", self._activate)
        self.bind("<FocusIn>", self._draw)
        self.bind("<FocusOut>", self._draw)
        self._draw()

    def _click(self, event):
        self.focus_set()
        return self._activate(event)

    def _activate(self, _event):
        self.invoke()
        return "break"

    def invoke(self):
        self._command(1 - self.value)

    def set_value(self, value):
        if self.value != value:
            self.value = value
            self._draw()

    def _draw(self, _event=None):
        self.delete("all")
        px = self._px
        y = px(18)
        track = (px(18), y, px(56), y)
        if self.focus_get() == self:
            self.create_line(*track, width=px(35), capstyle="round", fill="#75a7ff")
        self.create_line(*track, width=px(31), capstyle="round", fill=HIGH if self.value else "#c8d5e6")
        self.create_line(*track, width=px(29), capstyle="round", fill=HIGH if self.value else "#eaf0f8")
        thumb, other = (px(56), px(18)) if self.value else (px(18), px(56))
        radius = px(12)
        self.create_oval(thumb - radius, y - radius, thumb + radius, y + radius, fill=WHITE, outline="")
        self.create_text(thumb, y, text=str(self.value), font=self._switch_font, fill=HIGH if self.value else INK)
        self.create_text(other, y, text=str(1 - self.value), font=self._switch_font,
                         fill="#e2edff" if self.value else LOW)


class EvaluationSteps(ttk.Frame):
    """横向展示求值步骤，窄窗口可滚动查看后续步骤。"""

    def __init__(self, parent, px, body_font, heading_font):
        super().__init__(parent, style="Card.TFrame")
        self._px = px
        self._body_font = body_font
        self._heading_font = heading_font
        self._lines = []
        self._line_height = body_font.metrics("linespace")
        self._card_height = 2 * self._line_height + px(18)
        self.canvas = tk.Canvas(self, height=self._card_height, width=1, background=WHITE,
                                borderwidth=0, highlightthickness=1,
                                highlightbackground=WHITE, highlightcolor=HIGH)
        self._scrollbar = ttk.Scrollbar(self, orient="horizontal", command=self.canvas.xview)
        gutter = self._scrollbar.winfo_reqheight() + px(3)
        self.canvas.pack(fill="x", pady=(0, gutter))
        self.canvas.configure(xscrollcommand=self._scrollbar.set)
        self.canvas.bind("<Configure>", self._draw)
        for event in ("<MouseWheel>", "<Button-4>", "<Button-5>", "<Left>", "<Right>"):
            self.canvas.bind(event, self._scroll)

    def show(self, lines):
        self._lines = lines
        self._draw()

    def _draw(self, _event=None):
        if not self._lines:
            return

        canvas = self.canvas
        width = max(1, canvas.winfo_width() - 2)
        count = len(self._lines)
        gap = self._px(10)
        longest = max(self._body_font.measure(formula) for _, formula, _ in self._lines)
        minimum = max(self._px(185), longest + self._px(28))
        share = (width - gap * (count - 1)) // count
        card_width = max(minimum, min(share, self._px(420)))
        content_width = count * card_width + (count - 1) * gap
        left = max(0, (width - content_width) // 2)
        canvas.delete("all")
        for heading, formula, value in self._lines:
            center = left + card_width / 2
            canvas.create_rectangle(left, 0, left + card_width - 1, self._card_height - 1,
                                    fill="#f5f8fc", outline=BORDER)
            canvas.create_text(center, self._px(8) + self._line_height / 2,
                               text=heading, font=self._heading_font, fill=LOW)
            canvas.create_text(center, self._px(10) + 1.5 * self._line_height,
                               text=formula, font=self._body_font,
                               fill=HIGH if value else INK, tags=("step_formula",))
            left += card_width + gap

        needs_scroll = content_width > width
        canvas.configure(scrollregion=(0, 0, max(width, content_width), self._card_height),
                         takefocus=needs_scroll)
        if needs_scroll:
            self._scrollbar.place(relwidth=1, rely=1, anchor="sw")
        else:
            self._scrollbar.place_forget()

    def _scroll(self, event):
        backward = event.keysym == "Left" or event.num == 4 or (event.type == tk.EventType.MouseWheel and event.delta > 0)
        self.canvas.xview_scroll(-1 if backward else 1, "units")
        return "break"


class LogicGateApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.circuit = None
        self.gate_builder = Board()
        self._builder_view = None
        self.current_inputs = ()
        self.current_evaluation = None
        self.input_switches = []
        self.expression = tk.StringVar(root, PRESETS[DEFAULT_PRESET])
        self.preset = tk.StringVar(root, DEFAULT_PRESET)
        self.error = tk.StringVar(root)
        self.active_expression = tk.StringVar(root)
        self.table_summary = tk.StringVar(root)

        self._scale = float(root.tk.call("tk", "scaling")) / (96 / 72)
        self._single_board = None
        self._narrow_board = "diagram"
        root.title("逻辑门电路与真值表联动演示器")
        screen_width, screen_height = root.winfo_screenwidth(), root.winfo_screenheight()
        root.minsize(min(self.px(760), screen_width), min(self.px(665), screen_height - self.px(65)))
        width = min(self.px(1380), screen_width - self.px(36))
        height = min(self.px(790), screen_height - self.px(76))
        root.geometry(f"{width}x{height}")
        root.configure(background=BACKGROUND)
        self._configure_styles()
        self._build_interface()
        self.generate()

    def px(self, value):
        return round(self._scale * value)

    def _configure_styles(self):
        installed_fonts = {name.casefold(): name for name in font.families(self.root)}
        preferred = ("Noto Sans SC", "Noto Sans CJK SC", "思源黑体 CN", "PingFang SC",
                     "微软雅黑", "Microsoft YaHei", "Microsoft YaHei UI")
        self.font_family = next((installed_fonts[name.casefold()] for name in preferred
                                 if name.casefold() in installed_fonts),
                                font.nametofont("TkDefaultFont", root=self.root).actual("family"))
        self.body_font = font.Font(root=self.root, family=self.font_family, size=12)
        self.bold_font = font.Font(root=self.root, family=self.font_family, size=12, weight="bold")
        self.mono_font = ("Consolas", 13)
        self.root.option_add("*TCombobox*Listbox.font", self.body_font)
        self.root.option_add("*TCombobox*Listbox.borderWidth", self.px(5))
        self.root.option_add("*TCombobox*Listbox.relief", "flat")
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(".", font=self.body_font)
        style.configure("TLabel", font=self.body_font)
        style.configure("Page.TFrame", background=BACKGROUND)
        style.configure("Card.TFrame", background=WHITE)
        style.configure("Title.TLabel", font=(self.font_family, 24, "bold"),
                        background=BACKGROUND, foreground=INK)
        style.configure("Card.TLabel", background=WHITE, foreground=INK)
        style.configure("Section.TLabel", font=(self.font_family, 15, "bold"),
                        background=WHITE, foreground=INK)
        style.configure("Quiet.TLabel", background=WHITE, foreground=LOW)
        style.configure("Error.TLabel", background=WHITE, foreground=ERROR)
        style.configure("InputName.TLabel", font=(self.font_family, 16, "bold"),
                        background=WHITE, foreground=INK)
        style.configure("TButton", padding=(10, 5), background=PALE, foreground=INK, bordercolor=BORDER)
        style.map("TButton", background=[("active", "#e1eafa")])
        style.configure("Primary.TButton", padding=(15, 6), background=HIGH, foreground=WHITE,
                        bordercolor=HIGH, font=self.bold_font)
        style.map("Primary.TButton", background=[("active", "#1049af")], foreground=[("active", WHITE)])
        style.configure("TEntry", padding=6, fieldbackground=PALE, foreground=INK, bordercolor=BORDER)
        style.configure("Current.TEntry", padding=(0, 1), relief="flat", borderwidth=0,
                        foreground=LOW, fieldbackground=WHITE, bordercolor=WHITE,
                        lightcolor=WHITE, darkcolor=WHITE)
        style.map("Current.TEntry", fieldbackground=[("readonly", WHITE)])
        style.configure("TCombobox", padding=tuple(self.px(n) for n in (11, 4, 9, 4)),
                        fieldbackground=PALE, foreground=INK, bordercolor=BORDER)
        style.map("TCombobox", fieldbackground=[("readonly", PALE)], selectbackground=[("readonly", PALE)],
                  selectforeground=[("readonly", INK)])
        style.configure("Treeview", background=WHITE, fieldbackground=WHITE, foreground=INK,
                        bordercolor=BORDER, font=self.body_font,
                        rowheight=self.body_font.metrics("linespace") + self.px(9))
        style.configure("Treeview.Heading", background=PALE, foreground=INK,
                        bordercolor=BORDER, font=self.bold_font, padding=(0, self.px(4)))
        style.map("Treeview", background=[("selected", "#dce9ff")], foreground=[("selected", "#104bb5")])
        style.configure("TScrollbar", background="#c0cede", troughcolor=PALE,
                        bordercolor=PALE, lightcolor="#c0cede", darkcolor="#c0cede", arrowsize=self.px(12))
        style.map("TScrollbar", background=[("active", "#8ba4c2")])

    def _build_interface(self):
        page = ttk.Frame(self.root, padding=(self.px(20), self.px(14)), style="Page.TFrame")
        page.pack(fill="both", expand=True)
        page.columnconfigure(0, weight=1)
        page.rowconfigure(2, weight=1)
        ttk.Label(page, text="逻辑门电路与真值表联动演示器", style="Title.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 13)
        )

        self._page = page
        self._builder_button = ttk.Button(page, text="逆向搭建", command=self._open_gate_builder)
        self._builder_button.grid(row=0, column=0, sticky="e", pady=(0, 13))

        toolbar = ttk.Frame(page, style="Card.TFrame")
        toolbar.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        controls = ttk.Frame(toolbar, padding=(14, 10), style="Card.TFrame")
        controls.pack()
        controls.columnconfigure(1, weight=1)
        ttk.Label(controls, text="逻辑表达式", style="Card.TLabel").grid(row=0, column=0, padx=(0, 10))
        self.entry = ttk.Entry(controls, textvariable=self.expression, width=42, font=self.mono_font)
        self.entry.grid(row=0, column=1, sticky="ew")
        self.entry.bind("<Return>", self.generate)
        ttk.Button(controls, text="生成电路", command=self.generate, style="Primary.TButton").grid(
            row=0, column=2, padx=(8, self.px(18))
        )
        ttk.Label(controls, text="预设", style="Card.TLabel").grid(row=0, column=3, padx=(0, self.px(12)))
        preset_box = ttk.Combobox(controls, textvariable=self.preset, values=tuple(PRESETS),
                                 state="readonly", width=12, font=self.body_font)
        preset_box.grid(row=0, column=4, sticky="ew")
        preset_box.bind("<<ComboboxSelected>>", self._select_preset)
        ttk.Button(controls, text="表达式写法", command=self._show_syntax).grid(
            row=0, column=5, padx=(self.px(12), 0)
        )
        error_label = ttk.Label(controls, textvariable=self.error, style="Error.TLabel")
        error_label.grid(
            row=1, column=0, columnspan=6, sticky="w", pady=(4, 0)
        )
        error_label.grid_remove()
        controls.bind("<Configure>", lambda event: error_label.configure(wraplength=event.width - self.px(32)))
        self.error.trace_add("write", lambda *_: error_label.grid() if self.error.get() else error_label.grid_remove())

        workspace = ttk.Frame(page, style="Page.TFrame")
        workspace.grid(row=2, column=0, sticky="nsew")
        workspace.columnconfigure(1, weight=1)
        workspace.rowconfigure(0, weight=1)

        switches = ttk.Frame(workspace, padding=self.px(13), style="Card.TFrame")
        switches.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        ttk.Label(switches, text="输入开关", style="Section.TLabel").pack(anchor="w", pady=(0, 9))
        self.switch_panel = ttk.Frame(switches, style="Card.TFrame")
        self.switch_panel.pack(fill="x")
        ttk.Button(switches, text="输入归零", command=self.reset_inputs).pack(fill="x", pady=(12, 0))

        self.boards = ttk.Frame(workspace, style="Page.TFrame")
        self.boards.grid(row=0, column=1, sticky="nsew")
        self.boards.rowconfigure(1, weight=1, minsize=self.px(220))
        self.board_tabs = ttk.Frame(self.boards, style="Page.TFrame")
        self.board_tabs.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        self.board_tabs.grid_remove()
        self.tab_buttons = {}
        for board, title in (("diagram", "门电路"), ("truth", "真值表")):
            button = ttk.Button(self.board_tabs, text=title, command=lambda name=board: self._show_board(name))
            button.pack(side="left", padx=(0, 7))
            self.tab_buttons[board] = button

        self.diagram = diagram = ttk.Frame(self.boards, padding=self.px(13), style="Card.TFrame")
        diagram.grid(row=1, column=0, sticky="nsew")
        diagram.pack_propagate(False)
        self.circuit_view = CircuitView(diagram, self.font_family, self._scale)
        diagram_header = ttk.Frame(diagram, style="Card.TFrame")
        diagram_header.pack(fill="x")
        ttk.Label(diagram_header, text="门电路", style="Section.TLabel").pack(side="left")
        ttk.Button(diagram_header, text="适应窗口", command=self.circuit_view.fit).pack(side="right")
        for text, step in (("＋", 1), ("−", -1)):
            ttk.Button(diagram_header, text=text, width=3,
                       command=lambda amount=step: self.circuit_view.zoom(amount)).pack(
                side="right", padx=(0, self.px(5))
            )
        self.active_label = ttk.Entry(diagram, textvariable=self.active_expression, style="Current.TEntry",
                                      state="readonly", width=1, font=self.body_font)
        self.active_label.pack(fill="x", pady=(3, 6))
        legend = ttk.Frame(diagram, style="Card.TFrame")
        legend.pack(side="bottom", fill="x", pady=(5, 0))
        for text, color in (("━  1 高电平", HIGH), ("━  0 低电平", LOW)):
            ttk.Label(legend, text=text, foreground=color, style="Card.TLabel").pack(side="left", padx=(0, 15))
        self.circuit_view.pack(fill="both", expand=True)

        self.truth = truth = ttk.Frame(self.boards, padding=self.px(13), style="Card.TFrame")
        truth.grid(row=1, column=1, sticky="nsew")
        truth.grid_propagate(False)
        truth.rowconfigure(2, weight=1)
        truth.columnconfigure(0, weight=1)
        ttk.Label(truth, text="真值表", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(truth, textvariable=self.table_summary, style="Quiet.TLabel").grid(
            row=1, column=0, sticky="w", pady=(2, 7)
        )
        self.table = ttk.Treeview(truth, show="headings", selectmode="browse", height=6)
        self.table.grid(row=2, column=0, sticky="nsew")
        table_scroll = ttk.Scrollbar(truth, orient="vertical", command=self.table.yview)
        table_scroll.grid(row=2, column=1, sticky="ns")
        self.table.configure(yscrollcommand=table_scroll.set)
        self.table.tag_configure("alternate", background="#f4f7fb")
        self.table.bind("<<TreeviewSelect>>", self._select_truth_row)
        self.table.bind("<Double-Button-1>", self._select_double_clicked_row)
        self.table.bind("<Configure>", self._reveal_current_row)
        self.table.bind("<Map>", self._reveal_current_row)
        ttk.Label(truth, text="点击一行可切换输入", style="Quiet.TLabel").grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(8, 0)
        )
        self.boards.bind("<Configure>", self._arrange_boards)

        steps_panel = ttk.Frame(page, padding=tuple(self.px(n) for n in (13, 10, 13, 5)), style="Card.TFrame")
        steps_panel.grid(row=3, column=0, sticky="ew", pady=(12, 0))
        ttk.Label(steps_panel, text="求值顺序", style="Section.TLabel").pack(anchor="w", pady=(0, self.px(8)))
        self.steps = EvaluationSteps(steps_panel, self.px, self.body_font, self.bold_font)
        self.steps.pack(fill="x")
        self._demo_sections = (toolbar, workspace, steps_panel)

    def _arrange_boards(self, event):
        single_board = event.width < self.px(804)
        if single_board == self._single_board:
            return
        self._single_board = single_board
        self.boards.columnconfigure(0, weight=5, minsize=0 if single_board else self.px(510))
        self.boards.columnconfigure(1, weight=1 if not single_board else 0,
                                    minsize=0 if single_board else self.px(280))
        if single_board:
            self.board_tabs.grid()
            self._show_board(self._narrow_board)
        else:
            self.board_tabs.grid_remove()
            self.diagram.grid(row=1, column=0, columnspan=1, padx=(0, self.px(12)), sticky="nsew")
            self.truth.grid(row=1, column=1, columnspan=1, padx=0, sticky="nsew")

    def _show_board(self, board):
        self._narrow_board = board
        self.diagram.grid_remove()
        self.truth.grid_remove()
        selected = self.diagram if board == "diagram" else self.truth
        selected.grid(row=1, column=0, columnspan=2, padx=0, sticky="nsew")
        for name, button in self.tab_buttons.items():
            button.configure(style="Primary.TButton" if name == board else "TButton")

    def _open_gate_builder(self):
        if self._builder_view is not None:
            return
        self._builder_view = GateBuilderView(
            self._page, self.gate_builder, self._apply_built_expression,
            self.font_family, self.circuit_view.opening_gate_scale)
        for section in self._demo_sections:
            section.grid_remove()
        self._builder_view.grid(row=1, column=0, rowspan=3, sticky="nsew")
        self._builder_button.configure(text="返回电路演示", command=self._close_gate_builder)
        self._builder_view.canvas.focus_set()

    def _close_gate_builder(self):
        if self._builder_view is None:
            return
        self._builder_view.destroy()
        self._builder_view = None
        for section in self._demo_sections:
            section.grid()
        self._builder_button.configure(text="逆向搭建", command=self._open_gate_builder)
        self._builder_button.focus_set()

    def _apply_built_expression(self, expression):
        self._close_gate_builder()
        self.expression.set(expression)
        self.generate()

    def _show_syntax(self):
        messagebox.showinfo(
            "表达式写法",
            "变量使用 A、B、C、D、E。\n\n"
            "非门 NOT    !A\n"
            "与门 AND    A & B\n"
            "或门 OR      A | B\n"
            "与非门 NAND    NAND(A, B)\n"
            "或非门 NOR      NOR(A, B)\n"
            "异或门 XOR       XOR(A, B)\n"
            "同或门 XNOR    XNOR(A, B)\n\n"
            "优先级从高到低为 !、&、|，可用括号改变顺序。\n"
            f"门参数可以嵌套，普通表达式最多 {MAX_LENGTH} 个字符和 {MAX_GATES} 个门。\n"
            "共用信号可分步写，例如 S1=!A; Y=S1&S1。每步定义一个门，最后一步为 Y。",
            parent=self.root,
        )

    def _select_preset(self, _event):
        self.expression.set(PRESETS[self.preset.get()])
        self.generate()

    def generate(self, _event=None):
        draft = self.expression.get()
        try:
            circuit = parse_expression(draft)
        except ExpressionError as error:
            self.error.set(str(error))
            return

        # 先准备新电路的真值表。重复生成同一个电路时，沿用原来的图和表格。
        if circuit != self.circuit:
            rows = build_truth_table(circuit)
            self.circuit = circuit
            self.current_inputs = ()
            self._build_switches()
            self._fill_truth_table(rows)
            self.circuit_view.draw(circuit)
            self.steps.canvas.xview_moveto(0)
        else:
            self.circuit_view.fit()

        self.error.set("")
        expression = draft.strip()
        self.active_expression.set(f"当前电路  {expression}")
        self.active_label.xview_moveto(0)
        self.preset.set(next((name for name, example in PRESETS.items() if example == expression), ""))
        self.reset_inputs()

    def _build_switches(self):
        for widget in self.switch_panel.winfo_children():
            widget.destroy()
        self.input_switches = []
        for index, name in enumerate(self.circuit.variables):
            ttk.Label(self.switch_panel, text=name, style="InputName.TLabel").grid(
                row=index, column=0, padx=(0, 11), pady=2
            )
            switch = InputSwitch(self.switch_panel, self.px, self.bold_font,
                                 lambda value, i=index: self._set_switch(i, value))
            switch.grid(row=index, column=1, pady=2)
            self.input_switches.append(switch)

    def _fill_truth_table(self, rows):
        self.table.delete(*self.table.get_children())
        columns = (*self.circuit.variables, "Y")
        self.table.configure(columns=columns)
        for name in columns:
            self.table.heading(name, text=name)
            self.table.column(name, anchor="center", width=self.px(225) // len(columns),
                              minwidth=self.px(34), stretch=True)
        for index, row in enumerate(rows):
            row_id = self._row_id(row.inputs)
            tags = ("alternate",) if index % 2 else ()
            self.table.insert("", "end", iid=row_id, values=(*row.inputs, row.output), tags=tags)
        self.table_summary.set(f"{len(rows)} 种输入组合")

    @staticmethod
    def _row_id(inputs):
        return "".join(map(str, inputs))

    def _set_switch(self, index, value):
        inputs = self.current_inputs
        self._apply_inputs((*inputs[:index], value, *inputs[index + 1:]))

    def reset_inputs(self):
        self._apply_inputs((0,) * len(self.circuit.variables))

    def _select_truth_row(self, _event):
        selected = self.table.selection()
        if selected:
            self._apply_inputs(tuple(map(int, selected[0])))
        elif self.current_inputs:
            self.table.selection_set(self._row_id(self.current_inputs))

    def _select_double_clicked_row(self, event):
        row = self.table.identify_row(event.y)
        if row:
            self.table.selection_set(row)
            return "break"

    def _apply_inputs(self, inputs):
        if inputs == self.current_inputs:
            return
        evaluation = evaluate(self.circuit, dict(zip(self.circuit.variables, inputs)))
        self.current_inputs = inputs
        self.current_evaluation = evaluation
        for switch, current in zip(self.input_switches, inputs):
            switch.set_value(current)
        self.circuit_view.update_signals(evaluation)
        row_id = self._row_id(inputs)
        if self.table.selection() != (row_id,):
            self.table.selection_set(row_id)
        self.table.focus(row_id)
        self._reveal_current_row()
        self._update_steps(evaluation)

    def _reveal_current_row(self, _event=None):
        if not self.current_inputs:
            return
        row_id = self._row_id(self.current_inputs)
        self.table.after_idle(self._scroll_to_row, row_id)

    def _scroll_to_row(self, row_id):
        if row_id != self._row_id(self.current_inputs) or not self.table.winfo_ismapped():
            return
        if not self.table.bbox(row_id):
            next_row = self.table.next(row_id)
            if next_row:
                self.table.see(next_row)
        self.table.see(row_id)

    def _update_steps(self, evaluation):
        lines = []
        if not self.circuit.gates:
            lines.append(("直接输出", f"Y = {self.circuit.output} = {evaluation.output}", evaluation.output))
        for index, gate in enumerate(self.circuit.gates, 1):
            values = tuple(evaluation.signal(source) for source in gate.inputs)
            operands = tuple(f"{source}({value})" for source, value in zip(gate.inputs, values))
            if gate.kind == "NOT":
                operation = f"!{operands[0]}"
            elif gate.kind in {"AND", "OR"}:
                symbol = "&" if gate.kind == "AND" else "|"
                operation = f"{operands[0]} {symbol} {operands[1]}"
            else:
                operation = f"{gate.kind}({', '.join(operands)})"
            value = evaluation.signal(gate.id)
            lines.append((f"{index}. {GATE_NAMES[gate.kind]}", f"{gate.id} = {operation} = {value}", value))
        self.steps.show(lines)


def main():
    if sys.platform == "win32":
        from ctypes import windll

        # 在 Tk 建窗前启用原生 DPI，避免 Windows 放大已栅格化的文字。
        windll.user32.SetProcessDPIAware()
    root = tk.Tk()
    LogicGateApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
