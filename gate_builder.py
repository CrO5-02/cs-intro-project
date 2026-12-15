"""从逻辑门和输入逐步生成原演示器支持的表达式。"""

import tkinter as tk
from tkinter import ttk

from expr_parser import MAX_GATES, VARIABLES, parse_expression


GATES = {
    "AND": "与门", "OR": "或门", "NOT": "非门", "NAND": "与非门",
    "NOR": "或非门", "XOR": "异或门", "XNOR": "同或门",
}


class GateBuilder:
    """每一步只引用原始输入或已添加的步骤，不能形成回路。"""

    def __init__(self):
        self.steps = []

    @property
    def sources(self):
        return (*sorted(VARIABLES), *[f"步骤 {i}" for i in range(1, len(self.steps) + 1)])

    def add(self, kind, *sources):
        if kind not in GATES:
            raise ValueError("请选择可用的逻辑门。")
        if len(sources) != (1 if kind == "NOT" else 2):
            raise ValueError("请选齐此逻辑门的输入。")
        if any(source not in self.sources for source in sources):
            raise ValueError("输入须是 A～E 或已添加的步骤。")
        if len(self.steps) >= MAX_GATES:
            raise ValueError(f"最多添加 {MAX_GATES} 步。")
        prior = {f"步骤 {i}": step[2] for i, step in enumerate(self.steps, 1)}
        operands = [prior.get(source, source) for source in sources]
        if kind == "NOT":
            expression = f"!{operands[0]}"
        elif kind in ("AND", "OR"):
            symbol = "&" if kind == "AND" else "|"
            expression = f"({operands[0]}{symbol}{operands[1]})"
        else:
            expression = f"{kind}({','.join(operands)})"
        result = expression[1:-1] if kind in ("AND", "OR") else expression
        parse_expression(result)
        self.steps.append((kind, sources, expression))
        return result

    def expression_at(self, index):
        kind, _, expression = self.steps[index]
        return expression[1:-1] if kind in ("AND", "OR") else expression


class GateBuilderDialog(tk.Toplevel):
    def __init__(self, parent, builder, apply):
        super().__init__(parent)
        self.builder = builder
        self.apply = apply
        self.title("逆向搭建 · 从门到表达式")
        self.transient(parent)
        self.resizable(True, True)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        panel = ttk.Frame(self, padding=18, style="Card.TFrame")
        panel.grid(sticky="nsew")
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(3, weight=1)
        ttk.Label(panel, text="选门生成表达式", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(panel, text="先选逻辑门和输入，再添加一步。可把已有步骤当作后续的输入。",
                  style="Card.TLabel", wraplength=495).grid(row=1, column=0, sticky="w", pady=(5, 12))

        tools = ttk.Frame(panel, style="Card.TFrame")
        tools.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        self.gate_labels = {f"{kind} · {label}": kind for kind, label in GATES.items()}
        self.kind = ttk.Combobox(tools, state="readonly", values=tuple(self.gate_labels), width=16)
        self.left = ttk.Combobox(tools, state="readonly", width=10)
        self.right = ttk.Combobox(tools, state="readonly", width=10)
        for col, (caption, widget) in enumerate(zip(("逻辑门", "输入 1", "输入 2"),
                                                   (self.kind, self.left, self.right))):
            ttk.Label(tools, text=caption, style="Card.TLabel").grid(row=0, column=col, sticky="w")
            widget.grid(row=1, column=col, padx=(0, 8), pady=(4, 0), sticky="ew")
        self.add_button = ttk.Button(tools, text="添加一步", command=self._add)
        self.add_button.grid(row=1, column=3, pady=(4, 0), sticky="ew")
        self.kind.current(0)
        self.left.set("A")
        self.right.set("B")
        self.kind.bind("<<ComboboxSelected>>", self._kind_changed)

        steps = ttk.Frame(panel, style="Card.TFrame")
        steps.grid(row=3, column=0, sticky="nsew")
        steps.columnconfigure(0, weight=1)
        steps.rowconfigure(0, weight=1)
        self.table = ttk.Treeview(steps, columns=("gate", "inputs", "expression"), show="headings",
                                  selectmode="browse", height=4)
        self.table.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(steps, orient="vertical", command=self.table.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.table.configure(yscrollcommand=scroll.set)
        for name, label, width in (("gate", "步骤 / 门", 105), ("inputs", "输入来源", 115),
                                   ("expression", "生成的表达式", 250)):
            self.table.heading(name, text=label)
            self.table.column(name, width=width, minwidth=65, stretch=name == "expression")
        self.table.bind("<<TreeviewSelect>>", self._select)

        self.preview = tk.StringVar(self)
        ttk.Label(panel, textvariable=self.preview, style="Card.TLabel", wraplength=495).grid(
            row=4, column=0, sticky="w", pady=(9, 0))
        self.error = tk.StringVar(self)
        ttk.Label(panel, textvariable=self.error, style="Error.TLabel", wraplength=495).grid(
            row=5, column=0, sticky="w", pady=(3, 4))
        actions = ttk.Frame(panel, style="Card.TFrame")
        actions.grid(row=6, column=0, sticky="ew")
        self.undo = ttk.Button(actions, text="撤销最后一步", command=self._undo)
        self.undo.pack(side="left")
        self.show = ttk.Button(actions, text="显示电路和真值表", style="Primary.TButton", command=self._show)
        self.show.pack(side="right")
        self.bind("<Escape>", lambda _event: self.destroy())
        self._render()
        self.wait_visibility()
        self.grab_set()
        self.kind.focus_set()

    def _gate(self):
        return self.gate_labels[self.kind.get()]

    def _kind_changed(self, _event=None):
        self.right.configure(state="disabled" if self._gate() == "NOT" else "readonly")
        self.error.set("")

    def _render(self):
        choices = self.builder.sources
        for box, fallback in ((self.left, "A"), (self.right, "B")):
            box.configure(values=choices)
            if box.get() not in choices:
                box.set(fallback)
        self.table.delete(*self.table.get_children())
        for i, (kind, sources, _) in enumerate(self.builder.steps):
            self.table.insert("", "end", iid=str(i), values=(
                f"{i+1}. {kind}", "、".join(sources), self.builder.expression_at(i)))
        if self.builder.steps:
            item = str(len(self.builder.steps) - 1)
            self.table.selection_set(item)
            self.table.focus(item)
            self.table.see(item)
        self.undo.configure(state="normal" if self.builder.steps else "disabled")
        self.add_button.configure(state="normal" if len(self.builder.steps) < MAX_GATES else "disabled")
        self._select()

    def _select(self, _event=None):
        selected = self.table.selection()
        self.show.configure(state="normal" if selected else "disabled")
        self.preview.set(
            f"当前选择：{self.builder.expression_at(int(selected[0]))}"
            if selected else "添加一步后，可选择该行生成电路和真值表。"
        )

    def _add(self):
        kind = self._gate()
        sources = (self.left.get(),) if kind == "NOT" else (self.left.get(), self.right.get())
        try:
            self.builder.add(kind, *sources)
        except ValueError as error:
            self.error.set(str(error))
            return
        self.error.set("")
        self._render()
        self.left.set(f"步骤 {len(self.builder.steps)}")

    def _undo(self):
        if self.builder.steps:
            self.builder.steps.pop()
        self.error.set("")
        self._render()

    def _show(self):
        selected = self.table.selection()
        if selected:
            self.apply(self.builder.expression_at(int(selected[0])))
            self.destroy()
