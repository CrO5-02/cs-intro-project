# 逻辑门电路与真值表联动演示器

##  项目简介

**《逻辑门电路与真值表联动演示器》** 是一个基于 Python 3 和 Tkinter 开发的交互式教育工具，旨在为大学计算机导论课程提供直观的数字化逻辑演示。

本项目允许用户输入自定义的逻辑表达式（例如 `A & B | C`），系统将自动解析并生成对应的逻辑门电路图。同时，程序提供了一个交互面板，用户可以通过操作输入开关（Toggle Switches）来改变输入变量的状态。右侧的真值表区域会实时联动更新，展示不同输入组合下的逻辑输出结果。

### 核心功能
- **表达式解析**：支持常见的逻辑运算符（与 `&`、或 `|`、非 `!` 等）。
- **电路可视化**：根据表达式自动生成对应的逻辑门电路示意图。
- **交互式真值表**：提供输入控件，实时计算并高亮显示当前输入对应的真值表行。
- **图形用户界面**：基于 Tkinter 构建，无需复杂的配置即可运行。
- ###运行成果展示<img width="1707" height="1280" alt="340b85ea02a05b0c6b664637544603db" src="https://github.com/user-attachments/assets/e61945a4-cf73-439b-b1df-67eb5b4f02d4" />
<img width="1707" height="1280" alt="ceda4f7ff13c2f5cac2b0a0dbc952426" src="https://github.com/user-attachments/assets/55ace86d-1a1b-4c6e-b977-fb69c37459a7" />
<img width="1707" height="1280" alt="812a32e7a50d47ec953bbd1be43a50cb" src="https://github.com/user-attachments/assets/79df6698-629c-4ae4-8e0b-e4df4b74253e" />
<img width="1707" height="1280" alt="30af590283fdd1db5088b598c31d0647" src="https://github.com/user-attachments/assets/d4bd0638-6139-42fd-b4f1-0fbe5516fa18" />
<img width="1707" height="1280" alt="b3374ed39379743088c8217eeb714ad3" src="https://github.com/user-attachments/assets/9c9fda01-2c21-4021-849d-470f1f68efa5" />


---

## ️ 环境要求

在运行本项目之前，请确保您的计算机满足以下环境要求：

- **操作系统**：Windows / macOS / Linux
- **Python 版本**：Python 3.8 或更高版本
- **依赖库**：
    - `tkinter`：Python 的标准 GUI 库（通常随 Python 默认安装）。
    - （可选）如果您使用了第三方绘图库或解析库，请在此处列出，例如 `matplotlib` 或 `pyparsing`。

> **注意**：如果您在 Linux 系统上运行，可能需要手动安装 Tkinter：
> ```bash
> sudo apt-get install python3-tk
> ```

---

##  如何运行项目

请按照以下步骤在本地启动应用程序：

1. **获取代码**
   克隆或下载本项目代码到您的本地机器。

2. **打开终端/命令行**
   进入项目根目录（即 `app.py` 所在的目录）。

3. **启动程序**
   执行以下命令启动主程序：

   ```bash
   python app.py
