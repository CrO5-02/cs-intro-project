"""把逻辑表达式解析为按求值顺序排列的门电路。"""

import re
from dataclasses import dataclass, replace


MAX_LENGTH = 64
MAX_GATES = 8
VARIABLES = frozenset("ABCDE")
FUNCTION_GATES = frozenset({"NAND", "NOR", "XOR", "XNOR"})
TOKEN_PATTERN = re.compile(r"\s+|[A-Za-z]+|[!&|(),]|.")


@dataclass(frozen=True)
class Gate:
    id: str
    kind: str
    inputs: tuple[str, ...]


@dataclass(frozen=True)
class Circuit:
    variables: tuple[str, ...]
    gates: tuple[Gate, ...]
    output: str


class ExpressionError(ValueError):
    """用户可直接阅读的表达式错误。"""


@dataclass(frozen=True)
class Token:
    value: str
    position: int


def parse_expression(text: str) -> Circuit:
    if not text.strip():
        raise ExpressionError("请输入逻辑表达式。")
    if len(text) > MAX_LENGTH:
        raise ExpressionError(f"表达式最多 {MAX_LENGTH} 个字符，当前有 {len(text)} 个字符。")

    tokens = []
    for match in TOKEN_PATTERN.finditer(text):
        value = match.group()
        if value.isspace():
            continue
        if not (value.isascii() and value.isalpha()) and value not in "!&|(),":
            raise ExpressionError(f"第 {match.start() + 1} 个字符 {value!r} 不受支持。")
        tokens.append(Token(value, match.start() + 1))
    tokens.append(Token("", len(text) + 1))
    return _Parser(tokens).parse()


class _Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.index = 0
        self.variables: set[str] = set()
        self.gates: list[Gate] = []

    @property
    def current(self) -> Token:
        return self.tokens[self.index]

    def _take(self) -> Token:
        token = self.current
        self.index += 1
        return token

    def _expect(self, value: str, message: str) -> None:
        if self.current.value != value:
            raise ExpressionError(f"第 {self.current.position} 个字符处{message}")
        self._take()

    def parse(self) -> Circuit:
        output = self._parse_or()
        trailing = self.current
        if trailing.value == ")":
            raise ExpressionError(f"第 {trailing.position} 个字符处有多余的右括号 ')'。")
        if trailing.value:
            raise ExpressionError(f"第 {trailing.position} 个字符处有多余的记号 {trailing.value!r}，请检查运算符。")
        # 每个门在它的输入确定后加入。根节点是最后一个门，可直接命名为 Y。
        if self.gates:
            self.gates[-1] = replace(self.gates[-1], id="Y")
            output = "Y"
        return Circuit(tuple(sorted(self.variables)), tuple(self.gates), output)

    def _add_gate(self, kind: str, position: int, *inputs: str) -> str:
        if len(self.gates) == MAX_GATES:
            raise ExpressionError(f"第 {position} 个字符处超过逻辑门数量上限（{MAX_GATES} 个）。")
        gate_id = f"S{len(self.gates) + 1}"
        self.gates.append(Gate(gate_id, kind, inputs))
        return gate_id

    def _parse_or(self) -> str:
        left = self._parse_and()
        while self.current.value == "|":
            operator = self._take()
            left = self._add_gate("OR", operator.position, left, self._parse_and())
        return left

    def _parse_and(self) -> str:
        left = self._parse_not()
        while self.current.value == "&":
            operator = self._take()
            left = self._add_gate("AND", operator.position, left, self._parse_not())
        return left

    def _parse_not(self) -> str:
        if self.current.value == "!":
            operator = self._take()
            return self._add_gate("NOT", operator.position, self._parse_not())
        return self._parse_atom()

    def _parse_atom(self) -> str:
        token = self.current
        if token.value == "(":
            self._take()
            result = self._parse_or()
            self._expect(")", "缺少右括号 ')'。")
            return result
        if token.value in VARIABLES:
            self._take()
            self.variables.add(token.value)
            return token.value
        if token.value in FUNCTION_GATES:
            self._take()
            return self._parse_call(token)
        if token.value.isalpha():
            if len(token.value) == 1:
                raise ExpressionError(f"第 {token.position} 个字符处有未知变量 {token.value!r}，请使用 A～E。")
            raise ExpressionError(f"第 {token.position} 个字符处有未知门名 {token.value!r}。")
        raise ExpressionError(f"第 {token.position} 个字符处缺少操作数。")

    def _parse_call(self, name: Token) -> str:
        self._expect("(", f"缺少 {name.value} 参数的左括号 '('。")
        left = self._parse_argument(name)
        self._expect(",", f"缺少参数分隔逗号 ','。{name.value} 需要两个参数。")
        right = self._parse_argument(name)
        if self.current.value == ",":
            raise ExpressionError(f"第 {self.current.position} 个字符处有多余的参数。{name.value} 只接受两个参数。")
        self._expect(")", f"缺少 {name.value} 参数后的右括号 ')'。")
        return self._add_gate(name.value, name.position, left, right)

    def _parse_argument(self, name: Token) -> str:
        if self.current.value in {"", ")", ","}:
            raise ExpressionError(f"第 {self.current.position} 个字符处缺少参数。{name.value} 需要两个参数。")
        return self._parse_or()
