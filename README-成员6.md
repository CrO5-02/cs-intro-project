# 成员 6 验收分支目录

本目录基于 `feature/logic-gate-demo`，只新增成员 6 的**验收文档、自动化测试和打包脚本**，
不改 `app.py` / `circuit_view.py` / `evaluator.py` / `expr_parser.py` 的业务代码。

## 目录内容

```
branch-member6/
├─ app.py / circuit_view.py / evaluator.py / expr_parser.py   # 原分支代码（未改）
├─ README.md / images/                                         # 原分支说明和截图
├─ tests/
│  ├─ test_logic.py / test_app.py                              # 原 17 项测试
│  └─ test_member6.py                                          # 新增 4 项成员 6 测试
├─ tools/
│  └─ member6_audit.py                                         # 22 项专项审计脚本
├─ docs/
│  ├─ 成员6-验收记录.md                                         # 验收报告
│  ├─ 真实代码-官方预览.jpg
│  └─ 真实代码-五输入真值表.png
├─ build_exe.ps1                                               # 测试 + PyInstaller 打包
└─ requirements-build.txt
```

## 快速验收

需要 Windows 图形桌面、Python 3.10+ 和 Tkinter。

```powershell
# 1. 原 17 项 + 新增 4 项，共 21 项
python -m unittest discover -s tests

# 2. 成员 6 专项审计（9 预设 / 归零 / 32 行 / 联动）
python tools\member6_audit.py

# 3. 启动程序
python app.py
```

预期结果：

- 单元测试：`Ran 21 tests ... OK`
- 专项审计：`合计 22/22 项通过`

> 测试会短暂打开 Tk 窗口，这是正常的；无显示器/远程无桌面环境会跳过 Tk 测试或报 Tk 错误。

## 本次验收结论

- 9 个预设全部通过，行数 8/4/8/4/4/4/4/8/32。
- 输入归零：9 个预设逐一验证，全部开关回 0、选中行回 `000…`、输出重算。
- 真值表联动：改输入选中行跟随；点击 `11101` 反向设置输入；五输入 32 行。
- 原 17 项测试 + 新增 4 项 = **21/21 通过**；专项审计 **22/22 通过**。
- 未发现成员 6 范围内的功能缺陷。

详情见 [`docs/成员6-验收记录.md`](docs/成员6-验收记录.md)。

## 打包

```powershell
powershell -ExecutionPolicy Bypass -File .\build_exe.ps1
```

产物：`dist/逻辑门电路演示器.exe`（PyInstaller onefile，约 12.5 MB，未签名）。

> 这台验收机开启了 Smart App Control，未签名 EXE 会被拦截；本次实际可运行的免安装版
> 已放在交付目录 `../actual/.../dist/` 中。换一台未开 SAC 的电脑可直接运行 EXE。

## 合入方式

如果直接在仓库里开分支：

```powershell
git checkout feature/logic-gate-demo
git pull
git checkout -b feature/member6-acceptance

# 把本目录内容覆盖到仓库根目录后：
git add docs tests/test_member6.py tools/member6_audit.py build_exe.ps1 requirements-build.txt
git status
git commit -m "test: add member 6 acceptance audit and packaging script"
git push -u origin feature/member6-acceptance
```

也可以在 GitHub 网页上新建分支，把 `docs/`、`tests/test_member6.py`、`tools/`、`build_exe.ps1`
这几个新增文件上传后发起 Pull Request。

> 不要提交 `dist/`、`build/`、`__pycache__/`；仓库 `.gitignore` 已经忽略它们。
