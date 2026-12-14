#!/usr/bin/env python3
"""生成三个渠道的本地发行包。Python 3.9+，仅用标准库。

python tools/build_channel_packages.py [--channel workbuddy] [--check]
--skills-dir 可指向旧版导出的 skills/；--output-dir 是各渠道目录的父目录。
--materials-dir 或环境变量 GONGWEN_CHANNEL_MATERIALS_DIR 可指定含 redskill/ 的素材目录。
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass, field
import fnmatch
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import shutil
import sys
import tempfile
import time
import zipfile


ROOT = Path(__file__).resolve().parents[1]
BACKUP = ROOT / "dist" / "_渠道包旧版-20261114"
MATERIALS_ENV = "GONGWEN_CHANNEL_MATERIALS_DIR"
# 原始三套目录都有 gongwen.zip；只拦仍放在默认位置的 11 月原包。
OLD_ROUTER_SHA256 = {
    "publish": "edb2bd439c1dbd08e7d0f2eefd7359c3beefce6556e613f2101c8fd76cdd2fbc",
    "redskill": "f03f3d01d22d038c235f7a4ff112f9411920fbd41751c9bd0eba031450ceb568",
    "workbuddy": "0a208d2ad3b8716cbacc12f66b4b94d9479eec309e3c134af1e4d29dc57d21bc",
}
RECORD_FILES = ("submission-status.json", "review-results-before-correction.json",
                "review-results-after-correction.json")
# 旧 publish 只有这四个入口额外署名；workbuddy 以同一份已署名正文为底稿。
SIGNED = {"gongwen", "gongwen-draft", "gongwen-format", "gongwen-humanize"}
SIGN = "> 作者：[duyunzhoudyz](https://github.com/duyunzhoudyz) · 免费分发，保留商业授权；转载和再分发请保留本署名。"
RED_SIGN = SIGN.replace("[duyunzhoudyz](https://github.com/duyunzhoudyz)",
                        "渡云舟John@AI（[duyunzhoudyz](https://github.com/duyunzhoudyz)）")
# 旧 redskill 这两个 manifest 已升至 1.0.1；旧 workbuddy 的 22 张渠道卡均为 1.0.0。
RED_FLOORS = {"gongwen-direct": "1.0.1", "gongwen-profile": "1.0.1"}
WB_FLOOR = "1.0.0"
# 旧 redskill 每包增加四件；两种许可文件名均来自仓库同一份 LICENSE。
NOTICES = {"LICENSE": "LICENSE", "LICENSE.txt": "LICENSE",
           "使用须知.md": "使用须知.md", "THIRD_PARTY_NOTICES.md": "THIRD_PARTY_NOTICES.md"}


# 旧 workbuddy 的 22 份 SKILL.md 提供渠道中英文展示字段和样例；引号也是 YAML 原文的一部分。
WORKBUDDY_CARDS = {
    'gongwen': (
        '公文-笔杆子',
        'Gongwen - Pen',
        '公文写作分诊台：说不清要写什么先问它，判断单位、角色、文种和行文方向，给文种初判和 skill 路线，不起草不改稿。',
        '"Triage entry for official document writing: identifies unit, role, document type and direction, then routes to the right skill. Does not draft."',
        ('督查要来，我该准备啥材料', '最近要写什么', '这事用请示还是报告'),
        ('What should I prepare for an upcoming inspection?', 'What documents are due soon?', 'Review this draft'),
    ),
    'gongwen-brief': (
        '公文-简报宣传稿',
        'Gongwen - Briefings and Publicity',
        '写信息、简报、新闻稿、推文，按不同载体给结构和口径。',
        'Write briefings, newsletters, press releases and social posts with structure suited to each channel.',
        ('写篇工作信息', '写个新闻稿', '这条消息怎么报'),
        ('Write a work briefing', 'Draft a press release', 'Review this draft'),
    ),
    'gongwen-data': (
        '公文-数据图表',
        'Gongwen - Data and Charts',
        '报表计算、数据核对、图表生成，数字只用你给的。',
        'Handle spreadsheet calculations, data checks and chart generation using only the numbers provided.',
        ('帮我算一下这个表', '做个图表', '核对下数字'),
        ('Calculate this table', 'Make a chart', 'Review this draft'),
    ),
    'gongwen-direct': (
        '公文-去防御性表达',
        'Gongwen - Direct Writing',
        '去掉免责声明、对冲措辞和态度不明，把话说清楚。',
        'Remove disclaimers, hedging and vague stances so the document says what it means.',
        ('这段太绕了，说清楚', '去掉那些免责的话', '态度要明确'),
        ('Make this direct', 'Remove the hedging', 'Review this draft'),
    ),
    'gongwen-draft': (
        '公文-法定公文',
        'Gongwen - Statutory Documents',
        '起草和改写法定公文：通知、请示、报告、函、通报、批复、意见、签报，先定文种、查行文规则，再按文种结构成稿。',
        '"Draft and revise statutory official documents: notices, requests for instructions, reports, letters, circulars, replies. Determines document type first."',
        ('给财政局发个函，问专项经费', '发个会议通知', '写个表彰通报'),
        ('Draft a letter to the finance bureau about special funds', 'Write a meeting notice', 'Review this draft'),
    ),
    'gongwen-format': (
        '公文-国标排版',
        'Gongwen - GB/T 9704 Format',
        '按 GB/T 9704-2012 把公文正文排成 Word，有红头、信函、纪要等七种版式，机检页边距、字体、行距、页码。',
        'Format official documents to GB/T 9704-2012 Word standard with seven layouts, checking margins, fonts, line spacing and page numbers.',
        ('把这份通知排成红头文件', '按国标调格式', '页码怎么设'),
        ('Format this notice as a red-header document', 'Set page numbers to national standard', 'Review this draft'),
    ),
    'gongwen-grassroots': (
        '公文-基层行业包',
        'Gongwen - Grassroots Pack',
        '乡镇街道专用文书：迎检汇报、总结、方案、走访记录。',
        '"Township and sub-district documents: inspection reports, summaries, plans and visit records."',
        ('写个迎检汇报', '写乡镇工作总结', '准备检查材料'),
        ('Write an inspection report', 'Draft a township summary', 'Review this draft'),
    ),
    'gongwen-hospital': (
        '公文-医院行业包',
        'Gongwen - Hospital Pack',
        '医院行政材料：评审自评、总结、汇报、医患沟通文书。',
        '"Hospital administrative documents: accreditation self-assessments, summaries, reports and patient communication."',
        ('写医院等级评审自评', '写个科室总结', '准备汇报材料'),
        ('Write a hospital accreditation self-assessment', 'Draft a department summary', 'Review this draft'),
    ),
    'gongwen-humanize': (
        '公文-去AI味',
        'Gongwen - De-AI Writing',
        '把 AI 腔重的公文改成熟手写法：事实冻结、表达放开，宏大开头、空泛总括、段尾拔高、新八股词逐句改到位。',
        '"Rewrite AI-sounding official documents into seasoned writing: freezes facts, fixes grand openings, empty summaries and buzzword stacking."',
        ('这篇总结 AI 味太重，改自然点', '读着像机器写的', '去掉新八股词'),
        ('This report sounds AI-generated, make it natural', 'Remove the buzzwords', 'Review this draft'),
    ),
    'gongwen-implement': (
        '公文-上级文件落实',
        'Gongwen - Policy Rollout',
        '把上级来文拆成任务清单和落实方案，明确责任分工和时限。',
        'Break superior directives into task lists and implementation plans with clear ownership and deadlines.',
        ('把这份上级文件拆成任务', '出个落实方案', '这个文件要我们干啥'),
        ('Break this directive into tasks', 'Draft an implementation plan', 'Review this draft'),
    ),
    'gongwen-k12': (
        '公文-中小学行业包',
        'Gongwen - K-12 Pack',
        '中小学督导自评、致家长的信、学校总结等校内文书。',
        '"K-12 school documents: supervision self-assessments, letters to parents and school summaries."',
        ('写督导自评', '写封致家长的信', '写个学校总结'),
        ('Write a supervision self-assessment', 'Draft a letter to parents', 'Review this draft'),
    ),
    'gongwen-minutes': (
        '公文-会议纪要',
        'Gongwen - Meeting Minutes',
        '写会议记录、纪要、议题材料、督办清单，把议定事项落到责任人和时限。',
        'Produce meeting records, minutes, agenda materials and follow-up checklists with owners and deadlines.',
        ('把这份会议记录整理成纪要', '出个督办清单', '准备议题材料'),
        ('Turn these notes into minutes', 'Create a follow-up checklist', 'Review this draft'),
    ),
    'gongwen-party': (
        '公文-党建材料',
        'Gongwen - Party Building',
        '写对照检查、党建报告、党课、心得体会，提法按党内规范核对。',
        'Write self-examination reports, party building reports, party lectures and reflections with verified terminology.',
        ('写份对照检查材料', '准备党课讲稿', '写篇心得体会'),
        ('Write a self-examination report', 'Prepare a party lecture', 'Review this draft'),
    ),
    'gongwen-polish': (
        '公文-改稿润色',
        'Gongwen - Editing',
        '压缩篇幅、理顺结构、提升表达，事实不动。',
        'Cut length, fix structure and improve expression without touching the facts.',
        ('这篇太长了，压到 1500 字', '帮我顺一下', '表达再利落点'),
        ('Cut this to 1500 characters', 'Tighten the wording', 'Review this draft'),
    ),
    'gongwen-personnel': (
        '公文-组织人事',
        'Gongwen - Personnel Documents',
        '现实表现、先进事迹、年度考核总结与评语、任前公示、招聘公告，不写谈话记录、票数和政审。',
        'Draft performance assessments, commendation materials, annual appraisal summaries, pre-appointment notices and recruitment notices.',
        ('写个任职前公示', '写份先进事迹材料', '年度考核个人总结'),
        ('Write a pre-appointment public notice', 'Draft a commendation profile', 'Review this draft'),
    ),
    'gongwen-quntuan': (
        '公文-群团工作',
        'Gongwen - Trade Union & Youth League',
        '职代会筹备与提案答复、集体协商要约书、劳动竞赛方案、困难职工帮扶公示，团支部组织生活会和主题团日。',
        'Draft workers\' congress plans, proposal replies, collective bargaining requests, labor contest plans, hardship aid notices and Youth League branch materials.',
        ('写份职代会筹备方案', '困难职工帮扶公示', '团支部组织生活会方案'),
        ('Draft a workers\' congress plan', 'Write a hardship aid notice', 'Review this draft'),
    ),
    'gongwen-profile': (
        '公文-单位画像',
        'Gongwen - Unit Profile',
        '建立单位画像，学习本单位的文风和禁用词，后续材料自动贴合。',
        '"Build a unit profile and learn the organization\'s writing style and banned words for later documents."',
        ('建个我们单位的画像', '学一下我们领导的文风', '我们单位不能用哪些词'),
        ('Create our unit profile', 'Learn our writing style', 'Review this draft'),
    ),
    'gongwen-rectify': (
        '公文-整改材料',
        'Gongwen - Rectification',
        '写整改方案、整改报告、自查材料，问题、措施、时限逐条对应。',
        'Write rectification plans, reports and self-inspection materials with one-to-one mapping of issues to measures.',
        ('写个整改方案', '巡察反馈怎么整改', '写份自查报告'),
        ('Write a rectification plan', 'Draft a self-inspection report', 'Review this draft'),
    ),
    'gongwen-reply': (
        '公文-办理答复',
        'Gongwen - Official Replies',
        '代表建议与提案答复、信访告知与处理意见、信息公开答复、12345 工单回复，查救济告知和法定期限。',
        'Draft replies to deputy proposals, petition handling opinions, information disclosure responses and hotline tickets, checking remedies and statutory deadlines.',
        ('写个人大代表建议答复函', '信访事项处理意见书', '12345工单怎么回复'),
        ('Draft a reply to a deputy proposal', 'Write a petition handling opinion', 'Review this draft'),
    ),
    'gongwen-report': (
        '公文-总结汇报',
        'Gongwen - Summaries and Reports',
        '写总结、计划、汇报、调研、经验、述职、自主方案、年度和专项工作报告、大会工作报告。',
        'Write summaries, plans, reports, research papers, experience pieces, performance reviews and annual work reports.',
        ('写个科室年终总结', '半年工作总结', '写份调研报告'),
        ('Write a year-end department summary', 'Draft a research report', 'Review this draft'),
    ),
    'gongwen-review': (
        '公文-核稿审校',
        'Gongwen - Proofreading',
        '核稿：提法、数据、格式、标点逐项检查，出问题清单。',
        'Review documents for terminology, data, format and punctuation, producing an issue list.',
        ('帮我核一下稿', '标点和数字有没有错', '提法对不对'),
        ('Proofread this document', 'Check terminology and numbers', 'Review this draft'),
    ),
    'gongwen-soe': (
        '公文-国企行业包',
        'Gongwen - SOE Pack',
        '国企专用文书：三重一大议题、经营分析、董事会材料。',
        '"SOE documents: major-decision agenda items, business analysis and board materials."',
        ('写个三重一大议题', '写经营分析报告', '准备董事会材料'),
        ('Write a major-decision agenda item', 'Draft a business analysis', 'Review this draft'),
    ),
    'gongwen-speech': (
        '公文-讲话稿',
        'Gongwen - Speeches',
        '写讲话稿、致辞、主持词、发言材料，按场合和身份定调子。',
        '"Write speeches, addresses, hosting scripts and remarks, tuned to the occasion and the speaker\'s role."',
        ('写个局长在会上的主持词', '写篇致辞', '准备个发言'),
        ('Write hosting remarks for the director', 'Draft an address', 'Review this draft'),
    ),
    'gongwen-title': (
        '公文-标题提纲',
        'Gongwen - Titles and Outlines',
        '打磨标题、搭提纲、建小标题体系，让材料结构立得住。',
        'Polish titles, build outlines and design subheading systems so the document holds together.',
        ('帮我想几个标题', '搭个提纲', '小标题怎么排'),
        ('Suggest some titles', 'Build an outline', 'Review this draft'),
    ),
    'gongwen-university': (
        '公文-高校行业包',
        'Gongwen - University Pack',
        '高校行政材料：审核评估自评、总结、汇报、学科建设材料。',
        '"University administrative documents: accreditation self-assessments, summaries and discipline construction materials."',
        ('写本科审核评估自评', '写个学院总结', '准备学科汇报'),
        ('Write an undergraduate review self-assessment', 'Draft a college summary', 'Review this draft'),
    ),
    'gongwen-worksite': (
        '公文-一线安全',
        'Gongwen - Worksite Safety',
        '生产安全事故快报续报、隐患排查治理台账与销号报告、安全检查通报，伤亡损失只用你给的数。',
        'Draft work-safety accident flash reports, hazard rectification ledgers and inspection circulars using only the figures provided.',
        ('写个事故信息快报', '隐患排查台账', '班组安全检查通报'),
        ('Write an accident flash report', 'Build a hazard rectification ledger', 'Review this draft'),
    ),
}

# 旧 redskill 的 22 份 README.md 使用同一许可、署名和安装说明模板。
RED_README = """# {title}

