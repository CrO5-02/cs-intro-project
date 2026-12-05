import unittest
from expr_parser import parse_expression
from evaluator import evaluate

class TestLogicGateEvaluation(unittest.TestCase):

    def test_and_gate(self):
        # 1. 用 parse_expression() 生成真实的电路对象
        circuit = parse_expression("A & B")
        
        # 2. 准备测试输入字典
        inputs = {"A": 1, "B": 1}
        
        # 3. 调用 evaluate() 求值，并断言检查 .output
        result = evaluate(circuit, inputs)
        self.assertEqual(result.output, 1)

        # 再测一个 A=1, B=0 的情况
        inputs_2 = {"A": 1, "B": 0}
        result_2 = evaluate(circuit, inputs_2)
        self.assertEqual(result_2.output, 0)

    def test_or_gate(self):
        # 测试或门
        circuit = parse_expression("A | B")
        inputs = {"A": 0, "B": 1}
        result = evaluate(circuit, inputs)
        self.assertEqual(result.output, 1)

if __name__ == '__main__':
    unittest.main()
