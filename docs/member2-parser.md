# 表达式解析与报错测试

## 陈长昊的原始测试记录

[陈长昊](https://github.com/Chen-changhao) 在 [PR #2](https://github.com/CrO5-02/cs-intro-project/pull/2) 中列出了四组合法输入和四组非法输入，并在[评审记录](https://github.com/CrO5-02/cs-intro-project/pull/2#pullrequestreview-6172558299)中确认八组测试均通过。

[陈长昊的八组原始用例与测试结论](member2-original.txt) · [原文归档提交](https://github.com/CrO5-02/cs-intro-project/commit/9339365e0a22c2682c2199f3b6c73a3a9f9a0af3)

## 主分支复测

2026 年 12 月 16 日，按 [`e9811f7`](https://github.com/CrO5-02/cs-intro-project/tree/e9811f7919378b3292aaa9f084783abd52026454) 的源码在 Tk 桌面逐项复测。合法输入逐行核对真值表和当前输出，非法输入检查错误位置和原电路是否保留。

| 表达式 | 复测结果 |
| --- | --- |
| `A & (B \| (C & D))` | 16 行全部正确 |
| `((!A)\|B)&C` | 8 行全部正确 |
| `A \| A & B` | 4 行全部正确 |
| `(!A) & A` | 2 行全部正确 |
| `(A\|B` | 第 5 个字符处缺少右括号 |
| `A\|B)` | 第 4 个字符处有多余的右括号 |
| `A # B` | 第 3 个字符不受支持 |
| `& \| !` | 第 1 个字符处缺少操作数 |

四组错误输入均保留了上一次生成的电路。

[返回项目首页](../README.md) · [项目验收记录](验收记录.md)
