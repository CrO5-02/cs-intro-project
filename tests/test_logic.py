import unittest

from evaluator import build_truth_table, evaluate
from expr_parser import ExpressionError, parse_expression


class CircuitLogicTests(unittest.TestCase):
    def test_default_circuit_and_intermediate_signals(self):
        circuit = parse_expression("(A & !B) | C")
        self.assertEqual(circuit.variables, ("A", "B", "C"))
        self.assertEqual(
            [(gate.id, gate.kind, gate.inputs) for gate in circuit.gates],
            [("S1", "NOT", ("B",)), ("S2", "AND", ("A", "S1")), ("Y", "OR", ("S2", "C"))],
        )
        self.assertEqual(circuit.output, "Y")
        for bits, expected in (
            ((0, 0, 0), (1, 0, 0)),
            ((1, 0, 0), (1, 1, 1)),
            ((1, 1, 0), (0, 0, 0)),
            ((1, 1, 1), (0, 0, 1)),
        ):
            with self.subTest(inputs=bits):
                evaluation = evaluate(circuit, dict(zip(circuit.variables, bits)))
                self.assertEqual(tuple(evaluation.gate_outputs.values()), expected)
                self.assertEqual(evaluation.output, expected[-1])

    def test_truth_tables_for_all_gate_types(self):
        for expression, outputs in (
            ("A & B", [0, 0, 0, 1]),
            ("A | B", [0, 1, 1, 1]),
            ("!A", [1, 0]),
            ("!A | B", [1, 1, 0, 1]),
            ("NAND(A, B)", [1, 1, 1, 0]),
            ("NOR(A, B)", [1, 0, 0, 0]),
            ("XOR(A, B)", [0, 1, 1, 0]),
            ("XNOR(A, B)", [1, 0, 0, 1]),
        ):
            with self.subTest(expression=expression):
                rows = build_truth_table(parse_expression(expression))
                self.assertEqual([row.output for row in rows], outputs)
        rows = build_truth_table(parse_expression("!A | B"))
        self.assertEqual([row.inputs for row in rows], [(0, 0), (0, 1), (1, 0), (1, 1)])

    def test_precedence_associativity_and_grouping(self):
        for expression, order, output in (
            ("A | B & C", ["AND", "OR"], 1),
            ("(A | B) & C", ["OR", "AND"], 0),
            ("!A & B | C", ["NOT", "AND", "OR"], 0),
        ):
            with self.subTest(expression=expression):
                circuit = parse_expression(expression)
                self.assertEqual([gate.kind for gate in circuit.gates], order)
                self.assertEqual(evaluate(circuit, {"A": 1, "B": 0, "C": 0}).output, output)
        circuit = parse_expression("A | B | C")
        self.assertEqual(circuit.gates[-1].inputs, ("S1", "C"))

    def test_nested_calls_and_repeated_variables(self):
        nested = parse_expression("XNOR(NAND(A, B), C)")
        self.assertEqual([gate.kind for gate in nested.gates], ["NAND", "XNOR"])
        self.assertEqual(nested.gates[-1].inputs, ("S1", "C"))
        for c in (0, 1):
            with self.subTest(C=c):
                result = evaluate(nested, {"A": 1, "B": 1, "C": c})
                self.assertEqual(result.gate_outputs, {"S1": 0, "Y": 1 - c})
        repeated = parse_expression("NAND(A, A)")
        self.assertEqual(repeated.variables, ("A",))
        self.assertEqual(repeated.gates[0].inputs, ("A", "A"))
        self.assertEqual(build_truth_table(repeated), build_truth_table(parse_expression("!A")))

    def test_direct_output_and_variable_order(self):
        direct = parse_expression(" D ")
        self.assertEqual(direct.gates, ())
        self.assertEqual(direct.output, "D")
        self.assertEqual([row.output for row in build_truth_table(direct)], [0, 1])
        circuit = parse_expression("(B | A) & (E | D)")
        self.assertEqual(circuit.variables, ("A", "B", "D", "E"))
        rows = build_truth_table(circuit)
        self.assertEqual(len(rows), 16)
        self.assertEqual(rows[9].inputs, (1, 0, 0, 1))
        self.assertEqual(rows[9].output, 1)

    def test_five_input_boundary(self):
        rows = build_truth_table(parse_expression("((A & B) | C) & (D | E)"))
        self.assertEqual(len(rows), 32)
        self.assertEqual(rows[0].inputs, (0, 0, 0, 0, 0))
        self.assertEqual(rows[-1].inputs, (1, 1, 1, 1, 1))
        self.assertEqual(rows[28].inputs, (1, 1, 1, 0, 0))
        self.assertEqual(rows[29].inputs, (1, 1, 1, 0, 1))
        self.assertEqual([row.output for row in rows[28:30]], [0, 1])

    def test_syntax_errors(self):
        for expression, message in (
            (" ", "请输入"),
            ("A &", "缺少操作数"),
            ("(A | B", "缺少右括号"),
            ("A)", "多余的右括号"),
            ("A + B", "不受支持"),
            ("F & A", "未知变量"),
            ("AND(A, B)", "未知门名"),
            ("XOR(A)", "两个参数"),
            ("NOR(A B)", "逗号"),
            ("NAND(A, B, C)", "多余的参数"),
            ("NAND(, A)", "缺少参数"),
            ("A B", "多余的记号"),
        ):
            with self.subTest(expression=expression):
                with self.assertRaisesRegex(ExpressionError, message):
                    parse_expression(expression)

    def test_exact_length_and_gate_limits(self):
        self.assertEqual(parse_expression("A" + " " * 63).variables, ("A",))
        with self.assertRaisesRegex(ExpressionError, "64"):
            parse_expression("A" + " " * 64)
        self.assertEqual(len(parse_expression("!!!!!!!!A").gates), 8)
        with self.assertRaisesRegex(ExpressionError, "门数量上限"):
            parse_expression("!!!!!!!!(A & B)")

    def test_evaluator_rejects_missing_or_nonbinary_inputs(self):
        circuit = parse_expression("A & B")
        for inputs in ({"A": 0}, {"A": 0, "B": 1, "C": 1}, {"A": 0, "B": 2}):
            with self.subTest(inputs=inputs):
                with self.assertRaises(ValueError):
                    evaluate(circuit, inputs)
