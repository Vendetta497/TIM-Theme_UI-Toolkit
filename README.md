# TIM Theme_UI Toolkit | TIM 主题工具箱

一套针对 **Windows 版 TIM** 的主题改造脚本集合：经典浅色雪花主题、深色主题，以及资源配置覆盖不到的界面细节补丁（例如把深色模式下的底部「新消息预览条」改暗）。

本项目 fork 自 [Mo3ter/tim-windows-dark-mode](https://github.com/Mo3ter/tim-windows-dark-mode)，在其基础深色方案之上扩展了经典主题、深色匹配主题与若干界面精修。原理、格式与踩坑记录见 [`docs/`](docs/)。

> 本项目不是腾讯官方项目，为vibe coding所得，不包含 TIM 安装包、原始 DLL 或任何腾讯素材。请自行保留从本机 TIM 提取的原始备份。
> 
> 尚不清楚此工具是否会导致账号封禁，不过就笔者对使用TIM的经验来说，腾讯官方对TIM的涉及管理很少，笔者曾使用过其他的修改TIM工具软件也从未导致账号封禁，账号封禁概率应该较小，如遇到账号风险警告情况立马停止使用该工具
---
浅色模式
<img width="1627" height="967" alt="image" src="https://github.com/user-attachments/assets/de7fa0c6-a3ca-4e1a-a510-96cecd4a6119" />
深色模式
<img width="1672" height="941" alt="image" src="https://github.com/user-attachments/assets/0d43b24e-9863-496c-b9b4-46d9d79f0456" />

参考了远古版本（大约2.3）的TIM以及Telegram的界面
<img width="1637" height="960" alt="image" src="https://github.com/user-attachments/assets/684bac3d-bcd0-4fea-95a0-7decbddd717c" />


## 这个 fork 增加了什么

上游只做基础深色模式；本分支在此基础上增加了：

- **经典浅色雪花主题** —— 无尾气泡、经典蓝、冰蓝雪花聊天背景、斜切蓝色皮肤（[`tools/make_classic.py`](tools/make_classic.py) → `out_classic/`）。
- **深色匹配主题** —— 配色与经典浅色主题对齐的深色版本，含夜色雪花背景、深色气泡、圆形头像遮罩、自定义列表图标（[`tools/make_dark_matched.py`](tools/make_dark_matched.py) → `out/`）。
- **界面细节补丁** —— 通过 `gmdark.py` 的显式覆盖规则修正资源规则改不动的配色，例如深色模式下底部「新消息预览条」背景由浅蓝改为深蓝灰，文字保持白色（见 [`tools/gmdark.py`](tools/gmdark.py) 中的 `OVERRIDE`）。
- **主题状态与切换辅助** —— 记录当前主题、支持自动跟随系统主题切换（见下方「主题切换」说明，属于本地工具，非通用分发流程）。

---

## 功能一览

| 功能 | 入口 | 输出 | 适用版本 |
| --- | --- | --- | --- |
| 基础深色模式 | `build.ps1` | `out/` | TIM 3.5.0.22149 |
| 经典浅色主题 | `tools/make_classic.py` | `out_classic/` | 见下方版本说明 |
| 深色匹配主题 | `tools/make_dark_matched.py` | `out/` | TIM 3.5.1.22172 |
| 输入文字颜色补丁 | `tools/patch_input.py` | — | TIM 3.4.8.22124 |
| 图片/表情路径修复 | `tools/patch_paste_path.py` | — | TIM 3.4.8.22124 |
| 控件查询兼容补丁 | `tools/tim_accessibility.py` | — | TIM 3.5.1.22172 深色版 |
|后续可能会加的显示功能| 连续消息头像合并(左图为演示)|<img width="570" height="275" alt="image" src="https://github.com/user-attachments/assets/19ee7461-4be6-4f95-890f-dd9dbaf74ea8" />



---

## 支持的版本

- **TIM 3.5.0.22149**：上游基础深色方案所针对的版本。
- **TIM 3.5.1.22172**：本分支深色匹配主题与控件查询兼容补丁的实测版本。
- **TIM 3.4.8.22124**：输入文字、图片/表情路径等独立补丁的适用版本。

资源包和引擎补丁与 TIM 版本强相关。TIM 更新后必须重新验证，**不要跨版本直接套用**。

---

## 准备

- Windows，PowerShell 5 或以上
- Python 3，并安装依赖：

```powershell
python -m pip install Pillow numpy
```

- 本项目通过处理**本机 TIM 安装目录下**的资源工作。默认路径为 `C:\software\TIM`，请按实际安装位置修改命令中的 `-TimDir` 参数或脚本内的路径变量。

---

## 使用

### 1. 备份原始资源（首次必做）

```powershell
.\build.ps1 -TimDir 'C:\software\TIM' -Backup
```

脚本会把 `Res.rdb`、`Xtml.rdb`、`Data.rdb`、`Themes\Default.rdb` 复制到 `backup/`。**请永久保留这些备份**——还原和重新构建都依赖它们。

### 2. 构建并安装主题

经典浅色主题：

```powershell
python tools/make_classic.py          # 从备份解包、改造并打包到 out_classic/
```

深色匹配主题：

```powershell
python tools/make_dark_matched.py     # 从备份解包、改造并打包到 out/
# python tools/make_dark_matched.py --no-pack   # 只准备 src_dark/，不打包
# python tools/make_dark_matched.py --reuse-base # 复用已准备好的基础层
```

打包完成后，把生成的 `.rdb` 文件按对应关系覆盖到 TIM 资源目录，并重启 TIM：

| 生成文件 | 目标位置 |
| --- | --- |
| `out\Default.rdb` | `Resource.*\Themes\Default.rdb` |
| `out\Res.rdb` | `Resource.*\Res.rdb` |
| `out\Xtml.rdb` | `Resource.*\Xtml.rdb` |

基础深色模式（含引擎 DLL 补丁与清缓存，一步到位）仍沿用上游脚本：

```powershell
.\build.ps1 -TimDir 'C:\software\TIM' -Install
# .\build.ps1 -TimDir 'C:\software\TIM' -Install -SkipDllPatch   # 跳过 DLL 补丁
```

`build.ps1` 安装时会自动结束 TIM、替换资源、按需打 DLL 补丁、清理皮肤缓存并重启。

### 3. 还原

```powershell
.\build.ps1 -TimDir 'C:\software\TIM' -Rollback
```

经典主题脚本也可单独回滚气泡与 GMD：

```powershell
python tools/make_classic.py --revert
```

### 4. 清理缓存（关键）

TIM 会把解出的资源文本（含 `theme.xml`）缓存进 `%APPDATA%\Tencent\TIM\rdo.cache`，**改了 `.rdb` 也不会自动刷新**，过期缓存会让原始主题色静默复活。手动安装 `.rdb` 后请删除：

```
%APPDATA%\Tencent\TIM\rdo.cache
%APPDATA%\Tencent\TIM\loginrdo.cache
```

`build.ps1 -Install` 已自动处理这一步。

---

## 主题切换

仓库内记录了主题状态（`current_theme.state`）与切换日志（`theme_switch.log`）。实际切换脚本 `switch_tim_theme.ps1` 依赖本机计划任务与提权通道，路径按特定机器写死，**属于本地工具，未纳入上面的通用安装流程**。如需参考，请阅读脚本后按自己的环境修改 `$work`、`$timDir` 等路径：

```
powershell -File switch_tim_theme.ps1 -Mode auto|dark|light
```

- `auto`：跟随系统 `AppsUseLightTheme`，主题不一致时自动关闭 TIM、换肤、清缓存并重新打开（会中断当前会话）。
- `dark` / `light` 或 `-Instant`：立即应用并（重新）启动 TIM。
- 写入 Program Files 需要管理员权限；每次改动后自动重启 TIM。

---

## 目录结构

```text
.
├── build.ps1                 # 上游构建/安装/还原主脚本
├── backup/                   # 本机 TIM 原始资源备份（.rdb / .dll）
├── out/                      # 深色主题打包产物
├── out_classic/              # 经典浅色主题打包产物
├── src/ src_dark/ src_light/ # 解包并改造后的资源树（构建中间产物）
├── tools/
│   ├── rdb.py                # .rdb 解包/打包
│   ├── makedark.py           # 主题色改造
│   ├── gmdark.py             # .gmd 颜色覆盖（含界面细节显式修正）
│   ├── skinpatch.py          # 皮肤位图替换
│   ├── make_classic.py       # 经典浅色主题
│   ├── make_dark_matched.py  # 深色匹配主题
│   ├── patch_dll.py          # 引擎绘制补丁
│   ├── patch_input.py        # 输入文字颜色补丁
│   ├── patch_paste_path.py   # 图片/表情路径修复
│   ├── tim_accessibility.py  # 控件查询兼容补丁
│   └── ...                   # 其他分析与试验脚本
├── docs/                     # 格式、颜色路径、踩坑记录
│   ├── FORMATS.md
│   ├── CN-NOTES.md
│   ├── INPUT-WHITE.md
│   ├── PASTE-PATH.md
│   └── TRAPS.md
└── tests/                    # 测试脚本
```

---

## 更多说明

- [资源格式与颜色路径](docs/FORMATS.md)
- [中文技术笔记](docs/CN-NOTES.md)
- [输入文字补丁（TIM 3.4.8.22124）](docs/INPUT-WHITE.md)
- [图片和收藏表情路径修复（TIM 3.4.8.22124）](docs/PASTE-PATH.md)
- [排查注意事项与踩坑记录](docs/TRAPS.md)

---

## 注意事项

- 修改前务必备份原始文件；升级 TIM、重新构建或还原补丁前先撤销引擎 DLL 补丁。
- 引擎 DLL 补丁会修改本机文件，破坏厂商原始签名。依赖读屏的用户请勿启用控件查询兼容补丁。
- 遇到文件校验失败请停止操作，不要跳过校验。
- 本项目按 MIT 许可证开源，详见 [LICENSE](LICENSE)。

## 致谢

Fork 自 [Mo3ter/tim-windows-dark-mode](https://github.com/Mo3ter/tim-windows-dark-mode)，感谢上游在资源解包与深色绘制补丁上的工作。

