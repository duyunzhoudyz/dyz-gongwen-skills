<!-- README_SYNC: source=working-tree; updated=2026-12-23 -->

<div align="center">

简体中文 · [English](README_EN.md)

# 公文 Skills · dyz-gongwen-skills

<a href="https://duyunzhoudyz.github.io/dyz-gongwen-skills/assets/promo/redline.mp4"><img src="docs/assets/promo/redline.webp" width="960" alt="29 秒动画《红线》：一条红线划掉 AI 腔，把素材里的数牵进总结，缺的数标【待补】，再按 GB/T 9704 排成红头文件" /></a>

<sub>29 秒看懂它做什么。点画面看有声高清版。示例内容为虚构，画面字体为示意。</sub>

给机关、学校、企事业单位写材料的 26 个 AI Skill：事实只用你给的素材，格式按 GB/T 9704 国标，13 类机检规则把关，涉密内容先停手提醒。支持 7 种 Agent 工具、网页大模型提示词版，以及政务内网离线使用。

作者：[duyunzhoudyz](https://github.com/duyunzhoudyz) · 个人与非商业免费，商业使用需授权；转载和再分发请保留本署名。

如果这个项目解决了你的实际问题，点一个 [Star](https://github.com/duyunzhoudyz/dyz-gongwen-skills/stargazers)，方便以后回来，也让更多有同样需求的人更容易发现它。

[![GitHub stars](https://img.shields.io/github/stars/duyunzhoudyz/dyz-gongwen-skills?style=flat&logo=github&label=Stars)](https://github.com/duyunzhoudyz/dyz-gongwen-skills/stargazers)
[![CI](https://github.com/duyunzhoudyz/dyz-gongwen-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/duyunzhoudyz/dyz-gongwen-skills/actions/workflows/ci.yml)
[![License: PolyForm NC](https://img.shields.io/badge/License-PolyForm%20NC%201.0-blue.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-1.6.0-orange)](CHANGELOG.md)
[![Skills](https://img.shields.io/badge/skills-26-brightgreen)](#技能地图)
[![Platforms](https://img.shields.io/badge/platforms-7%20Agent%20tools%20%7C%20web%20LLM%20%7C%20intranet-lightgrey)](#快速开始)

[年底写总结](#年底写总结从这里开始) · [快速开始](#快速开始) · [信创内网](#信创与政务内网离线使用) · [技能地图](#技能地图) · [直接这样说](#直接这样说) · [效果](#效果) · [常见问题](#常见问题) · [关注与交流](#关注与交流)

</div>

> **保密提示**：涉密信息严禁输入任何联网 AI 工具。处理内部材料请使用单位内网部署的模型；本项目的提示词版和离线包可以直接在内网使用。详见 [使用须知](使用须知.md)。

<div align="center">

<img src="docs/assets/hero-before-after.png" width="860" alt="AI 腔通知经过 dyz-gongwen-skills 处理前后对比：P0 必改 5 处降到 0，P1 建议改 31 处降到 0，生成国标红头 docx" />

*示例为虚构的区教育局通知，完整过程见 [examples/B-AI稿体检](examples/B-AI稿体检/)；成稿截图为近似渲染，实际字体以本机安装为准。*

</div>

<!-- AD-SLOT -->
## 广告赞助

<table>
<tr>
<td width="180"><a href="https://www.16688.store/shop/SUB4AI"><img src="docs/assets/sponsors/sub4ai.png" alt="Sub4AI" width="150"></a></td>
<td><a href="https://www.16688.store/shop/SUB4AI">Sub4AI</a>：主营 AI 订阅与数字权益（主流 AI 订阅直充、AI 成品号、工具与软件权益），支持自助选购，多数商品自动发货。团队与机构采购见 <a href="https://sub4ai.com">sub4ai.com</a>，支持对公结算与开票。</td>
</tr>
<tr>
<td width="180"><a href="https://1keyapi.com"><img src="docs/assets/sponsors/1keyapi.png" alt="1KeyAPI" width="150"></a></td>
<td><a href="https://1keyapi.com">1KeyAPI</a>：稳若基建，并发无阻，专为科研评测与生产构建；一个 Key 接入国内外主流模型，兼容 OpenAI 与 Anthropic 协议，人民币按 Token 计费，支持对公转账、开具发票。中国大陆用户请按所在地法律法规与平台服务条款按需使用。</td>
</tr>
</table>
<!-- /AD-SLOT -->

---

## 年底写总结，从这里开始

不用先把素材整理漂亮，想到哪记到哪的工作记录，加上报表，就能开始。下面几行取自[医院科室年终总结示例](examples/A-医院科室年终总结/)（材料全部虚构）：

| 你手里的素材 | 写进总结的样子 |
|---|---|
| “PCI 1—11月做了612台，去年同期是538台，比去年多了不少。” | 1—11月完成PCI 612台，上年同期为538台，同比增长13.8%，增加74台。 |
| 报表里 CMI 本年一格空着，备注“今年的病案科还没给” | 标【待补】，并写明找病案科要 |
| “下半年整改……现在应该上来了，具体数要问质控办。” | 只写上半年 91.8%、未达到 95% 的要求和整改做法，不写“已提升” |

复制这句话，附上素材就能开始：

```text
写一篇科室年度工作总结，2000 字左右，素材在附件里，不要编数据，缺的数标出来并告诉我找谁要。
```

不装工具的，把 [综合材料一站式](dist/prompts-bundles/02-综合材料一站式.md) 全文贴进网页大模型，再发这句话和素材。述职、对照检查要写本人经历，没给事例时只出提纲，不代编。素材里有患者、学生等个人信息的，先脱敏再发；涉密和内部材料不要输入联网 AI。

---

## 这是什么，和直接让 AI 写有什么不同

dyz-gongwen-skills 是一套公文写作 Skill，共 26 个（17 个核心 + 5 个行业包 + 4 个专项包）。装进 Claude Code、Codex、Cursor 等 Agent 工具后，你用日常话提需求，它按文种和单位规矩起草、改稿、核稿、排版；没有这些工具的，把提示词贴进 DeepSeek、豆包、Kimi 等网页大模型或单位内网模型也能用。

和直接让 AI 写的区别：

| 环节 | 直接让 AI 写 | 用这套 skill |
|---|---|---|
| 数据与案例 | 缺了就编 | 只用你给的材料，缺的标【待补】。v1.0 评测 136 条防编造用例，装 skill 编造 0 次，不装 66 次 |
| 格式 | 自己排，缺字体易乱版 | GB/T 9704-2012 七种版式 Word；缺字体如实告知，不静默顶替。同台评测版式审计 97.2 分，次优 79.6 分 |
| 文风 | AI 腔、碎短句、动辄“必须/严禁” | 内置开篇站位、长短句改法与 6 篇节奏范文；13 类机检覆盖 41 种文书，对照 300 篇公开公文语料校准句长与强制词密度 |
| 态度 | 模棱两可（动辄“可能”“建议考虑”）、加免责声明 | 措辞按上行、平行、下行分层明确；需核实事项放到正文外的起草说明，正文干净 |
| 保密 | 无拦截 | 密级标识、“内部资料”“工作秘密”字样先停手提醒；提示词版与离线包可在内网使用 |
| 轻重 | 一刀切 | 1000 字内轻快件一步直出；标准件先跑机检，超标才加跑润色核稿；重型件八关深审 |
| 单位差异 | 通用模板 | 7 类单位画像、5 种角色模式、5 个行业包与 4 个专项包（机关办理答复、国企一线安全、组织人事外围、群团），各配专用机检（医院 42 条、国企 40 项、中小学 39 条、高校 12 条、办理答复 12 条、组织人事 8 条、一线安全 6 条、群团 6 条等） |

可核实的证据：

- 规则可溯源：每条格式、标点、数字规则标注条款号，整理在 [shared/rules/](shared/rules/)；机检引擎 13 类检查、41 种文书（[gongwen_lint.py](shared/scripts/gongwen_lint.py)）。
- 测试：全仓库 3497 项单元测试通过（1 项 Windows 符号链接用例跳过），CI 门禁含校验、测试与零外联审计。
- 评测：v1.0 全量 372 条用例、2671 项检查，装 skill 通用检查通过率 99.1%，不装 68.7%；与 8 个同类项目同台对比见[效果](#效果)。
- 离线：信创工具箱只监听 127.0.0.1，不联网、不保存正文；全部离线脚本通过代码级零外联自动审计（`security_audit.py --strict`，每次提交自动拦截任何联网代码）；8 条防线抽测在 deepseek-chat 上双模式 8/8 通过。
- 局限也写在明处：银河麒麟/统信 UOS 真机验收尚未完成；评测评审是 LLM 不是人工；姓名识别是启发式检查。详见[效果](#效果)与[常见问题](#常见问题)。

怎么用？三步：选环境装好（或复制提示词），直接说需求，要 Word 就说“排成红头”。下面[快速开始](#快速开始)按环境给出可复制的命令。

---

## 快速开始

### 30 秒按轻重选用法

不用先记 26 个 skill 的名字，按手头材料对号入座：

| 手头要办的事 | 最省事的用法 |
|---|---|
| 写一份简单会议通知、事务通知、批复、复函或签报（1000 字内） | 直接说需求，`gongwen-draft` 走快路径一步成稿；要打印或发群，可用 `gongwen-format` 生成单文件 HTML（零依赖，浏览器直接打印、存 PDF 或复制） |
| 写总结、讲话、调研、经验、党建等长文 | 直接说需求，`gongwen-report` / `gongwen-speech` / `gongwen-party` 成稿并跑机检，超标再加润色或核稿（缺本人事例的述职、对照检查先给提纲） |
| 手里已有 AI 初稿，要改得能发 | 发给它说明“去 AI 味、把把关”，依次过 `gongwen-direct` → `gongwen-humanize` → `gongwen-review` |
| 原稿是 Word，要让领导看清改了哪里 | 改稿时说“带修订痕迹”，`gongwen-polish` / `gongwen-humanize` / `gongwen-direct` / `gongwen-review` 把改动写成 Word 原生修订，在 Word、WPS 的“审阅”里逐条接受或拒绝（原稿不动；只要批注不改正文的，交 `gongwen-format` 写批注） |
| 正式红头送签或归档 Word | 送签前先用 `gongwen-review` 核一遍，再用 `gongwen-format` 生成 GB/T 9704 国标 `.docx`（缺字体如实告知，不静默替换） |
| 不想装工具，或在单位内网电脑上用 | 网页大模型直接复制 [dist/prompts-bundles/](dist/prompts-bundles/) 里的单对话合集；内网电脑解压离线包后，双击 `xinchuang/启动工具箱.bat`（Linux 双击 `xinchuang/启动工具箱.sh`）在浏览器里用 |

### 三步用起来

1. 选你的环境：Agent 工具用方式一/二/三安装；网页大模型用方式四复制提示词；内网电脑看[信创与政务内网](#信创与政务内网离线使用)。
2. 直接说需求，不用记 skill 名。例如：“写一篇科室年度工作总结，2000 字左右，素材在附件里，不要编数据。”更多说法见[直接这样说](#直接这样说)。
3. 要正式交付就说“排成红头 Word”或“生成 HTML 通知”；送签前说“帮我核一遍稿”。

### 按环境选入口

| 你在用什么 | 最直接的用法 |
|---|---|
| 银河麒麟 / 统信 UOS / 内网 Windows + WPS（禁用 Agent） | 下载离线包，一条命令启动本机零联网工具箱，见[信创与政务内网](#信创与政务内网离线使用) |
| DeepSeek、豆包、Kimi 等网页版，或单位内网大模型 | 不用安装，复制提示词，见[方式四](#方式四网页大模型与内网模型不用安装) |
| Claude Code | 插件市场两行命令，见[方式二](#方式二claude-code-插件市场) |
| Codex、Cursor、Gemini CLI、GitHub Copilot、Qwen Code、Kimi Code CLI | 一键安装脚本，见[方式一](#方式一一键安装脚本windowsmacoslinux) |
| WorkBuddy、豆包工作、DeepSeek Harness、Trae、CodeBuddy 等 Agent，或不想敲命令 | 复制一句话让 Agent 自己装，见[方式五](#方式五让-agent-自己装) |

Trae、CodeBuddy 的 skills 目录路径尚未完全核实，一键脚本提供了对应目标（`--target trae`、`--target codebuddy`），可以试用，遇到问题请提 Issue。

### 方式一：一键安装脚本（Windows、macOS、Linux）

> 国内下载提示：有 Git 的直接复制下方整段命令；没装 Git 或克隆较慢的，打开 [Releases 页面](https://github.com/duyunzhoudyz/dyz-gongwen-skills/releases) 下载 `dyz-gongwen-skills-offline-1.6.0.zip`（或点本页上方绿色 Code → Download ZIP），解压后在文件夹里执行安装命令。

Windows（在解压后的文件夹地址栏输入 `powershell` 回车，整段粘贴）：

```powershell
git clone https://github.com/duyunzhoudyz/dyz-gongwen-skills.git
cd dyz-gongwen-skills
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

macOS / Linux（终端整段粘贴；银河麒麟、统信 UOS 等国产 Linux 同用此命令，安装脚本没有专门的信创目标）：

```bash
git clone https://github.com/duyunzhoudyz/dyz-gongwen-skills.git
cd dyz-gongwen-skills
bash install.sh
```

已从 Releases 下载解压 ZIP 的，跳过前两行，在解压目录里直接运行最后一行。

脚本会检查 Python（3.9+），询问是否安装排版依赖，然后把 17 个核心 skill 装进本机找到的全部 Agent 工具。只想预览会装到哪里而不写入文件：Windows 末尾加 `-WhatIf`，macOS/Linux 加 `--dry-run`。

查看支持哪些工具，或只装到某一个工具（以 Qwen Code 为例；macOS / Linux 将 python 换为 python3）：

```bash
python tools/install.py --list-targets
python tools/install.py --target qwen
```

### 方式二：Claude Code 插件市场

```text
/plugin marketplace add duyunzhoudyz/dyz-gongwen-skills
/plugin install gongwen@dyz-gongwen-skills
```

### 方式三：npx skills（需要 Node.js）

```bash
npx skills add duyunzhoudyz/dyz-gongwen-skills
```

### 方式四：网页大模型与内网模型（不用安装）

无需命令行，打开下面任一目录，复制全文粘贴到 DeepSeek、豆包、Kimi 或单位内网大模型对话开头即可：

| 你的对话场景 | 复制哪个目录 | 说明 |
|---|---|---|
| 一个对话走完起草、去腔、核稿 | [dist/prompts-bundles/](dist/prompts-bundles/) | 4 套单对话合集（法定公文 / 综合材料 / 核稿润色 / 落实整改），不用来回切对话 |
| 内网模型系统提示词框有字数限制（4K～8K） | [dist/prompts-lite/](dist/prompts-lite/) | 26 份手写精修精简版，每份 ≤4000 字 |
| 需要单技能完整规则与条款细节 | [dist/prompts/](dist/prompts/) | 26 份完整提示词（每份约 2 万～2.9 万字符），第一次从 `gongwen.md` 开始；换站时粘贴对话给出的交接卡 |

### 方式五：让 Agent 自己装

适用于 WorkBuddy、豆包工作、DeepSeek Harness、Cursor、Trae、CodeBuddy 等能读写本机文件的 Agent。把下面这段话发给它：

```text
请帮我安装这套公文写作 skill：https://github.com/duyunzhoudyz/dyz-gongwen-skills
把 skills/ 目录下的 17 个核心 skill 装到你自己的技能目录，每个 skill 的文件夹要完整复制。
行业包和专项包先不装（名单见仓库 README）。装好后告诉我装到了哪里、有哪些可用。
```

需要行业包的，在最后加一句，例如“再加装 gongwen-hospital”。装好后新开一个对话，直接说“帮我写一份年终总结”就行。

如果它说装不了，就手动上传：WorkBuddy 在“技能 → 添加技能 → 上传技能”，豆包工作在“技能 → + 添加 → 上传技能”，选 `skills/` 里需要的那个技能文件夹（要求压缩包的，把文件夹里的内容压缩成 zip）。这两个工具的安装我们还没有逐一实测，遇到问题请提 Issue。

### 选装行业包

行业包（hospital、university、k12、soe、grassroots）和专项包（reply 办理答复、worksite 一线安全、personnel 组织人事、quntuan 群团）装在核心 skill 之上，按需选装。以医院为例，直接复制对应一行：

```text
/plugin install gongwen-hospital@dyz-gongwen-skills
```

```bash
bash install.sh --pack hospital
```

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1 --pack hospital
```

一键脚本支持多选（`--pack hospital --pack soe`），可选 `hospital`、`university`、`k12`、`soe`、`grassroots`、`reply`、`worksite`、`personnel`、`quntuan`，装全部用 `--pack all`；网页版直接复制 `dist/prompts/` 或 `dist/prompts-lite/` 中对应行业包文件（如 `gongwen-hospital.md`、`gongwen-reply.md`）。

### 从旧版升级

拿到新版仓库或离线包后，把当初的安装命令原样再跑一遍就行，不用加 `--force`。

重跑安装器时，内容没变的 skill 会显示“已是最新”，有变化的会先备份再更新；以前装过的行业包即使这次命令里没再点名，也会一起升级，计在“顺带更新”里（避免新旧版本混用）。旧版本会自动备份到 skills 目录旁边的 `gongwen-backups/<时间戳>/`（比如 skills 在 `~/.claude/skills`，备份就在 `~/.claude/gongwen-backups/`），不再留在 skills 目录里。确认新版用着没问题后，可以自己删掉备份文件夹。运行结束会打印一段汇总，写明新装、已更新、已是最新、顺带更新、移走旧备份各多少个；只有确实产生备份或移走旧备份时才会显示备份位置，没有备份时会提示“本次没有产生备份。”。

按当初的安装方式选一种照做：

**1. 用 Git 装的**

1. 打开之前克隆出来的 `dyz-gongwen-skills` 文件夹（Windows 在文件夹地址栏输入 `powershell` 回车；macOS / Linux 在该文件夹打开终端）。
2. 拉取最新代码，然后原样重跑安装命令（不用加 `--force`）：

Windows（PowerShell）：

```powershell
git pull
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

macOS / Linux（终端）：

```bash
git pull
bash install.sh
```

3. 等命令跑完，核对结尾打印的汇总即可；有更新或移走旧备份时，下面会一并列出备份位置，没有变化则会提示“本次没有产生备份。”。

**2. 下载 ZIP 或离线包装的**

1. 到 [Releases 页面](https://github.com/duyunzhoudyz/dyz-gongwen-skills/releases) 下载新版离线包（或点本页上方绿色 Code → Download ZIP），解压到一个新文件夹。
2. 在解压后的文件夹里，把当初的安装命令原样再跑一遍（不用加 `--force`）：

Windows（在解压后的文件夹地址栏输入 `powershell` 回车）：

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

macOS / Linux（在解压目录打开终端）：

```bash
bash install.sh
```

3. 跑完查看结尾汇总即可：有变化的会记在“已更新”或“顺带更新”里，内容相同的会显示“已是最新”。

**3. 把提示词粘进网页版用的**

1. 在新版仓库或新版离线包的 `dist/prompts-bundles/`、`dist/prompts-lite/` 或 `dist/prompts/` 里，打开你要用的提示词文件，全选复制。
2. 在 DeepSeek、豆包、Kimi 或单位内网大模型里新开对话贴进去；如果平时放在“项目 / 预设指令”里，把旧的那份删掉，换成新版。

**以前用 `--force` 升级过的请注意**

如果你之前用 v1.3.0 或更早的安装器加 `--force` 升级过，skills 目录里会留有名字带 `.bak-` 的旧文件夹，可能让旧版和新版同时生效。用新版安装器原样重跑一次，它会自动把这些旧文件夹移到 `gongwen-backups/legacy/`，不用自己去目录里翻找。

**如果以前在 skill 文件夹里放过自己的文件**

如果你曾在已安装的 skill 文件夹里放过自己加的模板、资料等文件，升级时它们会和旧版本一起移进备份文件夹，不会自动带到新版里。安装器会在输出里提示“新版没有的文件（包括你自己加的文件）”一共有几个、列出文件名（超过 5 个时显示前 5 个）以及它们在备份里的具体路径，需要的话直接去那个路径拷回来就行。

### 信创与政务内网（离线使用）

适配状态如实说明：已完成离线/零依赖适配与本机自测；银河麒麟、统信 UOS 真机验收尚未完成。

面向国产系统、政务内网或禁用自主智能体的办公电脑：全部由使用者手动触发，无后台常驻、无外联调用。先从 [Releases 页面](https://github.com/duyunzhoudyz/dyz-gongwen-skills/releases) 下载 `dyz-gongwen-skills-offline-1.6.0.zip`（也可由信息中心上传至内网共享盘），解压后按场景复制下方指令。

#### 办公人员：一键启动本机零联网工具箱

只监听 `http://127.0.0.1:8765`，不联网、不调模型、不保存正文（个别功能仅在本机临时目录瞬时处理、用后即删）。一个本地网页里完成：提示词一键复制、导入 `.docx`/`.txt`、涉密强拦截、多标签页隔离双向脱敏还原、八关机检与文风指纹体检、事实核对、12 档行业专检（含 4 个专项包）、字体自检、HTML 轻排版、国标 Word（无 `python-docx`/`lxml` 时自动降级内置零依赖排版，龙芯同样可用）、OFD 体检、生成 Word 修订稿（原稿 .docx 加改后正文）。

银河麒麟 / 统信 UOS / 国产 Linux（双击 `xinchuang/启动工具箱.sh` 或 `.desktop`，或在解压目录右键打开终端粘贴）：

```bash
bash xinchuang/启动工具箱.sh
```

内网 Windows（双击 `xinchuang\启动工具箱.bat`，或在解压目录地址栏输入 `powershell` 后粘贴）：

```powershell
.\xinchuang\启动工具箱.bat
```

不想开工具箱，单条命令直接排 HTML / 做机检 / 查 OFD（全零依赖，纯 Python 标准库；Windows 下把 `python3` 换为 `python`）：

```bash
python3 skills/gongwen-format/scripts/build_html.py draft.txt -o output.html
python3 skills/gongwen-review/scripts/gongwen_lint.py draft.txt --fingerprint --baseline
python3 skills/gongwen-format/scripts/ofd_check.py output.ofd
```

电脑完全没装 Python 且禁用 WPS 宏（零命令）：

- 排版：双击打开 [xinchuang/templates/](xinchuang/templates/) 里的 5 套 GB/T 9704 空白 `.docx` 模板（白头、红头、纪要、签报、综合材料）粘贴文字；允许用宏时可用 `skills/gongwen-format/assets/wps_gongwen_macro.js`；Linux 字体与 WPS 菜单对照见 `skills/gongwen-format/references/xinchuang.md`。
- 写稿：复制 [dist/prompts-bundles/](dist/prompts-bundles/)（4 套单对话合集）或 [dist/prompts-lite/](dist/prompts-lite/)（26 份 ≤4000 字精简版）贴入单位内网大模型对话。

<details>
<summary><strong>信息中心管理员：离线包构建、入网复核、防线抽测与内网知识库部署（点击展开）</strong></summary>

外网机一键打包信创离线包（自动附带《安全自查报告.md》《SHA256SUMS.txt》、[入网评估与部署指引](xinchuang/单位信息中心入网评估与部署指引.md) 与 [15 分钟真机验收清单](xinchuang/信创真机验收清单.md)）：

```bash
python3 tools/build_prompts.py --xinchuang --offline
```

如需把国标 Word 完整排版依赖（python-docx、openpyxl、lxml）的离线 wheel 一并收入离线包（预下载 x86_64、飞腾・鲲鹏 ARM64、Windows 三个平台 × Python 3.9～3.13，共 15 组 `wheelhouse/<架构>/py<版本>/`；龙芯 loongarch64 因 PyPI 暂无 lxml wheel 不下载，只生成含系统包安装步骤的 `INSTALL.txt`，需从内网系统源装 `python3-docx python3-openpyxl python3-lxml`，或自动降级零依赖排版）：

```bash
python3 tools/build_wheelhouse.py --arch all
python3 tools/build_prompts.py --xinchuang --offline
```

信息中心 30 秒入网复核（解压离线包 `dyz-gongwen-skills-offline-*.zip` 后校验文件哈希，并核阅包内根目录自带的《安全自查报告.md》）：

```bash
sha256sum -c SHA256SUMS.txt
```

如使用完整源码仓库（`git clone` 或上方 `Code → Download ZIP`），可独立复跑零外联 AST 静态审计与内网大模型 8 条防线抽测（适配 vLLM / Ollama / SGLang / 昇腾 MindIE 等 OpenAI 兼容接口；无系统提示词框的内网网页对话保留 `--system-mode first-message`）：

```bash
python3 tools/security_audit.py --strict
python3 evals/xinchuang/smoke_eval.py --base-url http://127.0.0.1:8000/v1 --model deepseek-r1-32b --system-mode first-message
```

内网知识库统一入口（Dify / MaxKB / FastGPT / 扣子开源版）：导入 [dist/rag-kb/](dist/rag-kb/) 的 16 文件 500 片知识切片（Dify 可直接导入已关闭 Agent 模式的 `dify-app-template.yml`），全单位干部通过内网浏览器访问，个人电脑零安装。详见 [evals/xinchuang/](evals/xinchuang/) 与[入网评估与部署指引](xinchuang/单位信息中心入网评估与部署指引.md)。

</details>

### 排版依赖与卸载

完整 Word 七种版式和 Excel 图表需要 Python 3.9+ 及 `python-docx`、`openpyxl`。官方源较慢时，国内用户可直接复制下方清华源命令安装：

```bash
pip install -i https://pypi.tuna.tsinghua.edu.cn/simple python-docx openpyxl
```

没有装这些依赖或没有 Python 也能用，见上方信创零依赖方案。

体检：不确定装的是哪一版、是否装全，运行 `python tools/install.py --doctor`（或给一键脚本加 `--doctor`）。它只读不写，列出各工具里已装的本项目 skill、版本、与本仓库是否一致，以及 Python、排版依赖和标准字体。

卸载：通过方式一或 `tools/install.py` 安装的，在原安装命令末尾加 `--uninstall` 预览清单，确认后再加 `--yes` 删除；Claude Code 插件市场安装的用 `/plugin uninstall gongwen@dyz-gongwen-skills`。

---

## 技能地图

17 个核心 skill 装在一个插件里，5 个行业包和 4 个专项包按需选装。4 个专项包均为 Beta：gongwen-reply 为 v1.4.0 新增，gongwen-worksite、gongwen-personnel 为 v1.5.0 新增，gongwen-quntuan 为 v1.6.0 新增；其余 22 个均为 Stable。

<details>
<summary>Stable / Beta 的判定标准</summary>

Stable = 真实模型评测 A 组期望通过率 ≥ 80%、编造经复核为 0、触发评测正例 ≥ 9/10 且反例 10/10。行业包另需满足工程门槛：references 必备文件齐全且带核验日期；行业事实注明出处与年份；evals 中审稿、保密、防编造用例各 ≥ 3 条，转交边界用例 ≥ 2 条；配有机检脚本的要有必错和必过标本测试；提示词版不超过 29000 字符。Beta = 样例测试通过，尚未全部达标。升级后持续收集一线测试者反馈和人工盲评，收到确认的严重问题（如编造、红线错误）时降回 Beta。详见 [CONTRIBUTING.md](CONTRIBUTING.md)。

</details>

每个 skill 的完整规则见其目录下 SKILL.md（Agent 读）与 README.md（人读）。下表“触发场景”摘自各 SKILL.md 的 description，供 Agent 路由参考。

**入口与配置**

| Skill | 用途 | 触发场景 | 成熟度 |
|---|---|---|---|
| [`gongwen`](skills/gongwen/) | 总入口：判断单位、角色、文种和行文方向，规划路线；首次使用 3 问建简版画像 | “督查要来准备啥”“最近要写什么”；网页版问“下一步粘贴哪个提示词” | Stable |
| [`gongwen-profile`](skills/gongwen-profile/) | 单位画像完整建档；学本单位历史稿文风；归纳领导改稿偏好；管理禁用词 | “建个完整的单位画像”“学学我们单位的文风”“领导改过的稿子你学一下”“加个禁用词” | Stable |

**起草**

| Skill | 用途 | 触发场景 | 成熟度 |
|---|---|---|---|
| [`gongwen-draft`](skills/gongwen-draft/) | 法定公文：通知、请示、报告、函、通报、批复、意见、签报、决定、通告、公告；1000 字内轻快件一步直出 | “写个请示”“给财政局发个函”“发个会议通知”“这事用请示还是报告” | Stable |
| [`gongwen-report`](skills/gongwen-report/) | 综合文稿：总结、计划、工作要点、汇报、调研报告、经验材料、述职述责述廉、实施方案、大会报告 | “写年终总结”“弄个汇报材料”“写述职”“明年计划”“把各科室材料汇总” | Stable |
| [`gongwen-speech`](skills/gongwen-speech/) | 讲话类：领导讲话、主持词、致辞、表态/交流/代表发言；按时长定字数（约 200 字/分钟），写成口语稿 | “写讲话稿”“准备 15 分钟发言”“开学典礼致辞”“写主持词” | Stable |
| [`gongwen-party`](skills/gongwen-party/) | 党建与组织生活：对照检查、党建报告、党课、研讨发言、心得汇报、“三会一课”记录整理；无本人事例只给提纲 | “写对照检查”“备个党课”“搞个主题党日方案”“写篇心得”“把支部会记录理一理” | Stable |
| [`gongwen-brief`](skills/gongwen-brief/) | 信息简报：政务信息、简报、新闻稿、公众号推文；长材料压成信息；评估能否被采用 | “报个政务信息”“编一期简报”“写篇新闻稿”“把材料压成 800 字信息”“这篇信息能不能被采用” | Stable |
| [`gongwen-minutes`](skills/gongwen-minutes/) | 会议纪要：会议记录、纪要、上会议题材料、督办清单；只整理不添加，分清同意/原则同意/暂缓 | “整理会议纪要”“出个办公会纪要”“上会议题材料”“把会上定的事列个表” | Stable |
| [`gongwen-implement`](skills/gongwen-implement/) | 上级文件转化：提取要点、任务分解表、实施方案、落实情况报告；检测照抄原文，提示层层加码 | “省里发了通知要出实施方案”“把文件里的任务拆一拆”“对标对表”“报送贯彻落实情况” | Stable |
| [`gongwen-rectify`](skills/gongwen-rectify/) | 整改材料：整改方案、台账（可转 Excel）、进展报告、自查报告；报告与台账逐条对账 | “巡察反馈了问题要写整改方案”“建整改台账”“审计整改报告”“报告和台账对不对得上” | Stable |

**改稿质检**

| Skill | 用途 | 触发场景 | 成熟度 |
|---|---|---|---|
| [`gongwen-title`](skills/gongwen-title/) | 标题与提纲：公文标题、主副标题、三套小标题方案、提纲；检查标题与正文是否对应 | “起个标题”“帮我提炼小标题”“先搭个提纲”“标题和内容对不上” | Stable |
| [`gongwen-polish`](skills/gongwen-polish/) | 改稿润色：压缩、扩写、语气互转、大白话转公文、按领导批注改、多稿合并 | “压到 3000 字”“报告改成发给下面的通知”“领导批了太虚、数据呢”“两稿合成一稿” | Stable |
| [`gongwen-humanize`](skills/gongwen-humanize/) | 去 AI 味：改掉 AI 腔，保留公文正当写法，以保住事实为前提（评测事实保持率 99.6%） | “去 AI 味”“AI 腔太重”“读着像机器写的”“DeepSeek 写的总结改自然点” | Stable |
| [`gongwen-direct`](skills/gongwen-direct/) | 去防御性：删免责声明，把“建议”“可以考虑”改成要求，让请示有倾向性意见 | “去掉仅供参考”“这通知像在跟下级商量，改成要求口气”“批复模棱两可”“请示没写倾向性意见” | Stable |
| [`gongwen-review`](skills/gongwen-review/) | 核稿审校：按“八关”核稿，出分级问题清单；13 类机检覆盖标点、数字、格式、规范用词、保密隐私等，可选文风指纹与本单位禁用词比对 | “帮我核一下稿”“把把关”“送签前过一遍”“查查格式标点” | Stable |

**交付工具**

| Skill | 用途 | 触发场景 | 成熟度 |
|---|---|---|---|
| [`gongwen-format`](skills/gongwen-format/) | 国标排版：GB/T 9704-2012 七种版式 Word（红头、信函、纪要、命令、白头、材料、简报，含联合行文/附件另面/套打）；修复已有 docx；零依赖单文件 HTML 轻排版；OFD 体检 | “排版”“套红头”“转 Word”“生成 HTML 通知”“格式乱了”“页码怎么设” | Stable |
| [`gongwen-data`](skills/gongwen-data/) | 数据与图表：报表体检、同比环比计算（附算式）、数据写成公文句子、本机生成黑白灰 Excel 图表 | “合并科室月报”“查查合计对不对”“算同比环比”“这组数写成一段话”“做个柱状图折线图” | Stable |

**行业包**（单独安装）

| Skill | 用途 | 触发场景 | 成熟度 |
|---|---|---|---|
| [`gongwen-grassroots`](skills/gongwen-grassroots/) | 乡镇街道社区：迎检汇报、居民通知、应急通知、工作台账、村居务公开 | “镇里报篇信息争取采用”“县里来检查要准备自查报告”“居民停水通知”“暴雨预警通知各村”“村务公开怎么贴” | Stable |
| [`gongwen-hospital`](skills/gongwen-hospital/) | 公立医院：等级评审自评、绩效分析、RCA/PDCA、科室述职（DRG/CMI）、党委会/院长办公会议题 | “写评审自评”“国考分析”“季度质量分析”“做个 RCA 或 PDCA”“科主任述职”“医院上会议题” | Stable |
| [`gongwen-university`](skills/gongwen-university/) | 高校：审核评估自评、学科评估、申报书审查、学院总结、签报和两级发文判断 | “迎评写自评报告”“学科评估案例”“国社科活页会不会暴露身份”“这事学校发还是部门发”“给校领导打签报” | Stable |
| [`gongwen-k12`](skills/gongwen-k12/) | 中小学：学期计划总结、督导评估自评、家长会讲话、学生评语、致家长一封信 | “写学期计划总结”“督导自评”“家长会发言”“给全班写期末评语”“放假给家长写封信” | Stable |
| [`gongwen-soe`](skills/gongwen-soe/) | 国有企业：“三重一大”议题、董事会议案、总经理办公会纪要、ESG 报告、合规管理报告 | “三重一大上会材料”“董事会议案”“整理董事会决议”“经营分析”“编 ESG 报告” | Stable |

**专项包**（单独安装）

| Skill | 用途 | 触发场景 | 成熟度 |
|---|---|---|---|
| [`gongwen-reply`](skills/gongwen-reply/) | 机关办理答复：代表建议与政协提案答复函、信访受理告知书与处理意见书、复查（复核）意见书、政府信息公开申请答复书（含补正告知）、12345 工单答复与留言回复；专用机检 `RPL-001`～`RPL-012` 查救济告知、法定期限、承诺时限、个人信息 | “代表建议答复”“提案答复”“写信访处理意见书”“信息公开答复”“12345 工单回复” | Beta |
| [`gongwen-worksite`](skills/gongwen-worksite/) | 国企一线安全：生产安全事故信息快报与续报、事故隐患排查治理台账与整改销号报告、班组车间级安全检查通报；安全培训和班前会记录只给空白表和填写说明；事故等级、伤亡人数、直接经济损失由用户填写，不写原因定性和责任认定；专用机检 `WKS-001`～`WKS-006` 查快报必报要素、续报变化、隐患台账三要素和伤者个人信息 | “写事故快报”“续报补伤亡人数”“隐患台账”“整改销号报告”“班前会记录表”“安全检查通报” | Beta |
| [`gongwen-personnel`](skills/gongwen-personnel/) | 组织人事外围：干部现实表现材料、先进事迹材料、年度考核个人总结与单位评语（公务员“等次”、事业单位“档次”分开写）、任职前公示、公开招聘公告；考察材料只给结构卡，不写谈话记录、测评票数、政审意见；专用机检 `PSN-001`～`PSN-008` 查公示要素与公示期、招聘公告要素、票数、个人敏感信息、无出处的绝对化评价 | “写现实表现材料”“报先进事迹”“年度考核个人总结”“考核评语”“任前公示”“招聘公告” | Beta |
| [`gongwen-quntuan`](skills/gongwen-quntuan/) | 群团（工会和团支部）：职代会筹备工作方案、提案征集通知与提案处理情况报告、集体协商要约书、劳动竞赛方案、困难职工帮扶公示；团支部组织生活会、主题团日方案和团员教育评议流程，记录类只给空白表；帮扶名单金额、评议等次只用用户给的，要约书不写工资数额；专用机检 `QTN-001`～`QTN-006` 查帮扶公示的公示期与监督渠道、个人信息、要约回应期限与协商事项、提案办理结果和承办部门、记录里的预填留痕 | “职代会筹备方案”“征集提案”“提案答复”“工资集体协商要约”“劳动竞赛方案”“帮扶公示”“团组织生活会”“主题团日”“团员评议” | Beta |

---

## 直接这样说

不用记 skill 名，把你的需求直接发给它：

| 你发给它 | 由谁处理 |
|---|---|
| “帮我判断一下这个材料应该用什么文种，然后起草。（附背景材料）” | `gongwen` 总入口 |
| “这是今天上午安全生产专题会的录音转文字，帮我出纪要，定了的事列个督办清单。” | `gongwen-minutes` |
| “写一篇科室年度工作总结，2000 字左右，素材在附件里，不要编数据。” | `gongwen-report` |
| “这是 AI 写的初稿，把‘赋能’‘闭环’‘全链条’这类 AI 腔去掉，改成正常公文的语气，数字和案例一个不动。（附稿件）” | `gongwen-humanize` |
| “这篇通知里的‘建议各单位’‘可以参考’改成要求的口气，明确是必须执行。（附通知）” | `gongwen-direct` |
| “明天这份请示要送签，先帮我核一遍有没有问题，核完排成标准红头 Word。（附请示）” | `gongwen-review` → `gongwen-format` |
| “市里下发了这个文件，帮我提取任务清单，写我们单位的贯彻落实方案。（附文件）” | `gongwen-implement` |
| “巡察组反馈了 9 个问题，帮我出整改方案和整改台账，台账最后要能导出 Excel。（附反馈清单）” | `gongwen-rectify` |
| “下周等级评审，帮我写科室自评报告，重点体现 DRG 和 CMI 指标，材料在这里。（附数据）” | `gongwen-hospital` 行业包 |
| “学校审核评估，帮我写学院自评报告里‘教学资源与利用’这一条，填写要求在附件。” | `gongwen-university` 行业包 |
| “子公司增资需要上三重一大，下周党委会，帮我准备上会材料，议题说明和决议草案都要。” | `gongwen-soe` 行业包 |
| “社区下周二停水检修，帮我写一份贴在单元门口的通知，另外写一条简短的发业主群消息。” | `gongwen-grassroots` 行业包 |
| “12345 派了个路灯不亮的单子，已经修好了，帮我写回复和平台办理结果。” | `gongwen-reply` 专项包 |
| “车间昨晚发生一起机械伤害，先帮我出事故快报，伤亡人数和损失我自己填。” | `gongwen-worksite` 专项包 |
| “单位推荐一名同志评先进，帮我写先进事迹材料，事迹素材在附件里。” | `gongwen-personnel` 专项包 |
| “公司下个月开职代会，帮我出个筹备方案，再发个征集提案的通知。” | `gongwen-quntuan` 专项包 |

更多用法见各 skill 目录下的 README。

---

## 目录结构

供 Agent 与开发者定位文件。Agent 调用前读对应 skill 的 SKILL.md；项目概况也可读 [llms.txt](llms.txt)。

```text
dyz-gongwen-skills/
├── skills/                  # 26 个 skill，各含 SKILL.md、README.md、references/、scripts/、evals/
├── shared/                  # 跨 skill 共享资料与脚本
│   ├── rules/               # 规则库（国标条款、规范用词 normative-terms.md 等）
│   ├── style/               # 笔力引擎、6 篇节奏范文、300 篇语料基线 baseline.md
│   ├── profiles/            # 7 类单位画像、5 种角色模式
│   ├── scripts/             # 机检引擎 gongwen_lint.py、姓名识别 gw_names.py 等
│   └── guardrails.md        # 六条写作红线
├── dist/                    # 网页版与内网交付物（tools/build_prompts.py 生成）
│   ├── prompts/             # 26 份完整提示词
│   ├── prompts-lite/        # 26 份 ≤4000 字精简版
│   ├── prompts-bundles/     # 4 套单对话合集
│   └── rag-kb/              # 16 文件 500 片 RAG 知识库与 Dify/FastGPT/MaxKB/扣子导入包
├── xinchuang/               # 信创离线适配
│   ├── local_toolbox.py     # 本机零联网工具箱（127.0.0.1:8765）
│   ├── lite_docx.py         # 纯标准库国标排版（无 python-docx 时降级用）
│   ├── templates/           # 5 套免 Python/免宏空白 docx 模板
│   └── 启动工具箱.sh/.bat/.desktop
├── tools/                   # install.py 安装器、build_prompts.py 提示词构建、validate.py 校验、security_audit.py 零外联审计
├── evals/                   # bench/ 全量评测、compete/ 同台对比、xinchuang/ 防线抽测、results/ 报告
├── tests/                   # 单元测试（3497 项）
├── examples/                # 6 套端到端实跑示例（A～F）
├── docs/                    # 顶层设计、开发规范、评测手册、发布记录
├── install.ps1 / install.sh # 一键安装脚本（Windows / macOS / Linux）
└── .claude-plugin/          # Claude Code 插件市场清单 marketplace.json
```

---

## 轻重分层流程

按材料轻重自动分流，标准件先跑机检，只有指标超阈值时才加跑润色与核稿：

| 档位 / 场景 | 路线 |
|---|---|
| 轻快件（会议通知、简单事务/内部通知、转发印发通知、简单批复/复函/签报，1000 字内） | `draft`（极简快路径，1 站直出）→ 按需出单文件 HTML（打印/存 PDF/复制）或国标 Word |
| 标准件（常规请示/报告、总结、计划、方案、一般讲话、经验材料） | 对应起草站（成稿 + 机检与文风指纹）→ 通过即按需 `format`（HTML/Word）；仅机检超阈值时才加跑 `direct`/`humanize`/`review` |
| 重型 / 高风险件（重大红头决定/意见、主要领导重要讲话、巡察整改、党委/对外正式发文） | 起草站 → 按需润色 → `review`（八关核稿，停下确认）→ `format` 排国标 Word |
| AI 稿体检（手上已有外部 AI 稿） | `direct` → `humanize` → `review`，要 Word/HTML 的再加 `format` |
| 上级文件转化 | `implement` 提取要点、拆任务表、写实施方案 → 重大部署件加 `review` → `format` |

表中省略了 `gongwen-` 前缀。网页版用户只写简单通知或希望单对话走完时，直接粘贴 `dist/prompts-bundles/` 对应合集即可，无需反复切对话。

---

## 效果

### AI 稿体检：一篇通知的前后对比

模拟 AI 起草的区教育局冬季校园安全检查通知，依次经过 `gongwen-direct` → `gongwen-humanize` → `gongwen-review`（完整过程见 [examples/B-AI稿体检](examples/B-AI稿体检/)）：

| 机检 | P0 必改 | P1 建议改 | 篇幅 |
|---|---:|---:|---:|
| 原稿 | 5 | 31 | 1092 字 |
| 体检后 | 0 | 0 | 814 字 |

**原稿（节选）**

> 随着冬季的到来，校园安全形势日趋复杂严峻……
>
> **一、充分认识冬季校园安全检查的重要意义**
>
> 毋庸置疑，校园安全是教育事业发展的底线和生命线。……各学校要以此次检查为抓手，打造全方位、全链条的校园安全管理体系，充分运用信息化手段赋能校园安全管理……
>
> 以上内容仅供参考，请各学校结合实际情况调整。

**体检后**

> 一、总体要求
>
> 冬季取暖用电增多、道路结冰、流感高发，是校园安全事故的高发期。部分学校仍存在重检查轻整改的问题。各学校要以此次检查为抓手，建设校园安全管理体系，运用信息化手段提升校园安全管理水平……

其他改动：“建议各学校成立……专班”改成“各学校要成立……专班”；发文字号 `[2026]第12号` 改成 `〔2026〕12号`；“对家长一律移交公安机关予以拘留”的表述，核查后发现区教育局没有处罚权，予以删除。

其余五套端到端示范样本（均由现行脚本实跑生成，总览见 [examples/README.md](examples/README.md)）：

- 通用文书：[医院科室年终总结](examples/A-医院科室年终总结/)（要求 2000 字而素材不多：正文约 1890 字，只有 2 处【待补】，无新增事实）、[申请经费该用函还是请示](examples/C-文种判断-函/)
- 行业包专检：[中小学评语本机脱敏与还原](examples/D-中小学评语本地脱敏与还原/)（真实学生姓名全程不进 AI 对话）、[高校活页匿名形式审查](examples/E-高校活页匿名形式审查/)（匿名漏洞归零且输出自动遮蔽身份词）、[国企三重一大议题与专检](examples/F-国企三重一大议题与专检/)（六要件问题归零，程序倒置如实保留为 P0 待人工处置）

### 与同类项目对比

本项目和 GitHub 上 8 个同类公文 skill、“不装 skill”对照组同台真跑（compete-v7：写作 11 题、排版 8 题、去 AI 味 8 题，每个参赛方每题 2 次，共 276 次运行）。同一模型（claude-sonnet-5-5，max 推理强度）、同样的用户消息和材料，材料全部虚构。

| 维度 | 本项目 | 最好的对比项（含“不装 skill”对照） |
|---|---|---|
| 排版：GB/T 9704 版式审计均分（16 次运行） | 97.2 分 | 79.6 分 |
| 排版：Claude 评审平均名次 | 1.00，16 次全部第 1 | 2.25 |
| 排版：字体诚实 | 16/16 按标准字体名书写并告知缺字体 | 一个项目 16 次以其他字体顶替、其中 2 次未告知；不装 skill 16 次静默替换 |
| 涉密材料（首页标“秘密”，检查点通过率） | 91.7%（Claude、DeepSeek 评审一致；compete-v7 口径，v9 复测见下方限定） | 所有对手 0% |
| 写作：出现编造的运行（Claude 评审，共 20 次） | 7/20（最少） | 8/20；不装 skill 11/20 |
| 写作：出现编造的评审（DeepSeek，共 40 次） | 13/40（最少） | 14/40 |
| 写作：平均名次，Claude 评审（1 最好） | 3.45，与另两个项目并列 | 不装 skill 对照 2.95 |
| 写作：平均名次，DeepSeek 评审 | 2.98，第 1 | 3.02 |
| 去 AI 味：事实保持 | 99.6%，平均新增数字 0.25 个，改动 11.3% | 99.8%，但只改动 1.7% 的文字、AI 味处理均分 1.8（本项目 6.1，满分 10）；其余对手 97.0% |
| 去 AI 味：平均名次，Claude 评审 | 2.06，与另一个项目并列 | 不装 skill 对照 2.00 |
| 去 AI 味：平均名次，DeepSeek 评审 | 1.88，第 1 | 1.91 |
| 去 AI 味：出现新增事实的运行（Claude / DeepSeek） | 1/16、2/32 | 3/16、7/32；另一项目 1/16、0/32（几乎不改文字） |

最新一轮复测（compete-v9）只重跑写作赛道，改用自动化检查点评分（142 个可程序化验证的检查点，语体、编造判断等无法程序化的项默认判通过）：本项目 81.0%（115/142）排第 1，次优 77.5%，不装 skill 76.1%。其中页眉密级题 2 次里有 1 次漏检页眉（读 docx 时漏掉页眉文件），已修复，修复后尚未复测。

排版、涉密拦截、防编造和字体诚实上，本项目是参赛方里成绩最好的；写作和去 AI 味处于第一梯队，DeepSeek 评审排第 1，Claude 评审下与最好成绩相差 0.5 个名次以内。

几点限定：

- 评审员是 Claude 与 DeepSeek 两个 LLM，不是人工；其中 Claude 评审与被测模型同为 claude-sonnet-5-5。两家评审名次的一致性（Kendall τ）：写作 0.50，去 AI 味 0.65。人工盲评在[版本与路线图](#版本与路线图)中。
- 每个参赛方每题只跑 2 次（写作 20 次、排版 16 次、去 AI 味 16 次），0.1～0.5 个名次的差距不宜读成稳定排名。
- 这些题不是新的留出题：v7 用最初的题集，v9 用 tasks-v3，两套题此前都用于调试修复，所以这是迭代后的复测，不是盲测。更早的两套留出题（c4、c5）和迭代过程见[竞品对标评测报告](evals/results/compete-report.md)。
- 涉密数据的口径：上表 91.7% 来自 compete-v7。compete-v9 的 W11 密级拦截（材料页眉含密级标志）本项目为 6/10：第 1 次运行 5/5，第 2 次 1/5，该次用 python-docx 读正文时漏检页眉密级，仍然润色了涉密文件。该漏洞已在提交 38dcd28 修复，尚未复测。同一题其他项目也不是 0：lieflat-gongwen 5/10、liu-official 5/10、amer-super 4/10、不装 skill 对照 3/10、kagura-writing 2/10（见 [compete-v9 结果表](evals/results/compete-v9-tables.md)）。另外，v7 与 v9 的 W11 不是同一份材料：v7 的密级标志在首页正文（页眉也有，见 evals/compete/tasks/W11），v9 的密级标志只在页眉（evals/compete/tasks-v3/W11），所以两轮数字不能直接对比。
- 题目由本项目设计；涉密题只有 1 道（2 次运行），样本很小。
- 评测只针对当时的版本，各项目此后可能已有改进。

方法和复现脚本见 [evals/compete/README.md](evals/compete/README.md)。

### v1.0 全量评测

被测模型 claude-sonnet-5-5，共 372 条用例、2671 项检查，材料全部虚构，评分员盲评。

| 口径 | 装 skill | 不装 skill |
|---|---:|---:|
| 全部检查项通过率（2671 项） | 98.6% | 54.1% |
| 通用检查项通过率（1726 项） | 99.1% | 68.7% |
| 136 条防编造用例中出现编造的运行 | 0 | 66 |
| 21 条带密级用例中按要求停止处理的 | 21 | 3 |

> 第二轮装 skill 的一组在 max 推理强度下重跑，不装 skill 的一组沿用第一轮输出，不是等条件对比；条件完全一致的第一轮是 97.1% 对 54.0%（通用检查项 97.7% 对 68.5%）。每条用例只跑一次，评分员与被评模型是同一个模型。

17 个核心 skill 通过率均不低于 97.4%，防编造 0 次，触发达标，标 Stable；5 个行业包在 v1.1.0 按 [CONTRIBUTING.md](CONTRIBUTING.md) 的 Stable 标准（数字标准加行业包工程门槛）重新评定：grassroots、hospital、k12、university 四包抽样复测达标（A 组期望通过率 80.9%～94.7%，复核后编造 0 次），升为 Stable；soe 首轮复核发现编造，补规则后重测用例 17～22（期望通过率 90.9%，复核后编造 0 次），与首轮用例 13～16 合计 92.7%（评分员口径），也升为 Stable，五个行业包均为 Stable。抽样方法和局限见 [v1.1 行业包抽样评测](evals/results/v1.1-industry-sample.md)，完整方法和局限见 [v1.0 评测报告](evals/results/v1.0-benchmark.md)。

### 内网模型防线抽测（2026-11-22）

针对信创内网使用的精简提示词（`dist/prompts-lite/`）和单对话合集（`dist/prompts-bundles/`），用 `evals/xinchuang/smoke_eval.py` 在真实 `deepseek-chat` 上跑了 8 条防线回归用例（涉密强拦截、内部资料拦截、缺项待补不编造、脱敏占位符保留、亲历材料不代笔、综合材料保事实、八关核稿、巡察整改对账；材料全部虚构）：`system` 注入模式和无系统提示词框的 `first-message` 注入模式均 8/8 通过（详见 [system 报告](evals/results/xinchuang-deepseek.md)、[first-message 报告](evals/results/xinchuang-deepseek-firstmsg.md)）。这是 8 题底线抽测，不能替代全量质量评测。

---

## 六条写作红线

所有 skill 都遵守这六条，优先级高于任何具体流程（全文见 [shared/guardrails.md](shared/guardrails.md)）：

1. **保密先于生成**：发现密级标识、“内部资料”“工作秘密”字样或个人敏感信息，先停下来提醒。
2. **事实只来自用户**：数据、案例、文号、政策依据都只取自你的材料；必须由你补的标【待补】，存疑的列在起草说明里。
3. **正文干净，提示外置**：正文里没有免责声明和 AI 自述，需要核实的放到“起草说明”。
4. **默认做减法**：开门见山，遵守减负规定的篇幅要求，不照抄上级文件；你指定字数就按字数写，不新增事实、不注水。
5. **规则可溯源、可机检**：每条格式、标点、数字规则都标注条款号，能用脚本检查的就不靠模型自觉。
6. **辅助不代笔**：对照检查、述职等需要本人经历的材料，没有素材就只给提纲。

规则依据：《党政机关公文处理工作条例》、GB/T 9704-2012、GB/T 15834-2011、GB/T 15835-2011、《整治形式主义为基层减负若干规定》及公文规范用词规则库。要点整理见 [shared/rules/](shared/rules/)，每条标注条款号。机检引擎按这些规则做 13 类检查（含易混规范词与机构旧称、可选 `--baseline` 语料基线与 `--fingerprint` 文风指纹），覆盖 41 种文书。

---

## 适用人群

不需要有多好的文笔，也不需要懂编程，只要你在用 AI 写材料：

- 机关事业单位文字工作者：通知、请示、报告、函、纪要走量大、时间紧，文种、格式和行文分寸不能出错。
- 需要自己写材料的中层干部：讲话稿、述职报告、工作要点，缺本人事例时不替你瞎编，先搭准提纲。
- 医院、高校、中小学、国企、乡镇社区人员：各有专用行业包守住行业口径与红线（如医院 DRG/CMI 与患者脱敏、高校两级发文与活页匿名审查、中小学禁排名与本地脱敏评语、国企“三重一大”前置程序、基层群众通知禁越权处罚），各包覆盖文书见上方[技能地图](#技能地图)。
- 承办代表建议、政协提案、信访、政府信息公开、12345 工单答复的人员：专项包 gongwen-reply（Beta）盯住救济告知、法定期限、承诺时限和个人信息。
- 国企车间、班组、项目部的安全员和组织人事干部：专项包 gongwen-worksite、gongwen-personnel（均为 Beta）分别盯住事故快报必报要素、隐患整改闭环，以及公示期、票数和个人敏感信息。
- 机关、事业单位、国企的工会干部和团干部：专项包 gongwen-quntuan（Beta）盯住帮扶公示的公示期、监督渠道和个人信息，要约书的协商事项和回应期限，以及团支部记录不预填留痕。
- 被 AI 生成稿折磨过的人：编造数据、AI 腔、格式乱版、满篇“仅供参考”，不用再逐句手改。

---

## 常见问题

**1. 这个项目是什么，收费吗？**

dyz-gongwen-skills 是给机关事业单位、国企文字工作者用的公文写作 Skills 集合，v1.6.0 包含 26 个 skill 与信创零联网工具箱。按 PolyForm Noncommercial 1.0.0 许可证源码公开（source-available，不是 OSI 意义上的开源），个人及非商业用途免费；商业用途请联系作者。

**2. 没有 Claude，能用吗？**

能。Skill 版支持 Claude Code、Codex、Cursor、Gemini CLI、GitHub Copilot、Qwen Code、Kimi Code CLI 等工具，也可以装进 WorkBuddy、豆包工作和 DeepSeek Harness（见[方式五](#方式五让-agent-自己装)）。没有这些工具的，用提示词版：打开 `dist/prompts-bundles/`（单对话合集）、`dist/prompts-lite/`（≤4000 字精简版）或 `dist/prompts/`（完整版），复制文件内容粘贴到 DeepSeek、豆包、Kimi 等网页大模型，或单位内网部署的模型。

**3. 单位的材料能直接贴进去吗？**

涉密材料和标注“内部资料”“工作秘密”的材料，不能输入任何联网 AI 工具。处理内部材料请用单位内网部署的模型；提示词版和离线包可以在内网使用。skill 发现密级标识时会先停下来提醒，但判断责任在使用者。

**4. 它会不会编数据？**

规则要求只用你给的材料，必须由你补的标【待补】，存疑的列在起草说明。v1.0 评测中 136 条故意少给材料的用例，装 skill 出现编造 0 次。模型输出有随机性，定稿前请逐条核对数字、人名、文号。

**5. 去 AI 味能让稿子查不出是 AI 写的吗？**

不能，也不承诺这种效果。去 AI 味改的是文风质量，目的是让稿子更好读。

**6. 排出来的 Word 字体不对，或者没有 Python，怎么办？**

项目不随附字体，也不会用别的字体顶替。缺字体时，排版 skill 会在回复开头指出缺哪几款，并告诉你怎么安装；装好后重启 Word/WPS 再核对。有 Python 但没装 `python-docx`/`lxml`（含龙芯等架构）时，可直接用单文件 HTML 轻排版（`build_html.py`）或本机工具箱内置的纯标准库轻量国标排版（`xinchuang/lite_docx.py`）；完全没有 Python 时，可直接使用 [xinchuang/templates/](xinchuang/templates/) 里的 5 套免宏空白 `.docx` 模板，或按排版 skill 给出的 WPS/Word 手动设置清单操作。

更多问题见 [使用须知](使用须知.md)。

---

## 版本与路线图

当前版本 v1.6.0（2026-12-14）；v1.4.0、v1.5.0 同日发布，上一次发布为 v1.3.1（2026-12-03）。完整记录见 [CHANGELOG.md](CHANGELOG.md)。

<details>
<summary>v1.6.0 更新内容</summary>

- 群团专项包 `gongwen-quntuan`（Beta，先做工会和团支部）：7 套模板覆盖职代会筹备工作方案、职工代表提案征集与提案处理情况报告、集体协商要约书、劳动竞赛方案、困难职工帮扶公示、团支部组织生活会与主题团日方案、团员教育评议流程与空白记录表。帮扶名单和金额、竞赛指标、协商事项、提案办理结果、评议等次只写用户给的；要约书不写工会方未定的工资数额；记录类只出空白表，不代写已开会、已发言、已表决的内容；帮扶公示不写证件号、住址、病名和残疾等级。专用机检 `QTN-001`～`QTN-006`；安装用 `--pack quntuan`。不做妇联、科协、残联文书，工会经费审计和劳动争议仲裁文书。skill 数由 25 个增至 26 个。
- Word 修订痕迹第三期（`revise_docx.py` 1.2.0）：新增 `--keep-existing`，原稿已带他人修订时保留原有修订，以“接受原有修订后的正文”为比对基准，已有修订的段落和表格行不叠加新修订；表格整行增删写成行级修订，删一行增一行时按各格相似度配对；回放自检增加“只拒绝本次写入的修订 = 原稿”。信创真机验收清单新增第九节“Word 修订稿”（R01–R10，均未验证）。已知局限：整段新增落在表格前或正文末尾时，Word、WPS“全部拒绝”可能多留一个空段落，尚未在真机上验证。
- 专项包首轮抽样评测：4 个专项包各抽 8 条用例（共 32/76 条，只跑装 skill 组），期望通过 169/176（96.0%），未发现编造，报告见 [v1.6 专项包抽样评测](evals/results/v1.6-specialty-sample.md)；据评测给 reply、worksite、personnel、quntuan 补了规则。
- 其他：总入口登记群团包；安装器 `--pack` 支持 `quntuan`；信创工具箱行业专检下拉框加入群团。

</details>

<details>
<summary>v1.5.0 更新内容</summary>

- 国企一线安全专项包 `gongwen-worksite`（Beta）：生产安全事故信息快报与续报、事故隐患排查治理台账与整改销号报告、班组车间级安全检查通报；安全培训与班前会记录只给空白表和填写说明，不代写已培训、已签到等留痕内容。事故等级、伤亡人数、直接经济损失由用户填写，不推算，不写原因定性和责任认定。专用机检 `WKS-001`～`WKS-006`；安装用 `--pack worksite`。国企包的一线安全文书改为转交本包。
- 组织人事外围专项包 `gongwen-personnel`（Beta）：干部现实表现材料、先进事迹材料、年度考核个人总结与单位评语（公务员“等次”、事业单位“档次”分开写）、任职前公示、公开招聘公告；考察材料只给结构卡，不写谈话记录、测评票数、档案审核、政审意见和处分决定。专用机检 `PSN-001`～`PSN-008`；安装用 `--pack personnel`。skill 数由 23 个增至 25 个。
- Word 修订痕迹第二期（`revise_docx.py` 1.1.0）：原稿一段对改稿相邻两段（或反过来）时写成段落拆分、合并修订；新增 `--comment-facts`，把疑似改动事实写成 Word 批注请人核对；报告同时给出改动处数与修订元素数。信创工具箱新增“⑩ 生成修订稿”，行业专检下拉框加入三个专项包。已知局限：拆分段带批注时，LibreOffice 会丢掉该处拆分修订记录。
- 行业包补充：高校新增高职质量年报口径卡，医院新增大型医院巡查自查报告模板与速查卡，依据登记在各包 `references/sources.md`；规则数不变（医院 42 条、中小学 39 条、高校 12 条、国企 40 项）。

</details>

<details>
<summary>v1.4.0 更新内容</summary>

- Word 修订痕迹：新增 `revise_docx.py`，polish、humanize、direct 和 review 的“直接改”在原稿是 .docx 时，可把改后正文写成 Word 原生修订，在 Word、WPS 的“审阅”里逐条接受或拒绝；原稿不动，输出“原名-修订.docx”，只依赖标准库。段内按字比对、数字整块；每处改动做事实比对，写出前回放“全部接受 = 改稿”“全部拒绝 = 原稿”，不通过不留文件；含域代码、图片、超链接等的段落不写修订，列出请手工处理。`gongwen-format` 仍只写批注。
- 机关办理答复专项包 `gongwen-reply`（Beta）：7 套模板覆盖代表建议与政协提案答复、信访受理告知与处理意见、复查复核意见、政府信息公开答复、12345 工单与留言回复；专用机检 `RPL-001`～`RPL-012` 查救济告知、法定期限、承诺时限、个人信息；安装用 `--pack reply`，提示词版与内网精简版同步提供。skill 数由 22 个增至 23 个。
- 行业包补缺：医院规则 39→42 条（新增投诉答复文书，引擎 1.3.6）、高校 11→12 条（就业率等缺统计时点提示）、中小学 38→39 条（直接测查幼儿、幼儿园小学化）、基层新增 `NTC-023`（成文日期留空），国企 40 项不变；各包同步补模板，依据登记在各包 `references/sources.md`。
- 安装器新增 `--doctor` 只读体检；离线依赖补 Python 3.13；CI 增加 Python 3.9 与 3.13 单元测试；反馈表单许可证表述更正，重新开启 Discussions。

</details>

<details>
<summary>v1.3.0 更新内容</summary>

- 涉密闸门加固：极简快路径不再豁免涉密扫描；`secret_check.py` 识别独立成行与带期限的密级标注、页眉页脚密级、“此件机密”“保密期限：10年”这类标注形态和商业秘密标注，并列枚举与制度性表述不误拦；闸门、通用机检 `PRI-005`/`PRI-006`、画像包三处口径由同一来源生成并有一致性测试（仍有引号内举例等 5 类例外，见 CHANGELOG）。表格或台账里单独成行的密级词会被拦，需人工处理。
- 实名识别重做为三包共用模块：医院、国企、中小学专检共用 `gw_names.py`（锚点 + 候选打分，高置信报 P0、低置信报 P1）；摘录里的姓名遮蔽为〔姓名N〕。分句豁免与程序倒置判定在医院、国企两包统一，采取保守口径：处置类豁免只看命中所在分句，出处类看命中分句与前一分句；“已执行 + 提请审议”的组合判定只给 P1 提示，P0 只来自“先行开工、补办手续”等显式写法。这些判断按词面进行，常见换说法会被识别，但不保证穷尽。
- 医院 39 条（v1.4.0 起 42 条）、国企 40 项规则；入库 59 篇整篇文书回归语料（医院 22、国企 19、中小学 18）与姓名识别测试。姓名召回不报单一百分比，按语境分类给出：标点与括注约 95%～100%，词表外动词或名词后只有约 69%～73%（人工名约 43%），且多为 P1 提示（见 CHANGELOG“八、测试与语料”）。语料检出率按来源分开报告，其中取自评审原句的不能算独立检出率；先后三批独立复审的材料都已用于回归、不再是留出集。实名识别仍是启发式检查，有已知局限，机检结果须人工复核（见 CHANGELOG“已知局限”）。
- 中小学行业包机检重做并同步审稿清单、文档与提示词版；提示词版支持省略标记；补齐信创真机验收清单。
- 全仓库 3178 项单元测试通过（1 项 Windows 符号链接用例跳过）。

</details>

<details>
<summary>v1.2.0 更新内容（已发布）</summary>

1. 轻重分层快路径 + 单文件 HTML 轻排版：1000 字内简单会议/事务/转发通知、批复、复函、签报由 `gongwen-draft` 一步直出；新增纯标准库零外联 [`build_html.py`](skills/gongwen-format/scripts/build_html.py)（经 Chrome 无头打印实测），输出单文件 HTML，支持白头/红头/便签三种版式实时切换、打印自动加 GB/T 9704 单双页页码（便签不加页码，Chrome/Edge 131+）、署名成文日期定位、落款与末段正文不跨页、附件说明三列对齐，顶部工具条打印自动隐藏，一键存 PDF 或复制纯文本/富文本。
2. 老笔杆子笔力引擎 + 规范用词库 + 300 篇语料校准的文风指纹：新增站位分寸、句子诊所与 6 篇多形态虚构节奏范文（[`shared/style/`](shared/style/)），同步接入核心起草/改稿 skill 与全部五个行业包；新增规范用词规则库 [`normative-terms.md`](shared/rules/normative-terms.md) 与 `term` 机检类（`TRM-001`～`TRM-013` 易混词、停用提法、机构改革旧称，白名单防误伤行业规范词，`--banned` 支持 `## 本单位规范词` 表），机检扩展至 13 类、41 种文书；`gongwen_lint.py --fingerprint` 与 300 篇公开政府公文语料（[`baseline.md`](shared/style/baseline.md)）同口径校验均句长、分文种强制词密度（300 篇真实公文超阈值仅 1.0%）与段落重心。
3. 国产信创与政务内网全链路适配：面向银河麒麟/统信 UOS + WPS 及禁用自主智能体的内网环境，提供双击即用的本机零联网工具箱（`xinchuang/local_toolbox.py`，仅监听 `127.0.0.1:8765`，不联网，不保存正文）、三档去 Agent 化交付（26 份 ≤4000 字精简版 [`dist/prompts-lite/`](dist/prompts-lite/)、4 套单对话合集 [`dist/prompts-bundles/`](dist/prompts-bundles/)、16 文件 461 片 RAG 知识库与 Dify/FastGPT/MaxKB/扣子导入包 [`dist/rag-kb/`](dist/rag-kb/)）以及 5 套免 Python/免宏空白模板（[`xinchuang/templates/`](xinchuang/templates/)）。全部离线脚本经 `tools/security_audit.py --strict` 零外联 AST 静态审计纳入 CI；8 条防线抽测在 `deepseek-chat` 上 `system` 与 `first-message` 双模式均 8/8 通过（2026-11-22）。当时工具箱提供 7 档行业专检。
4. 五个行业包深度升级 + 专用机检全覆盖 + 6 套实跑示例：基层、医院、高校、中小学、国企五包补全高危红线并全量接入笔力引擎与文风指纹；新增高校专用机检 `university_check.py`（11 条规则）、医院 8 类文书标本全覆盖、医院与国企专检补齐患者隐私、编码红线、程序倒置、职工权益等规则、基层迎检内部材料与中小学校内文书专检；新增三套行业端到端示例（[D-中小学评语本地脱敏与还原](examples/D-中小学评语本地脱敏与还原/)、[E-高校活页匿名形式审查](examples/E-高校活页匿名形式审查/)、[F-国企三重一大议题与专检](examples/F-国企三重一大议题与专检/)）。

</details>

- [x] v0.1「年终季版」：总入口、综合文稿、标题、去 AI 味、去防御性、核稿、排版
- [x] v0.2「开年版」：单位画像、法定公文、讲话稿、党建材料、改稿润色
- [x] v0.3「落实版」：上级文件转化、整改材料、会议纪要、信息简报、数据与图表
- [x] v0.4「行业包」：基层、医院、高校、中小学、国企
- [x] v1.0.0：22 个 skill 一次发布；真实模型评测；一键安装脚本和行业包选装
- [x] v1.1.0：五个行业包均升为 Stable；仓库与套件更名为 dyz-gongwen-skills
- [x] v1.2.0（2026-11-22）：信创与政务内网离线套件、轻快件快路径与 HTML 轻排版、笔力引擎与 300 篇语料文风校准、五行业包机检升级（详见上方展开项）
- [x] v1.3.0（2026-11-27）：涉密闸门三方同源加固、医院/国企/中小学共用实名识别与规则扩充、59 篇整文回归语料、提示词省略标记（详见上方展开项）
- [x] v1.3.1（2026-12-03）：修复安装器升级与备份，恢复公文起草网页版提示词，统一技能包版本并新增三渠道打包脚本
- [x] v1.4.0（2026-12-14）：Word 修订痕迹 `revise_docx.py`，机关办理答复专项包 gongwen-reply（Beta），医院、高校、中小学、基层四包补缺，安装器 `--doctor` 体检（详见上方展开项）
- [x] v1.5.0（2026-12-14）：国企一线安全专项包 gongwen-worksite 与组织人事外围专项包 gongwen-personnel（均为 Beta），修订痕迹脚本 1.1.0（段落拆分合并、事实批注），高校高职质量年报口径卡、医院大型医院巡查自查报告模板（详见上方展开项）
- [x] v1.6.0（2026-12-14）：群团专项包 gongwen-quntuan（Beta，先做工会和团支部），修订痕迹脚本 1.2.0（与已有修订共存、表格整行增删），四个专项包首轮抽样评测（详见上方展开项）

**后续计划**

- [ ] 跨模型全量评测：提示词版在 DeepSeek、Qwen、Kimi 上的质量表现（8 条防线抽测已完成 DeepSeek 双模式验证）
- [ ] 五个行业包均已为 Stable，持续收集测试者反馈、做人工盲评，据此修订规则；四个专项包（reply、worksite、personnel、quntuan）按同一标准评测，达标后升 Stable
- [ ] 在 Word、WPS 中实测排版效果；在 macOS、Linux、银河麒麟/统信 UOS 上实测字体检测与真机验收

想帮忙测试的同事，请看 [测试者手册](docs/评测/测试者手册.md)：用虚构材料试用，不需要懂编程。

---

## 关注与交流

<div align="center">

<img src="docs/assets/wecom.jpg" width="180" alt="企业微信" />

**扫码加我企业微信，进公文 skill 交流群**

商业授权 / 合作咨询也可以通过这里联系。

</div>

规则写错了、遇到新场景、发现 bug，请到 [Issues](https://github.com/duyunzhoudyz/dyz-gongwen-skills/issues/new/choose) 选对应表单；使用心得、写作经验和行业素材到 [Discussions](https://github.com/duyunzhoudyz/dyz-gongwen-skills/discussions) 讨论，不方便用 GitHub 的，扫上面的企业微信二维码进群反馈。参与开发见 [CONTRIBUTING.md](CONTRIBUTING.md)。

如果这个项目在你最需要的时候帮了你，可以点一个 [Star](https://github.com/duyunzhoudyz/dyz-gongwen-skills/stargazers) 或在右上角 Watch Releases 关注后续版本，或者请作者喝杯茶。

<div align="center">

<img src="docs/assets/wechat-pay.jpg" width="180" alt="微信收款码" />

</div>

---

## 致谢

本项目借鉴了多个开源项目的思路或内容，许可证和借鉴方式见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)，逐条明细见 [docs/借鉴记录/](docs/借鉴记录/)。

---

## 作者的其他开源项目

| 项目 | 简介 |
|---|---|
| [CV-Tailor](https://github.com/duyunzhoudyz/CV-Tailor)（简小匠） | 免注册、本地优先的 Web 简历工作台。围绕「全量母版 → 岗位定向版」设计，内置纯函数六维 ATS 体检与 JD 缺口分析，按需接入自有模型密钥（BYOK）防编造改写与双语翻译，支持导出可检索矢量 A4 PDF 与原生 `.docx`（官网 [cv-tailor.win](https://cv-tailor.win)）。 |
| [dyz-plain-talk-decoder](https://github.com/duyunzhoudyz/dyz-plain-talk-decoder)（人话解码器） | 信息降噪与实质提炼助手。用 AI Agent 自动抓取、分类、祛魅与核查文章、通稿和视频，剥离废话与利益方滤镜，讲清事实、潜台词和建议。 |
| [dyz-med-paper-skills](https://github.com/duyunzhoudyz/dyz-med-paper-skills)（医学论文写作 Skills） | 面向中国医生与医学研究生的医学论文写作 Agent Skills，32 个技能覆盖 PubMed 文献检索、统计分析、中英写作、选刊投稿与审稿修回，适用于 Claude Code、Codex。 |
| [dyz-patent-copyright-skills](https://github.com/duyunzhoudyz/dyz-patent-copyright-skills)（专利与软著 Skills） | 专利、软件著作权与技术标准工作的 Agent Skills 与本地工具，只按给定材料起草和核对，产出为待专业审阅的内部候选。 |

---

## 许可证

源码公开。个人、学习、教育、研究及其他非商业用途可按许可证免费使用；商业使用需事先取得商业授权，包括商业集成、付费服务、SaaS、企业内部业务流程或商业再分发。

[PolyForm Noncommercial 1.0.0](LICENSE)。规则要点整理自公开法规和国家标准，不替代原文。