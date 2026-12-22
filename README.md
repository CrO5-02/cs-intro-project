# 逻辑门电路与真值表联动演示器

> **小组信息**：13 班 09 组（计算机与专业基础研讨小组作业）  
> **GitHub 仓库地址**：https://github.com/CrO5-02/cs-intro-project  
> **交付版本**：主分支源码 `1f99f10`（Windows x64 可执行程序见 [GitHub Releases](https://github.com/CrO5-02/cs-intro-project/releases/tag/windows-1f99f10)）

## 项目简介

输入逻辑表达式生成电路，或在「逆向搭建」里拖放逻辑门、连接引脚，再查看表达式和真值表。拨动开关可以追踪每一级信号，点击真值表中的一行也能反向设置开关。

**项目演示视频**：[仓库中的完整演示视频](docs/logic-gate-demo.mp4) · [GitHub 在线预览版](https://github.com/CrO5-02/cs-intro-project/raw/refs/heads/main/docs/logic-gate-demo.mp4)

**[下载 Windows x64 程序](https://github.com/CrO5-02/cs-intro-project/releases/download/windows-1f99f10/logic-gate-reverse-fixed-x64.exe)** · [发布页与校验文件](https://github.com/CrO5-02/cs-intro-project/releases/tag/windows-1f99f10) · [下载主分支源码 ZIP](https://github.com/CrO5-02/cs-intro-project/archive/refs/heads/main.zip)

Windows 64 位用户可直接双击 `logic-gate-reverse-fixed-x64.exe`，无需安装 Python。下载后可用 `Get-FileHash .\\logic-gate-reverse-fixed-x64.exe -Algorithm SHA256` 核对 [SHA256SUMS.txt](https://github.com/CrO5-02/cs-intro-project/releases/download/windows-1f99f10/SHA256SUMS.txt)。

![默认电路的 A 开关接通，真值表高亮 100，输出灯亮](images/current/default.png)

## 主要功能与课堂演示

- **逻辑表达式解析**：支持变量 `A–E`（最多 64 字符、8 个门）及 `AND`、`OR`、`NOT`、`NAND`、`NOR`、`XOR`、`XNOR` 七种逻辑门，支持括号嵌套与分步共用信号定义。
- **门电路自动绘制与信号追踪**：自动生成无交叉逻辑门电路图，拨动开关实时更新每条连线的 0/1 电平、输出灯状态与底部逐级求值步骤。
- **真值表双向联动**：完整枚举全部 $2^n$（2 至 32 行）输入组合，拨动开关自动滚动高亮对应行；点击任意一行也可反向同步开关状态。
- **逆向搭建画布**：支持拖放逻辑门、手动连线、回路检测、共用信号单次计数，以及窗口缩放时门体与中英文标注同步等比缩放。
- **预设例题与错误保护**：内置 9 组常用电路预设与「输入归零」；输入非法表达式时精准提示出错位置，同时保留当前正常电路可继续操作。

### 课堂演示步骤

1. 启动后，默认表达式为 `(A & !B) | C`。打开 A，真值表高亮 `100`，输出为 1。
2. 再打开 B，输入变为 `110`，输出变为 0。点击真值表的 `111` 行，C 自动打开，输出恢复为 1。
3. 载入「五输入电路」，对照 `11100` 和 `11101` 两行。点「输入归零」恢复全 0。

窗口较窄时可用「门电路」和「真值表」页签切换视图。滚动鼠标滚轮或点「＋」「−」缩放电路，点「适应窗口」恢复。开关也支持 Tab 聚焦后按空格。

[两输入电路](images/current/two-inputs.png) · [括号改变优先级](images/current/grouping.png) · [同一变量接两个引脚](images/current/fan-out.png) · [同或门](images/current/xnor.png) · [五输入真值表](images/current/five-inputs.png)

## 逆向搭建

点右上角「逆向搭建」，在当前窗口完成下列操作。

1. 将 AND、OR 拖入画布，也可以先点门库，再点画布放置。
2. 将 A 和 B 分别接到 AND 的两个输入端。将 AND 的输出和 C 接到 OR 的两个输入端，再把 OR 的输出接到最右侧的 Y。
3. 点「显示表达式和真值表」，核对 `(A&B)|C` 和 8 行真值表。点「返回电路演示」可直接返回原电路，本次运行中会保留已搭建的门和线。

从输出圆点拖到输入圆点，或依次点击两端，都可以连线。点击目标门体会连接第一个空输入。右击输入端可以断线。拖动门体可以调整位置，删除门会移除相连的线。出现回路或没有可用走线路径时，界面会提示原因。

下图用四个门搭出 `((A&B)|C)&(D|E)`。缩小窗口时，门体、门内英文、下方中文和标注间距一起缩小。恢复窗口后，已接好的线仍然保留。

![五输入四门逆向搭建画布](images/current/builder.png)

### 表达式与共用信号

- 变量为 A 至 E。普通表达式最多 64 个字符、8 个门。支持 `!A`、`A & B`、`A | B`、`NAND(A,B)`、`NOR(A,B)`、`XOR(A,B)` 和 `XNOR(A,B)`。优先级依次为非、与、或。括号和嵌套调用均可使用。
- 画布最多放置 8 个门，生成时只取接到 Y 的部分。共用输出按同一个门计数。分步表达式按顺序定义 S1、S2 等信号，以 Y 结束。每步一个门，最多 64 个字符，共计最多 8 步。
- 例如 `S1=!C; S2=S1&S1; S3=S2|S2; Y=S3&S3` 只有 4 个门和 1 个输入。C 为 0 时灯亮，C 为 1 时灯灭。普通输入框也能重新生成这组定义。提交错误表达式时，原电路仍可操作。

[查看四门共用信号](images/current/shared.png) · [查看窄窗口下的标注](images/current/narrow.png)

## 运行环境与启动方法

使用 Python 3.10 或更高版本和 Tkinter，无需安装第三方包。解压源码后，在包含 `app.py` 的目录运行以下命令。Windows 也可双击 `启动演示器.cmd`，该脚本会调用本机的 Python。

```powershell
python app.py
```

Debian 或 Ubuntu 可安装 `python3-tk`，并将命令中的 `python` 换为 `python3`。用 `python -m tkinter` 可检查图形环境。

## 测试与项目结构

```powershell
python -m unittest discover -s tests -v
```

[Windows 全部 27 项测试](https://github.com/CrO5-02/cs-intro-project/actions/runs/49607132759)已通过。桌面交互用例需要图形环境，运行结果中的跳过项不计入通过数。[Windows EXE 实测](https://github.com/CrO5-02/cs-intro-project/actions/runs/49604338301)覆盖逆向搭建、真值表回填、五输入 32 种组合、共用信号及拖动窗口缩放。

| 文件 | 职责 |
| --- | --- |
| `app.py` | 程序入口、预设、开关、真值表和视图切换 |
| `gate_builder.py` | 拖放、连线、走线检查、缩放和表达式生成 |
| `expr_parser.py` | 解析普通表达式和按顺序定义的信号 |
| `evaluator.py` | 计算信号并枚举真值表 |
| `circuit_view.py` | 绘制电路、分支、信号和输出灯 |
| `gate_art.py` | 按显示尺寸绘制抗锯齿门符号和输出灯 |
| `tests/` | 逻辑、搭建、窗口缩放及桌面交互测试 |

[项目需求与设计](Project_Requirements_and_Design.md) · [选题与分工](选题介绍与六人分工.md) · [走线专项验收](电路走线专项验收.md)

## 小组成员与分工

| 成员 | 负责内容 | 贡献记录 |
| --- | --- | --- |
| 程千城（组长） | 项目统筹、Git 管理与模块合并、PR #2 核心代码实现与逆向搭建发布 | [集成与发布](https://github.com/CrO5-02/cs-intro-project/commit/1f99f108d0054908040de3448b5312666b32ac29) |
| 陈长昊 | 负责表达式解析边界验证，编写并验证 8 组解析用例（4 组合法输入和 4 组非法输入），完成 [PR #2](https://github.com/CrO5-02/cs-intro-project/pull/2) 合并评审并归档 | [8 组用例归档提交](https://github.com/CrO5-02/cs-intro-project/commit/9339365e0a22c2682c2199f3b6c73a3a9f9a0af3) · [原始用例](docs/member2-original.txt) · [复测结果](docs/member2-parser.md) |
| 唐晨曦 | 逻辑求值与真值表 | [原始提交](https://github.com/CrO5-02/cs-intro-project/commit/76ad330eefb17f3dd760803dadf8a7fe388a4e12) · [手算与验证](docs/member3/README.md) |
| 李沅朴 | 电路绘制、走线优化 | [原始提交](https://github.com/CrO5-02/cs-intro-project/commit/9f81d330a742affbd1f10ececaafb0bd4a446a61) · [走线验收](电路走线专项验收.md) |
| 张容川 | 修改与门、或门的单元测试，用解析器生成电路并核对输出。负责验收与交付文档 | [修改测试用例](https://github.com/CrO5-02/cs-intro-project/commit/1b865afbbb4f36386c24f2bd77579c7f7618dace) · [PR #3](https://github.com/CrO5-02/cs-intro-project/pull/3) · [PR #6](https://github.com/CrO5-02/cs-intro-project/pull/6) |
| 庞子轩 | 主窗口与交互 | [原始提交](https://github.com/CrO5-02/cs-intro-project/commit/69b34cbc3c77a7173a744eff64c099ad39844a1f) · [12 月 4 日交互验收](docs/成员6-验收记录.md) |

成员验收材料保留当时的版本、截图与测试结果。当前版本的运行方法和下载链接见本页顶部。

[项目验收记录](docs/验收记录.md) · [AI 协作记录](AI_Prompts_Log.md)

## 许可

本作品仅供课程学习与交流使用。
