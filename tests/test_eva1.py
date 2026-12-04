import unittest
# 假设你的 evaluator.py 和 test_eval.py 在同一个目录下
# 如果不在同一个目录，可能需要调整导入路径
from evaluator import evaluate

class TestLogicGateEvaluation(unittest.TestCase):
    
    def setUp(self):
        """
        在每个测试方法运行前执行。
        可以在这里初始化一些通用的测试数据。
        """
        pass

    def test_and_gate(self):
        """
        测试与门 (AND)
        逻辑：只有当 A 和 B 都为 True 时，结果才为 True
        """
        # 假设 circuit 结构为 {'op': 'AND', 'args': ['A', 'B']}
        # 请根据你实际的电路数据结构修改这里
        circuit = {
            'op': 'AND',
            'args': ['A', 'B']
        }
        
        # 测试用例 1: True AND True -> True
        inputs_1 = {'A': True, 'B': True}
        result_1 = evaluate(circuit, inputs_1)
        self.assertTrue(result_1, "A=True, B=True 时，AND 结果应为 True")
        
        # 测试用例 2: True AND False -> False
        inputs_2 = {'A': True, 'B': False}
        result_2 = evaluate(circuit, inputs_2)
        self.assertFalse(result_2, "A=True, B=False 时，AND 结果应为 False")

    def test_or_gate(self):
        """
        测试或门 (OR)
        逻辑：只要 A 或 B 有一个为 True，结果就为 True
        """
        circuit = {
            'op': 'OR',
            'args': ['A', 'B']
        }
        
        # 测试用例 1: False OR True -> True
        inputs_1 = {'A': False, 'B': True}
        result_1 = evaluate(circuit, inputs_1)
        self.assertTrue(result_1, "A=False, B=True 时，OR 结果应为 True")
        
        # 测试用例 2: False OR False -> False
        inputs_2 = {'A': False, 'B': False}
        result_2 = evaluate(circuit, inputs_2)
        self.assertFalse(result_2, "A=False, B=False 时，OR 结果应为 False")

    def test_not_gate(self):
        """
        测试非门 (NOT)
        逻辑：结果与输入相反
        """
        circuit = {
            'op': 'NOT',
            'args': ['A']
        }
        
        # 测试用例 1: NOT True -> False
        inputs_1 = {'A': True}
        result_1 = evaluate(circuit, inputs_1)
        self.assertFalse(result_1, "A=True 时，NOT 结果应为 False")
        
        # 测试用例 2: NOT False -> True
        inputs_2 = {'A': False}
        result_2 = evaluate(circuit, inputs_2)
        self.assertTrue(result_2, "A=False 时，NOT 结果应为 True")

    def test_complex_circuit(self):
        """
        测试复合逻辑电路 (A AND B) OR C
        """
        # 构造嵌套的电路结构
        # 假设结构：{'op': 'OR', 'args': [{'op': 'AND', 'args': ['A', 'B']}, 'C']}
        circuit = {
            'op': 'OR',
            'args': [
                {'op': 'AND', 'args': ['A', 'B']},
                'C'
            ]
        }
        
        # 测试用例: (True AND False) OR True -> False OR True -> True
        inputs = {'A': True, 'B': False, 'C': True}
        result = evaluate(circuit, inputs)
        self.assertTrue(result, "(True AND False) OR True 结果应为 True")

if __name__ == '__main__':
    # 运行测试
    unittest.main()
