"""计算门电路的各级信号，并枚举真值表。"""

import operator
from collections.abc import Mapping
from dataclasses import dataclass
from itertools import product

from expr_parser import Circuit


@dataclass(frozen=True)
class Evaluation:
    inputs: dict[str, int]
    gate_outputs: dict[str, int]
    output: int

    def signal(self, source: str) -> int:
        if source in self.inputs:
            return self.inputs[source]
        return self.gate_outputs[source]


@dataclass(frozen=True)
class TruthRow:
    inputs: tuple[int, ...]
    output: int


GATE_OPERATIONS = {
    "AND": operator.and_,
    "OR": operator.or_,
    "NOT": lambda value: 1 - value,
    "NAND": lambda left, right: 1 - (left & right),
    "NOR": lambda left, right: 1 - (left | right),
    "XOR": operator.xor,
    "XNOR": lambda left, right: 1 - (left ^ right),
}


def evaluate(circuit: Circuit, inputs: Mapping[str, int]) -> Evaluation:
    if inputs.keys() != set(circuit.variables):
        expected = "、".join(circuit.variables)
        raise ValueError(f"输入变量必须为 {expected}。")
    if any(value not in (0, 1) for value in inputs.values()):
        raise ValueError("所有输入都必须为 0 或 1。")

    input_values = {name: int(inputs[name]) for name in circuit.variables}
    signals = input_values.copy()
    gate_outputs = {}
    # 电路已按依赖顺序排列，每个门读取的信号都已计算。
    for gate in circuit.gates:
        value = GATE_OPERATIONS[gate.kind](*(signals[source] for source in gate.inputs))
        signals[gate.id] = gate_outputs[gate.id] = value
    return Evaluation(input_values, gate_outputs, signals[circuit.output])


def build_truth_table(circuit: Circuit) -> list[TruthRow]:
    rows = []
    for combination in product((0, 1), repeat=len(circuit.variables)):
        result = evaluate(circuit, dict(zip(circuit.variables, combination)))
        rows.append(TruthRow(combination, result.output))
    return rows