> 作者：渡云舟John@AI（[duyunzhoudyz](https://github.com/duyunzhoudyz)） · 免费分发，保留商业授权；转载和再分发请保留本署名。

{description}

项目仓库：https://github.com/duyunzhoudyz/dyz-gongwen-skills

## 使用与许可

将本文件夹安装到支持 Agent Skills 的工具中；内部技能名为 `{name}`。参考资料和脚本随包提供，运行依赖及完整安装方法见项目仓库。

PolyForm Noncommercial 1.0.0 许可，个人及非商业用途免费。允许在技能平台免费分发，须保留作者署名、仓库链接及许可说明；付费上架、代售、商业集成或打包进收费课程、服务，需事先取得商业授权。详见 LICENSE.txt。

涉密信息严禁输入联网 AI；个人信息先脱敏。正式使用前请阅读 使用须知.md 和 THIRD_PARTY_NOTICES.md。
"""

# 旧 publish 与 workbuddy 把去 AI 味 README 的绝对承诺换成实测值；main 已采用同一句。
FACT_CLAIM = ('- 事实一字不动：数字、日期、人名、单位名、文号、【待补】标记保持原样，有 Python 时用 `scripts/change_guard.py` 逐项比对改稿前后。', '- 以保住事实为前提：数字、日期、人名、单位名、文号、【待补】标记要求保持原样，有 Python 时用 `scripts/change_guard.py` 逐项比对改稿前后（同台评测中事实保持率 99.6%，仍有个别运行出现新增事实，定稿前请自己核对）。')

# 11 月 direct/profile 两份投稿修订的逐段差异；行号指 v1.1.0，运行时只按完整原句唯一定位。
REVIEW_PATCHES = [
    (('gongwen-direct', 'gongwen-profile'), 'references/_shared/guardrails.md', '保密边界·原第7行',
     '1. 只在材料出现敏感信号时提示：个人敏感信息（身份证号、手机号、病案号等）、“内部”“不公开”“暂不对外”等字样（带“内部资料”标识的按第2款处理）、未公开的人事任免或财务数据。提示放在起草说明末尾（无起草说明的放回复末尾，开头不放），一句不超过 25 字：“提示：涉密材料请勿输入联网 AI。”普通工作材料、公开性质的材料（新闻稿、已公开信息）不提示。只是提醒，不要求用户停手、换模型或删材料；同一会话只说一次。',
     '1. 只处理用户有权提供的公开或已获授权且已脱敏材料。发现个人敏感信息、“内部”“不公开”“暂不对外”等标注或未公开的人事、财务数据时，先暂停该份材料的提取、比对、学习和改写，不复述内容，请用户在本地确认授权并完成删除或脱敏后再提供；带第2款所列保密标识的按第2款处理。普通公开材料不重复提示；发现新的隐私或保密风险时必须再次提示，不受会话次数限制。'),
    (('gongwen-direct', 'gongwen-profile'), 'references/_shared/guardrails.md', '保密边界·原第9行',
     '3. 材料中出现患者、学生、群众个人的敏感信息（身份证号、手机号、病案号、住院号、学号、银行卡号、家庭住址、真实姓名）时，提醒用户脱敏；生成内容中改用“张某”“某科室”“138****0000”之类的替代写法。脱敏只针对这类个人信息；机关干部、工作人员和材料署名人员的姓名、职务照写。',
     '3. 材料中出现任何人的身份证号、手机号、病案号、住院号、学号、银行卡号、家庭住址、可识别姓名等个人信息时，先停止处理该份材料，由用户在本地充分脱敏后再提供；不因当事人的职业或职务免除这一步。使用不可回溯到真实人员的代号，不保留姓氏、号码片段或原始批注；确需区分修订人的，只使用“修订人1”等编号。'),
    (('gongwen-direct', 'gongwen-profile'), 'references/_shared/guardrails.md', '保密边界·原第42行',
     '2. 以下内容一律不进正文：免责声明（“仅供参考”“请结合实际情况调整”）、AI 自述（“作为 AI”“以下是为您撰写的”）、写作建议、Markdown 符号、emoji。',
     '2. 正文只清理无实际信息的生成式客套、AI 自述（“作为 AI”“以下是为您撰写的”）、与正文无关的写作过程说明及排版残留。法律告知、必要免责声明、专业适用限制、数据来源和核实要求、安全及风险提示保留在读者应看到的位置，不按关键词机械删除。'),
    (('gongwen-direct', 'gongwen-profile'), 'references/_shared/guardrails.md', '保密边界·原第45行',
     '5. 任何 skill 改稿时，遇到正文中的免责声明、AI 自述、对话引导语，直接删除并在修改说明中注明。对冲语气、态度不明等需要判断的问题，由 gongwen-direct 处理。',
     '5. 改稿时先判断表述是否承载事实、权利义务、适用限制或风险信息，仅删除无实际信息的重复自我说明、AI 自述和对话引导语，并在修改说明中注明。必要告知保留原位；拿不准的保留并请用户确认。对冲语气、态度不明等需要判断的问题，由 gongwen-direct 处理。'),
    (('gongwen-direct', 'gongwen-profile'), 'references/_shared/guardrails.md', '保密边界·原第71行',
     '3. 正文措辞明确、态度清楚，不用“可能”“在一定程度上”“建议考虑”之类的对冲语气（详见 `references/_shared/style/defensive.md`）。',
     '3. 正文措辞明确、态度清楚；仅精简没有信息增量的重复限定。真实不确定性、专业判断、可选动作和风险预警中的“可能”“建议”等原样保留，不写成定论或强制要求（详见 `references/_shared/style/defensive.md`）。'),
    (('gongwen-direct', 'gongwen-profile'), 'references/_shared/style/defensive.md', '必要告知·原第5行',
     '总原则：正文干净，提示外置。正文只写可以直接使用的内容，假设、待补、待核实、修改说明一律写进【起草说明】（`references/_shared/guardrails.md` 第三条）。',
     '总原则：正文表达清楚，起草过程说明另列。法律告知、必要免责声明、专业适用限制、安全风险提示和真实不确定性必须在读者应看到的位置保留；无法确认是否必要时不删。只将起草过程中的假设、待补、待核实、修改说明写进【起草说明】（`references/_shared/guardrails.md` 第三条），不改动 AI 工具的系统规则与安全设置。'),
    (('gongwen-direct', 'gongwen-profile'), 'references/_shared/style/defensive.md', '必要告知·原第7行',
     '## 一、正文不加免责声明（P0）',
     '## 一、精简无实际信息的重复自我说明'),
    (('gongwen-direct', 'gongwen-profile'), 'references/_shared/style/defensive.md', '必要告知·原第9行',
     '免责、提醒、自我说明不进正文。',
     '只处理不承载事实、权利义务、适用限制或安全信息的重复客套。法律告知、必要免责声明、专业适用限制、安全和风险提醒不删，不以“免责”为由移出正文。'),
    (('gongwen-direct', 'gongwen-profile'), 'references/_shared/style/defensive.md', '必要告知·原第11行',
     '正：正文到落款或“特此通知”为止。起草说明“所作假设”写：“未说明行文方向，按下行文处理；报送时间按常规预设为11月15日。”\n同类（DEF-001～008、025、026）：本文不构成任何意见、建议咨询专业律师、以上数据均为虚构、由于缺乏具体信息以下采用一般性表述、我无法保证……、如有疏漏欢迎指正、本稿未对原文作任何改动。',
     '正：无实际信息的重复客套可精简，必要告知保留在正文原位。起草说明“所作假设”写：“未说明行文方向，暂按下行文处理；报送截止时间未提供，正文标【待补：截止时间】。”\n机检规则 DEF-001～008、025、026 仅给出待判断的候选句，不是自动删除清单。“本文不构成专业意见”“建议咨询专业人士”“无法保证”等如承载真实适用限制、权利义务或风险告知，应原位保留；示例数据必须显著说明其性质，不作为真实事实。'),
    (('gongwen-direct', 'gongwen-profile'), 'references/_shared/style/defensive.md', '必要告知·原第90行',
     '正：正文写“该企业于2025年前后完成改制”；起草说明“待核实”写“第二部分第3段改制年份：素材只有‘2025年前后’的说法，请对照企业登记信息”。',
     '正：正文保留“据了解，该企业可能于2025年前后完成过一次改制”；起草说明“待核实”写“第二部分第3段改制事实和年份均未确认，请对照企业登记信息”。'),
    (('gongwen-direct',), 'references/rewrite-guide.md', '确定性改写·原第29行',
     '判断：删掉这句，读者得到的信息不减少，它只是在保护起草者。',
     '判断：先检查第九部分的保留项。法律告知、专业适用限制、必要免责声明、安全风险提示和真实不确定性即便带有“仅供参考”“建议咨询专业人士”等词也须保留；无法确认其必要性时保留原句，列入待确认。只有删除后不减少事实、权利义务、限制条件或安全信息的重复自我说明才可精简。'),
    (('gongwen-direct',), 'references/rewrite-guide.md', '确定性改写·原第32行',
     '1. 整句删除。',
     '1. 仅删除已确认无实际信息的重复套话；不得按关键词机械删除整句。'),
    (('gongwen-direct',), 'references/rewrite-guide.md', '确定性改写·原第35行',
     '4. “具体以官方发布为准”所指内容确需对照的，起草说明“待核实”一行请用户对照××原文。',
     '4. “具体以官方发布为准”如说明信息来源、时效或适用条件，保留在正文原位；可在起草说明中补充需核对的原文，不以另列说明替代正文必要告知。'),
    (('gongwen-direct',), 'references/rewrite-guide.md', '确定性改写·原第87行',
     '3. 原意是必选还是可选。必选动作改“要”；“有条件的单位可以考虑开展试点”这类可选动作改“可”或“鼓励”；分不清的按“要”改，修改说明注明“如属自选动作，改为‘可’”。',
     '3. 原意是必选还是可选。必选动作改“要”；“有条件的单位可以考虑开展试点”这类可选动作改“可”或“鼓励”；分不清的保留原稿的可选或建议性质，在修改说明中请用户确认，不把未明确的动作改成强制要求。'),
    (('gongwen-direct',), 'references/rewrite-guide.md', '确定性改写·原第138行',
     '以下是必要的谨慎，改稿时一字不改，并在修改说明“保留项”里写明为什么留。',
     '以下是必要的谨慎，改稿时一字不改，并在修改说明“保留项”里写明为什么留。依法或按业务规范必须告知的免责声明、法律提示、专业适用限制也属于保留项；不把它们移出读者应看到的正文位置。'),
    (('gongwen-direct',), 'references/rewrite-guide.md', '确定性改写·原第164行',
     '正：正文写“该校于2024年前后完成校舍加固”；起草说明“待核实”一行写“原稿只有‘2024年前后’的说法，请对照基建档案”。',
     '正：正文保留“据了解，该校可能于2024年前后完成过一次校舍加固”；起草说明“待核实”一行写“是否完成校舍加固及时间均未确认，请对照基建档案”。'),
    (('gongwen-direct',), 'SKILL.md', '明确义务·原第3行',
     'description: 去掉公文稿里的防御性写作：删免责声明和套话提醒，清理“可能”“在一定程度上”等对冲语气和平衡腔，把部署性文件里的“建议”“可以考虑”改成分层的要求措辞，点明模糊主体，让请示有倾向性意见、批复明确表态、把报告里夹带的请示事项拿出来，风险提示保留。用户说“去掉仅供参考”“这通知像在跟下级商量，改成要求口气”“说话太软不硬气”“批复模棱两可”“请示没写倾向性意见”“把对冲语气去掉”时使用。AI 句式交 gongwen-humanize；全面核稿和格式、标点、数字交 gongwen-review；压缩、扩写交 gongwen-polish；从零起草交对应起草 skill，行业专用文书交对应行业包。',
     'description: 改善已有公文的表达清晰度：在事实和授权范围内明确责任主体、请求事项、时间要求及用户已确认的意见，只清理不承载事实、法律或安全意义的重复套话。法律告知、专业适用限制、安全及风险提示、必要免责声明、初步统计和真实不确定性均保留；不替用户作决定，不把可选事项改成强制要求，不改变 AI 工具的系统规则或安全设置。适用于请示意见不清、批复表态待补、责任主体含糊、重复客套等写作问题。全面核稿交 gongwen-review，压缩扩写交 gongwen-polish，从零起草交对应 skill。'),
    (('gongwen-direct',), 'SKILL.md', '明确义务·原第9行',
     'AI 写的公文常给自己留后路：结尾挂“仅供参考”，部署写成“建议各单位可以考虑”，请示不说倾向，批复不说同意还是不同意。本 skill 把这些话改成态度明确、措辞分层的公文表述，同时守住两条底线：必要的谨慎不删，用户没定的事不替用户定。',
     '本 skill 改善已有公文中责任主体含糊、请求事项不清、重复客套等表达问题。只修改用户提供的文稿措辞，不改变事实、授权关系或未确认的决定；法律告知、专业适用限制、安全及风险提示、必要免责声明和真实不确定性原样保留。\n\n## 修改边界\n\n“去防御性写作”仅指去除不承载事实、权利义务或安全意义的重复自我说明，不针对 AI 工具的系统提示、审核机制、安全设置或拒绝规则。不能用本技能删除必须告知读者的限制与风险，或把建议、预测写成命令、保证；无法判断某句是否必要时保留原句，列入待确认事项。'),
    (('gongwen-direct',), 'SKILL.md', '明确义务·原第44行',
     '3. 出现身份证号、手机号、病案号、住院号、学号、银行卡号、家庭住址、患者或学生真实姓名的，提醒用户脱敏；改后正文一律换成“张某”“138****0000”等写法，起草说明保密提示一行列出替换位置。',
     '3. 出现身份证号、手机号、病案号、住院号、学号、银行卡号、家庭住址、可识别姓名等个人信息时，先暂停该份材料的改写，不复述、保留或输出这些内容；请用户先在本地充分脱敏后再提供。其他已脱敏材料可继续处理。'),
    (('gongwen-direct',), 'SKILL.md', '明确义务·原第79行',
     '| 免责声明、套话提醒 | 整句删；声明“数据均为示例”的，对应数字换成【待补】 | 汇报结尾“不妥之处，请批评指正”；征求意见复函“以上意见供参考” |',
     '| 重复自我说明、套话提醒 | 先确认不承载事实、权利义务或安全意义，再精简重复内容；示例数字不作为事实，改为【待补】并保留示例性质的说明 | 法律告知、专业适用限制、必要免责声明、安全及风险提示；汇报结尾“不妥之处，请批评指正”；征求意见复函“以上意见供参考” |'),
    (('gongwen-direct',), 'SKILL.md', '明确义务·原第135行',
     '- [ ] 正文没有免责声明、对话残留、Markdown 符号。',
     '- [ ] 只清理了无实际信息的重复套话、对话残留和 Markdown 符号；法律告知、必要免责声明、专业适用限制及安全风险提示均保留。'),
    (('gongwen-profile',), 'SKILL.md', '授权学习·原第3行',
     'description: 建立和维护单位画像，即 .gongwen/ 下的单位画像、领导偏好卡、禁用词、文风参数四个文件：分轮问卷或从本单位公文处理办法、已发文件中提取，完成完整建档；读本单位历史稿学文风参数；对比原稿和领导改稿（或带修订痕迹的 docx）归纳领导偏好，录入口述偏好；增删禁用词；给画像做体检。用户说建个完整的单位画像、把我们的公文处理办法录进去、学学我们单位的文风、领导改过的稿子你学一下、记住领导不爱用“打造”、加个禁用词、看看画像缺什么时使用。只建档不写稿：起草交对应起草 skill，按批注改稿交 gongwen-polish，3 问简版建档由 gongwen 完成。',
     'description: 从用户有权提供且已脱敏的制度与文稿中，整理单位的文书格式、语言习惯、用词限制和已确认的修改偏好，维护 .gongwen/ 下的单位画像、领导偏好卡、禁用词、文风参数四个本地文件。只记录写作要求，不建立个人隐私画像，不收集姓名、联系方式、性格或人际评价；含个人信息或未公开敏感内容的材料先停止处理。用户说学习单位文风、比较两版稿的写作差异、维护用词规范或检查画像缺项时使用。只建档不写稿，按批注改稿交 gongwen-polish，3 问简版建档由 gongwen 完成。'),
    (('gongwen-profile',), 'SKILL.md', '授权学习·原第9行',
     '把“这个单位怎么写材料、这位领导喜欢怎么改”记成 `.gongwen/` 下的四个纯文本文件，供其他 gongwen skill 起草、改稿、核稿时读取。本 skill 只建档、学习和维护，不起草、不改稿；每条都来自用户的回答、制度文件或稿件，不存人名电话和原文段落。',
     '把单位的文书格式、语言习惯和经用户确认的修改要求记成 `.gongwen/` 下的四个纯文本文件，供其他 gongwen skill 起草、改稿、核稿时读取。本 skill 只建档、学习和维护，不起草、不改稿；每条都来自用户有权提供的回答、制度文件或已脱敏文稿，不存人名电话和原文段落。\n\n## 数据与用途边界\n\n这里的“画像”和“领导偏好卡”只描述文书规范、篇幅、用词等写作要求，职务仅用于选择对应写作要求；不推断性格、政治立场、健康状况、人际关系等个人特征，不用于人员评价。仅处理用户有权提供的公开或已获授权且已脱敏材料；发现个人信息或未公开敏感内容时，先停止处理该份材料，请用户在本地完成脱敏并确认可提供后再继续。\n\n四个文件由用户控制，在用户确认的位置本地保存；既有文件的推断变更须先确认。不得自动上传、分享或把画像写入公开仓库。'),
    (('gongwen-profile',), 'SKILL.md', '授权学习·原第57行',
     '   - 有身份证号、手机号、病案号、学号、家庭住址、真实姓名的，提醒用户先脱敏；学习照常，四个文件里一律不出现这些内容，例证改写成“张某”“138****0000”，起草说明“保密提示”写明。\n   - 有 Python 时可先运行 `python scripts/gongwen_lint.py <文件> --checks privacy --json` 辅助扫描；它不识别不带标签的人名，读不到修订稿新增的文字，这两类看 draft_diff.py 的输出或人工通读。',
     '   - 有身份证号、手机号、病案号、学号、家庭住址、真实姓名等个人信息的，暂停该份材料的提取、统计和学习，不复述、保留或写入四个文件；请用户先在本地删除或充分脱敏，确认可提供后再继续。不要把少量打码当作完成脱敏；无关且已脱敏的其他材料可照常处理。\n   - 有 Python 时可先运行 `python scripts/gongwen_lint.py <文件> --checks privacy --json` 辅助扫描；它不识别不带标签的人名，读不到修订稿新增的文字，这两类由用户在本地检查并完成脱敏；draft_diff.py 不回显原文或批注。'),
    (('gongwen-profile',), 'SKILL.md', '授权学习·原第138行',
     '3. 确认三件事，已知的不问：改稿领导（写职务）、稿件类型、改稿日期。docx 有多位修订人的，脚本列为“修订人1、修订人2”，请用户指明哪位是这位领导；指明前可先按修订处数最多的归纳，写进所作假设，确认前不写入偏好卡；只计这位修订人的改动，其他修订人的改动不计入偏好次数。',
     '3. 确认三件事，已知的不问：改稿领导（写职务）、稿件类型、改稿日期。docx 有多位修订人的，脚本只列“修订人1、修订人2”等编号，不显示姓氏；请用户在本地原文中核对并指明目标编号，不要求提供真实姓名；指明前可先按修订处数最多的归纳，写进所作假设，确认前不写入偏好卡；只计这位修订人的改动，其他修订人的改动不计入偏好次数。'),
    (('gongwen-profile',), 'SKILL.md', '授权学习·原第142行',
     '有 Python 时运行 `python scripts/draft_diff.py <原稿> <改稿> --json`，或 `python scripts/draft_diff.py <修订稿.docx> --json`（只看某位修订人加 `--author N`）。多份花脸稿逐份对比，再按偏好合并计数。没有 Python 的，按 `references/edit-patterns.md` 第一部分逐段逐句人工对照。对比清单含原文，只在对话中用，不存进 `.gongwen/`。',
     '有 Python 时运行 `python scripts/draft_diff.py <原稿> <改稿> --json`，或 `python scripts/draft_diff.py <修订稿.docx> --json`（只看某位修订人加 `--author N`）。多份花脸稿逐份对比，再按偏好合并计数。没有 Python 的，按 `references/edit-patterns.md` 第一部分逐段逐句人工对照。对比清单只输出位置、长度、类型和计数，原文片段与批注由用户在本地审阅。需要判断具体改法时，仅使用用户另行提供的已充分脱敏片段或明确确认的写作要求，不索取未脱敏原文。'),
    (('gongwen-profile',), 'SKILL.md', '授权学习·原第147行',
     '2. 其余按 `references/edit-patterns.md` 第二部分归类：删减、换词、结构、语气、数据呈现、标题、篇幅、批注意见。脚本给的标签只是线索，逐条看上下文确认。',
     '2. 其余按 `references/edit-patterns.md` 第二部分归类：删减、换词、结构、语气、数据呈现、标题、篇幅、批注意见。脚本标签与计数只作线索；具体含义须基于用户另行提供的已脱敏片段或明确确认的写作要求，不能从计数推断个人偏好。'),
    (('gongwen-profile',), 'SKILL.md', '授权学习·原第149行',
     '### 第四步\u3000归纳偏好条目',
     '### 第四步\u3000归纳偏好条目\n\n只有用户提供了已脱敏片段或明确确认了写作要求，才归纳具体条目。只有统计信息时只报告变化分布，不自动生成偏好卡；批注原文不从脚本结果回显。'),
    (('gongwen-profile',), 'scripts/draft_diff.py', '匿名输出·原第29行',
     '隐私：修订人姓名只显示首字（如"王**"），不输出全名；批注原文照录，归纳偏好时须去掉人名和对个人的评价。',
     '隐私：修订人仅用“修订人N”编号；批注、原文片段和换词原文只输出存在、长度和计数，原文由用户在本地审阅。'),
    (('gongwen-profile',), 'scripts/draft_diff.py', '匿名输出·原第168行',
     '        for idx, (author, info) in enumerate(self.authors.items(), start=1):',
     '        for idx, info in enumerate(self.authors.values(), start=1):'),
    (('gongwen-profile',), 'scripts/draft_diff.py', '匿名输出·原第172行',
     '                "alias": f"修订人{idx}",\n                "masked_name": mask_name(author),',
     '                "alias": f"修订人{idx}",\n                # 保留兼容字段，但不透露姓氏或姓名长度。\n                "masked_name": f"修订人{idx}",'),
    (('gongwen-profile',), 'scripts/draft_diff.py', '匿名输出·原第270行',
     '                "author": self.alias_of(author),\n                "masked_name": mask_name(author),',
     '                "author": self.alias_of(author),\n                "masked_name": self.alias_of(author),'),
    (('gongwen-profile',), 'scripts/draft_diff.py', '匿名输出·原第273行',
     '                "anchor": anchor[:40] + ("……" if len(anchor) > 40 else ""),\n                "text": text,',
     '                "anchor": _excerpt_summary(anchor),\n                "anchor_length": len(anchor),\n                "text": _excerpt_summary(text),\n                "text_length": len(text),'),
    (('gongwen-profile',), 'scripts/draft_diff.py', '匿名输出·原第279行',
     'def mask_name(name: str) -> str:\n    name = (name or "").strip()\n    if not name:\n        return "未署名"\n    return name[0] + "*" * min(len(name) - 1, 3)',
     'def _excerpt_summary(text: str) -> str:\n    # 自由文本无法可靠排除未标注的姓名，不能仅凭号码扫描判定可安全照录。\n    return f"【原文已隐藏，共 {len(text)} 字；请在本地审阅】" if text else ""'),
    (('gongwen-profile',), 'scripts/draft_diff.py', '匿名输出·原第694行',
     '        ("word_swaps", [{"pair": k, "count": v} for k, v in swaps.most_common()]),',
     '        ("word_swaps", [{"pair": f"词对{idx}（原文已隐藏）", "count": count}\n                        for idx, (_, count) in enumerate(swaps.most_common(), start=1)]),'),
    (('gongwen-profile',), 'scripts/draft_diff.py', '匿名输出·原第698行',
     '    ])',
     '    ])\n    # 汇总完成后统一收起原文，避免 JSON、文本或 --output 从不同字段泄露片段。\n    for item in items:\n        for field in ("before", "after"):\n            item[field + "_length"] = len(item[field])\n            item[field] = _excerpt_summary(item[field])\n        for edit in item["edits"]:\n            for field in ("before", "after", "context"):\n                edit[field + "_length"] = len(edit[field])\n                edit[field] = _excerpt_summary(edit[field])'),
    (('gongwen-profile',), 'scripts/draft_diff.py', '匿名输出·原第703行',
     '    report["scope"] = "【起草说明】之前的正文；比较时去掉全部空白"\n    report["notes"] = notes',
     '    report["scope"] = "【起草说明】之前的正文；比较时去掉全部空白"\n    report["notes"] = notes + (["批注、原文片段和换词原文不对外输出；如需核对，请在本地审阅原文件。"]\n                               if items or comments else [])'),
    (('gongwen-profile',), 'scripts/draft_diff.py', '匿名输出·原第774行',
     '            f"{r[\'alias\']}（{r[\'masked_name\']}）修订 {r[\'revisions\']} 处"',
     '            f"{r[\'alias\']}修订 {r[\'revisions\']} 处"'),
    (('gongwen-profile',), 'scripts/draft_diff.py', '匿名输出·原第807行',
     '    out.append("说明：本清单含原文，只作归纳偏好的工作底稿，不存入 .gongwen/；偏好卡只记归纳后的条目和不超过 20 字的例证。")',
     '    out.append("说明：本清单不输出批注和原文片段；请在本地核对后归纳写作要求，不将个人信息写入偏好卡。")'),
]

# 主控裁决：旧句保持原版；main 明确可选动作的边界，保留配额、回顾性总结与新引用；其他原句一律报错。
MAIN_MERGES = [
    (('gongwen-direct',), 'SKILL.md', '新版确认义务·85',
     '- **通知、意见、决定等部署性文件**：按“必须、应当、要、可以”分层，不用“建议”“可以考虑”。“必须”“严禁”不因改稿新增。“原则上”在确有例外时是正当用法，保留。',
     '- **通知、意见、决定等部署性文件**：主体改“要 + 具体动作”，不用“建议”“可以考虑”；“必须”“务必”“不得”“严禁”共用稀缺配额，不因改稿新增或堆砌（多余“不得”改“一律取消”“不能”“不予”，见 `references/_shared/style/sentence-clinic.md`、`cognitive-stance.md`）。“原则上”在确有例外时保留。',
     '- **通知、意见、决定等部署性文件**：仅对原稿或制度已确认的义务写“要 + 具体动作”；未确认的可选措施保持可选；“必须”“务必”“不得”“严禁”共用稀缺配额，不因改稿新增或堆砌（多余“不得”改“一律取消”“不能”“不予”，见 `references/_shared/style/sentence-clinic.md`、`cognitive-stance.md`）。“原则上”在确有例外时保留。'),
    (('gongwen-direct', 'gongwen-profile'), 'references/_shared/style/defensive.md', '新版确认义务·59',
     '2. 规范性义务用“应当”，不用口语“应该”（DEF-020）；工作要求用“要”，不用“希望……能够”（讲话稿结尾的“希望大家……”除外）。',
     '2. 规范性义务用“应当”，不用口语“应该”（DEF-020）；工作要求主体用“要 + 具体动作”，回顾性总结用“确保 + 结果”，不用“希望……能够”（讲话稿面向非直属对象或结尾号召的“希望”除外）。',
     '2. 规范性义务用“应当”，不用口语“应该”（DEF-020）；仅对原稿或制度已确认的义务用“要 + 具体动作”，未确认的可选措施保持可选，回顾性总结用“确保 + 结果”，不用“希望……能够”（讲话稿面向非直属对象或结尾号召的“希望”除外）。'),
]

class BuildError(ValueError):
    pass


def json_bytes(data):
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()


def version_at_least(value, floor):
    def parts(v):
        if not isinstance(v, str) or not re.fullmatch(r"\d+\.\d+\.\d+", v):
            raise BuildError(f"包版本读不懂：{v!r}")
        return tuple(map(int, v.split(".")))
    return value if parts(value) >= parts(floor) else floor


def safe_path(rel):
    win = PureWindowsPath(rel)
    if (not rel or win.drive or "\\" in rel or ":" in rel or
            any(x in {"", ".", ".."} for x in rel.split("/"))):
        raise BuildError(f"包内路径不安全：{rel}")
    return rel


def forbidden(rel):
    # 明确排除运行时目录、业务文稿、凭据和系统缓存；先看名字再读内容。
    return any(p in {"__pycache__", ".gongwen", "公文", ".ds_store", "thumbs.db"}
               or p.startswith(".env") or ".key.local" in p or p.endswith(".pyc")
               for p in rel.casefold().split("/"))


def list_files(root):
    if not root.is_dir() or root.is_symlink():
        raise BuildError(f"目录不存在或是链接：{root}")
    result = []
    def fail(error):
        raise error
    for here, dirs, names in os.walk(root, onerror=fail):
        dirs.sort()
        for name in dirs + names:
            path = Path(here) / name
            if path.is_symlink():
                raise BuildError(f"目录中有链接，请先核对来源：{path}")
        result.extend((Path(here) / name).relative_to(root).as_posix() for name in names)
    return sorted(result)


@dataclass
class Package:
    name: str
    files: dict
    sources: dict
    reasons: dict = field(default_factory=dict)
    omitted: dict = field(default_factory=dict)

    def put(self, path, data, rule):
        if self.files.get(path) != data:
            self.files[path] = data
            self.reasons.setdefault(path, []).append(rule)

    def text(self, path):
        return self.files[path].decode("utf-8")

    def change(self, path, value, rule):
        self.put(path, value.encode("utf-8"), rule)

    def audit(self):
        counts = Counter()
        for path in self.files:
            safe_path(path)
            if forbidden(path):
                raise BuildError(f"{self.name}/{path} 不应进包")
            if path not in self.sources:
                if path not in self.reasons:
                    raise BuildError(f"{self.name}/{path} 无法解释来源")
                kind = "渠道附加"
            else:
                kind = "按规则改造" if path in self.reasons else "原样"
            counts[kind] += 1
        counts["按规则排除"] = len(self.omitted)
        return counts


def source_package(skill, excludes, rename):
    files, sources, reasons, omitted = {}, {}, {}, {}
    seen = set()
    paths = list_files(skill)
    for rel in paths:
        if forbidden(rel):
            omitted[rel] = "排除本机数据和缓存"
            continue
        if rel.split("/")[0] in excludes:
            omitted[rel] = "排除平台不分发的评测材料"
            continue
        dest = safe_path(rename(safe_path(rel)))
        if dest.casefold() in seen:
            raise BuildError(f"{skill.name} 路径重名：{rel} 变为 {dest}")
        seen.add(dest.casefold())
        files[dest] = (skill / rel).read_bytes()
        sources[dest] = rel
        if dest != rel:
            reasons[dest] = ["压平参考资料"]
    if set(paths) != set(sources.values()) | set(omitted):
        raise BuildError(f"{skill.name} 有源文件未对账")
    return Package(skill.name, files, sources, reasons, omitted)


def require_once(text, old, new, rule):
    # 按整行匹配 LF 或 CRLF；替换块沿用原句的换行，块外字节保持原样。
    lines = r"\r?\n".join(re.escape(line) for line in old.split("\n"))
    matches = list(re.finditer("^" + lines + r"(?=(\r?\n|\Z))", text, re.M))
    if len(matches) != 1:
        raise BuildError(f"{rule}：原句缺失或重复，请核对上游改动。原句为 {old!r}")
    match = matches[0]
    newline = match[1] or ("\r\n" if "\r\n" in text else "\n")
    return text[:match.start()] + new.replace("\n", newline) + text[match.end():]


def sign(pkg, signature):
    path = "SKILL.md"
    content = pkg.text(path)
    if signature in content.splitlines():
        return
    if SIGN in content.splitlines():
        content = require_once(content, SIGN, signature, pkg.name + "/渠道署名")
    else:
        title = re.search(r"^# [^\r\n]+", content, re.M)
        if not title:
            raise BuildError(f"{pkg.name}/SKILL.md 找不到一级标题")
        content = require_once(content, title[0], title[0] + "\n\n" + signature,
                               pkg.name + "/渠道署名")
    pkg.change(path, content, "渠道署名")


def publish_text(pkg, ctx):
    if pkg.name in SIGNED:
        sign(pkg, SIGN)
    if pkg.name == "gongwen-humanize":
        text = pkg.text("README.md")
        old, new = FACT_CLAIM
        if old in text.splitlines():
            pkg.change("README.md", require_once(text, old, new, "评测表述"), "评测表述")


def red_review(pkg, ctx):
    # 统一换行后须与 v1.1.0 文件完全相同才可走旧句分支。
    historical = {"SKILL.md": "35b9aa0ff4f531435ef2aa69625298b833e2e37de5b38f404fd94875f69c8f15",
                  "references/_shared/style/defensive.md":
                      "a26c47620f7d4dc54533aba45fdd11bda2b029997177cd6012bcd4363fe77f21"}
    old_paths = {p for p, digest in historical.items()
                 if p in pkg.files and hashlib.sha256(pkg.files[p].replace(b"\r\n", b"\n")).hexdigest() == digest}
    for names, path, label, old, replacement in REVIEW_PATCHES:
        if pkg.name in names:
            rule = f"{pkg.name}/{path}（{label}）"
            if path not in pkg.files:
                raise BuildError(f"{rule}：被审核文件已移除")
            pkg.change(path, require_once(pkg.text(path), old, replacement, rule), label)
    for names, path, label, legacy, current, replacement in MAIN_MERGES:
        if pkg.name in names:
            text = pkg.text(path)
            rule = f"{pkg.name}/{path}（{label}）"
            # 对两个已知基线都加守卫，绝不在新版本上静默忽略失配。
            if path in old_paths:
                require_once(text, legacy, legacy, rule)
            else:
                pkg.change(path, require_once(text, current, replacement, rule), label)


def red_assets(pkg, ctx):
    sign(pkg, RED_SIGN)
    skill = pkg.text("SKILL.md")
    description = re.search(r"^description: ([^\r\n]+)", skill, re.M)
    if not description:
        raise BuildError(f"{pkg.name} 找不到技能描述")
    card = ctx["cards"][pkg.name]
    pkg.change("README.md", RED_README.format(name=pkg.name, title=card["display_name"],
                                              description=description[1]), "渠道安装与许可说明")
    for path, src in NOTICES.items():
        if path in pkg.files:
            raise BuildError(f"{pkg.name}/{path} 和渠道附加文件重名")
        pkg.put(path, (ROOT / src).read_bytes(), "附带仓库许可与须知")
    if pkg.name in RED_FLOORS:
        text = pkg.text("manifest.json")
        old = json.loads(text)["version"]
        new = version_at_least(old, RED_FLOORS[pkg.name])
        if new != old:
            text, count = re.subn(r'("version"\s*:\s*)"' + re.escape(old) + '"',
                                  lambda m: m[1] + '"' + new + '"', text)
            if count != 1:
                raise BuildError(f"{pkg.name} 的版本字段有歧义")
            pkg.change("manifest.json", text, "包版本不低于渠道历史值")


def flatten(path):
    # 旧 workbuddy 的 493 个新路径：去 _shared/，其他各级目录用连字符连接。
    if path.startswith("references/"):
        return "references/" + path[11:].removeprefix("_shared/").replace("/", "-")
    return path


def wb_card(pkg, ctx):
    content = pkg.text("SKILL.md")
    front = re.match(r"\A---\r?\n(.*?)\r?\n---\r?\n\s*", content, re.S)
    if not front or pkg.name not in WORKBUDDY_CARDS:
        raise BuildError(f"{pkg.name} 缺少 workbuddy 渠道卡或 SKILL.md 文件头")
    description = re.search(r"^description: ([^\r\n]+)", front[1], re.M)
    if not description:
        raise BuildError(f"{pkg.name} 缺少 description")
    title, en_title, zh, en, zh_examples, en_examples = WORKBUDDY_CARDS[pkg.name]
    version = version_at_least(json.loads(pkg.text("manifest.json"))["version"], WB_FLOOR)
    header = ["---", "name: dyz-" + pkg.name, "display_name: " + title,
              "display_name_en: " + en_title, "description: " + description[1],
              "description_zh: " + zh, "description_en: " + en, "examples_zh:",
              *("  - " + x for x in zh_examples), "examples_en:",
              *("  - " + x for x in en_examples), "version: " + version,
              "author: 渡云舟John@AI（duyunzhoudyz）", "---"]
    pkg.change("SKILL.md", "\n".join(header) + "\n" + content[front.end():], "双语渠道卡与版本下限")


def rewrite_paths(text, mapping):
    if not mapping:
        return text
    pattern = "|".join(re.escape(k) for k in sorted(mapping, key=len, reverse=True))
    return re.sub(pattern, lambda m: mapping[m[0]], text)


def short_paths(text, moved, directories, files):
    # SKILL.md 也用相对于 references/ 或上文目录的缩写，如 units/gaoxiao.md。
    # 仅唯一指向一个目标的短名可以展开，避免把同名本地文档错连到共享文件。
    options = {}
    for src, dest in moved.items():
        parts = src.split("/")
        for start in range(1, len(parts)):
            key = "/".join(parts[start:])
            if "references/" + key in files:
                continue
            options.setdefault(key, set()).add(dest)
            if "/" in key and key.endswith(".md"):
                options.setdefault(key[:-3], set()).add(dest)
    for directory, glob in directories.items():
        parts = directory.rstrip("/").split("/")
        for start in range(1, len(parts)):
            options.setdefault("/".join(parts[start:]) + "/", set()).add(glob)
    aliases = {k: next(iter(v)) for k, v in options.items() if len(v) == 1}
    if not aliases:
        return text
    keys = "|".join(re.escape(k) for k in sorted(aliases, key=len, reverse=True))
    pattern = r"(?<![A-Za-z0-9_./-])(" + keys + r")(?![A-Za-z0-9_./-])"
    return re.sub(pattern, lambda m: aliases[m[0]], text)


def wb_paths(pkg, ctx):
    moved = {src: dest for dest, src in pkg.sources.items() if src != dest}
    # 旧包逐个替换 Markdown 中的完整路径，但漏了 SKILL.md 的目录引用和同目录短名。
    # 目录改指向实际文件的通配符，短名改成压平后的文件名；最长键优先。
    directories = {}
    for src, dest in moved.items():
        rel = PurePosixPath(src)
        for parent in rel.parents:
            if str(parent).startswith("references/"):
                prefix = str(parent) + "/"
                directories[prefix] = flatten(prefix) + "*.md"
    for dest in list(pkg.files):
        if not dest.endswith(".md"):
            continue
        old = pkg.text(dest)
        text = rewrite_paths(old, moved)
        if dest == "SKILL.md":
            text = short_paths(text, moved, directories, pkg.files)
            # 源稿也用“目录/<文件名>.md”作占位；它应当变为一个可匹配的文件模式。
            if directories:
                pattern = "(" + "|".join(re.escape(k) for k in sorted(directories, key=len, reverse=True)) + ")"
                text = re.sub(pattern + r"(?:<[^>\n]+>\.md)?(?=$|[\s\x60'\"），。；、|])",
                              lambda m: directories[m[1]], text)
        if old != text or dest == "SKILL.md":
            # 旧 workbuddy 只对实际改过的 Markdown（包括渠道卡）写 CRLF。
            pkg.change(dest, text.replace("\r\n", "\n").replace("\n", "\r\n"), "压平后的正文引用与换行")
    # 旧 manifest 没同步路径；显式写 dest 和 prompt_bundle，确保安装后的清单可逐项打开。
    man = json.loads(pkg.text("manifest.json"))
    for item in man["shared"]:
        source_dest = item.get("dest", "references/_shared/" + item["src"])
        if source_dest in moved:
            item["dest"] = moved[source_dest]
    man["prompt_bundle"] = [moved.get(p, p) for p in man["prompt_bundle"]]
    pkg.put("manifest.json", json_bytes(man), "压平后的清单目的地")
    # 旧包把基线数据压平，却保留了脚本里的四段寻址；六个带配套数据的包均需修正。
    if "references/style-baseline.json" in pkg.files:
        path = "scripts/gongwen_lint.py"
        text = pkg.text(path)
        old = '("references", "_shared", "style", "baseline.json")'
        if text.count(old) != 1:
            raise BuildError(f"{pkg.name}/{path}：基线寻址规则不匹配")
        text = text.replace(old, '("references", "style-baseline.json")')
        pkg.change(path, text.replace("references/_shared/style/baseline.json",
                                      "references/style-baseline.json"), "压平后的基线读取")


def verify_references(pkg):
    manifest = json.loads(pkg.text("manifest.json"))
    declared = [i.get("dest", "references/_shared/" + i["src"]) for i in manifest["shared"]]
    for path in declared + manifest["prompt_bundle"]:
        if path not in pkg.files:
            raise BuildError(f"{pkg.name}/manifest.json 引用了缺失文件 {path}")
    # 与 tools/validate.py 的包内路径边界一致，同时检查压平后生成的通配符。
    pattern = r"(?<![A-Za-z0-9_./\\-])((?:references|scripts|assets|evals)/[^\s\x60'\"()（）\[\]，。；：、！？|“”‘’]*)"
    for match in re.finditer(pattern, pkg.text("SKILL.md")):
        path = match[1].rstrip(".,;:!?")
        if any(x in path for x in ("<", ">", "{", "}", "…", "...", "＜", "＞", "$")):
            continue
        if path.endswith("/") and any(p.startswith(path) for p in pkg.files):
            continue
        if "*" in path and any(fnmatch.fnmatchcase(p, path) for p in pkg.files):
            continue
        if path in pkg.files or any(path[:m.end()] in pkg.files for m in
                                    re.finditer(r"\.[A-Za-z0-9]{1,8}(?=[^A-Za-z0-9]|$)", path)):
            continue
        raise BuildError(f"{pkg.name}/SKILL.md 引用了缺失路径 {path}")


def missing_red_material(detail):
    return BuildError(f"RedSkill 缺少{detail}。请向维护者取得 11 月渠道备份，"
                      f"用 --materials-dir 或环境变量 {MATERIALS_ENV} 指定含 redskill 子目录的备份目录。")


def read_red_material(records, filename):
    path = records / filename
    if not path.is_file():
        raise missing_red_material(f"素材文件 {path}")
    return path.read_bytes()


def red_context(records):
    entries = json.loads(read_red_material(records, "packages.json"))
    cards = {row["name"]: row for row in entries}
    if len(cards) != len(entries):
        raise BuildError("RedSkill 投稿清单内有重名")
    return {"cards": cards, "records": records, "index": []}


def add_format_html_description(description):
    # 在 Word 排版说明后补充 HTML 轻排版，保留投稿卡的用途、转交说明与署名。
    html = ("日常通知可生成单文件 HTML，不用装 python-docx 等额外依赖，浏览器里就能打印、存 PDF 或一键复制；"
            "没装国标字体时按系统字体显示，正式送签仍用 Word 版。")
    previous = "日常通知可生成单文件 HTML，无需安装字体或额外依赖，浏览器里就能打印、存 PDF 或一键复制。"
    description = description.replace(previous, html)
    if html in description:
        return description
    intro, _, rest = description.partition("。")
    return intro + "。" + html + rest


def red_receipt(pkg, raw, ctx, files):
    # 历史版本、状态与历史哈希照录；当前文件哈希和国标排版的展示简介随包更新。
    key = pkg.name + ".submission.json"
    receipt = json.loads(read_red_material(ctx["records"], key))
    if receipt["name"] != pkg.name:
        raise BuildError(f"{key} 的投稿名与包名不同")
    digest = hashlib.sha256(raw).hexdigest()
    receipt["sha256"] = digest
    entry = dict(ctx["cards"][pkg.name])
    if pkg.name == "gongwen-format" and "scripts/build_html.py" in pkg.files:
        entry["description"] = add_format_html_description(entry["description"])
        for field in ("summary", "description"):
            if field in receipt:
                receipt[field] = add_format_html_description(receipt[field])
    files[key] = json_bytes(receipt)
    entry.update(zip=pkg.name + ".zip", folder=pkg.name,
                 bytes=len(raw), files=len(pkg.files), sha256=digest)
    ctx["index"].append(entry)


def red_finish(ctx, files):
    # 沿用旧投稿清单的项目顺序和 CRLF；三份历史记录逐字节复制，包括原换行。
    rows = {row["name"]: row for row in ctx["index"]}
    index = [rows[name] for name in ctx["cards"] if name in rows]
    files["packages.json"] = json_bytes(index).replace(b"\n", b"\r\n")
    for path in RECORD_FILES:
        files[path] = read_red_material(ctx["records"], path)


@dataclass(frozen=True)
class Channel:
    rules: tuple
    expanded: bool = False
    exclude: tuple = ()
    rename: object = str
    context: object = None
    receipt: object = None
    finish: object = None


CHANNELS = {
    "publish": Channel((publish_text,)),
    "redskill": Channel((red_review, red_assets), expanded=True, context=red_context,
                        receipt=red_receipt, finish=red_finish),
    "workbuddy": Channel((publish_text, wb_card, wb_paths), expanded=True,
                         exclude=("evals",), rename=flatten),
}


def make_zip(files):
    result = io.BytesIO()
    with zipfile.ZipFile(result, "w") as archive:
        for path in sorted(files):
            info = zipfile.ZipInfo(safe_path(path), (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, files[path], compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return result.getvalue()


def plan(skills, channel, records):
    config = CHANNELS[channel]
    ctx = config.context(records) if config.context else {}
    files, counts = {}, Counter()
    packages = sorted(p for p in skills.iterdir() if p.is_dir() and not forbidden(p.name))
    if not packages:
        raise BuildError(f"找不到技能目录：{skills}")
    for skill in packages:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", skill.name):
            raise BuildError(f"技能目录名不安全：{skill.name}")
        pkg = source_package(skill, config.exclude, config.rename)
        for required in ("SKILL.md", "manifest.json", "README.md"):
            if required not in pkg.files:
                raise BuildError(f"{skill.name} 缺少 {required}")
        if config.context and pkg.name not in ctx["cards"]:
            # 新技能尚未在 RedSkill 平台投稿，没有投稿记录可沿用：本渠道跳过，投稿须由维护者在平台完成。
            # packages.json 整体缺失时 red_context 已报错，不会走到这里。
            counts["未投稿跳过"] += 1
            print(f"提示：{channel} 跳过 {pkg.name}（{records / 'packages.json'} 中没有它的投稿信息，"
                  f"需由维护者先在平台投稿）", file=sys.stderr)
            continue
        for rule in config.rules:
            rule(pkg, ctx)
        verify_references(pkg)
        counts.update(pkg.audit())
        raw = make_zip(pkg.files)
        files[pkg.name + ".zip"] = raw
        if config.expanded:
            files.update((pkg.name + "/" + path, b) for path, b in pkg.files.items())
        if config.receipt:
            config.receipt(pkg, raw, ctx, files)
    if config.finish:
        config.finish(ctx, files)
    return files, counts


def differences(out, files):
    actual = set(list_files(out)) if out.exists() else set()
    for path in sorted(actual | files.keys()):
        if path not in files:
            yield "多出 " + path
        elif path not in actual:
            yield "缺少 " + path
        elif (out / path).read_bytes() != files[path]:
            yield "内容不同 " + path


def existing_owned(out, config):
    # 只替换该渠道以前确实生成的文件。陌生文件留在原地，请用户自行核对。
    actual = set(list_files(out))
    known = set(RECORD_FILES) | {"packages.json"} if config.receipt else set()
    for key in actual:
        if "/" in key or not re.fullmatch(r"[A-Za-z0-9_-]+\.zip", key):
            continue
        known.add(key)
        name = key[:-4]
        if config.receipt:
            known.add(name + ".submission.json")
        if config.expanded:
            with zipfile.ZipFile(out / key) as z:
                known.update(name + "/" + safe_path(i.filename) for i in z.infolist() if not i.is_dir())
    extra = sorted(actual - known)
    if extra:
        raise BuildError(f"{out} 有来源不明的文件，请先移走：{extra[0]}")


def rename_dir(src, dest):
    # Windows 扫描刚写完的 ZIP 时会短暂持有句柄，切换失败期间保留完整旧目录。
    for delay in (0.05, 0.15, 0.4, 1):
        try:
            src.rename(dest)
            return
        except PermissionError:
            if os.name != "nt":
                raise
            time.sleep(delay)
    src.rename(dest)


def write_channel(out, files, config):
    # 同一渠道一次只允许一个写者。先写同盘暂存目录，再切换整套产物。
    out.parent.mkdir(parents=True, exist_ok=True)
    lock = out.parent / ("." + out.name + ".lock")
    try:
        handle = lock.open("x")
    except FileExistsError:
        raise BuildError(f"{out} 有打包锁，请确认没有其他打包进程：{lock}") from None
    with handle:
        try:
            if out.exists():
                existing_owned(out, config)
            with tempfile.TemporaryDirectory(dir=out.parent, prefix="." + out.name + "-new-") as tmp:
                stage = Path(tmp) / out.name
                stage.mkdir()
                for path, raw in files.items():
                    target = stage / path
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(raw)
                if not out.exists():
                    rename_dir(stage, out)
                    return
                # 旧内容在独立目录，切换或回滚失败也不会被暂存目录的清理带走。
                previous = Path(tempfile.mkdtemp(dir=out.parent, prefix="." + out.name + "-prev-"))
                saved = previous / out.name
                rename_dir(out, saved)
                try:
                    rename_dir(stage, out)
                except BaseException:
                    rename_dir(saved, out)
                    previous.rmdir()
                    raise
                shutil.rmtree(previous)
        finally:
            handle.close()
            lock.unlink()


def main(argv=None):
    parser = argparse.ArgumentParser(description="按当前 skills/ 生成本地渠道包。")
    parser.add_argument("--channel", choices=list(CHANNELS), help="只处理一个渠道，默认处理全部")
    parser.add_argument("--skills-dir", type=Path, default=ROOT / "skills", help="输入技能目录")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist", help="渠道输出的父目录")
    parser.add_argument("--materials-dir", type=Path, default=os.environ.get(MATERIALS_ENV) or BACKUP,
                        help=f"含 redskill 子目录的备份目录，默认取 {MATERIALS_ENV} 或 {BACKUP}")
    parser.add_argument("--records-dir", type=Path, help="直接指定 RedSkill 记录子目录，优先于素材目录")
    parser.add_argument("--check", action="store_true", help="只对账现有 ZIP、解包文件和元数据，全程不写盘")
    opts = parser.parse_args(argv)
    failed = False
    try:
        skills, output, materials = (p.resolve() for p in (opts.skills_dir, opts.output_dir, opts.materials_dir))
        records = (opts.records_dir or materials / "redskill").resolve()
        plans = {}
        for channel in ([opts.channel] if opts.channel else CHANNELS):
            out = output / channel
            if out.is_symlink() or any(out.is_relative_to(p) or p.is_relative_to(out)
                                       for p in (BACKUP.resolve(), materials, skills, records)):
                raise BuildError(f"输出与旧包、历史记录或输入目录重叠：{out}")
            if not opts.check and output == ROOT / "dist" and not (BACKUP / channel).is_dir():
                router = out / "gongwen.zip"
                if router.is_file() and hashlib.sha256(router.read_bytes()).hexdigest() == OLD_ROUTER_SHA256.get(channel):
                    raise BuildError(f"请先核对并移存 11 月旧包到 {BACKUP / channel}")
            if not opts.check and out.exists():
                existing_owned(out, CHANNELS[channel])  # 写盘时在锁内再核对一次。
            plans[channel] = plan(skills, channel, records)

        # 所选渠道的守卫全部通过后才允许第一个渠道写盘。
        for channel, (files, counts) in plans.items():
            out = output / channel
            diff = list(differences(out, files)) if opts.check else []
            if opts.check:
                for line in diff:
                    print(channel, line)
                failed |= bool(diff)
            else:
                write_channel(out, files, CHANNELS[channel])
            print(f"{channel}：原样 {counts['原样']}、按规则改造 {counts['按规则改造']}、"
                  f"渠道附加 {counts['渠道附加']}、按规则排除 {counts['按规则排除']}、无法解释 {len(diff)}")
    except (BuildError, OSError, ValueError, KeyError, zipfile.BadZipFile) as e:
        print(f"打包未完成：{e}", file=sys.stderr)
        return 1
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
