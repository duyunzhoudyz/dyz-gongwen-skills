# -*- coding: utf-8 -*-
"""revise_docx.py 1.1.0 新增功能的单元测试：段落拆分与合并、事实批注、.txt/.md 原稿提示、
单元格内制表符（版记）、Markdown 改稿去标记、固定提示与两种统计口径。

运行：python -m unittest tests.revise.test_revise_docx_v11
"""
from __future__ import annotations

import json
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape

from tests.revise.test_revise_docx import (DEFAULT_ROOT, FIXED_DATE, W, W_NS, RevisionTestCase, document_xml,
                                           make_docx, para, read_document, run)
from tests.revise.test_revise_docx import rd

REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
W_DEL_MARK = W + "pPr/" + W + "rPr/" + W + "del"
W_INS_MARK = W + "pPr/" + W + "rPr/" + W + "ins"


def body_paragraphs(root: ET.Element):
    return [p for p in root.find(W + "body") if p.tag == W + "p"]


def tab_para(left: str, right: str) -> str:
    """一个 run 里“左<制表符>右”，与版记的写法相同。"""
    return ('<w:p><w:pPr><w:tabs><w:tab w:val="right" w:pos="8565"/></w:tabs></w:pPr>'
            '<w:r><w:rPr><w:sz w:val="28"/></w:rPr><w:t>%s</w:t><w:tab/><w:t>%s</w:t></w:r></w:p>'
            % (escape(left), escape(right)))


def single_cell_table(paragraph_xml: str) -> str:
    return "<w:tbl><w:tr><w:tc>%s</w:tc></w:tr></w:tbl>" % paragraph_xml


class SplitMergeTest(RevisionTestCase):
    def report(self, stdout: str) -> dict:
        return json.loads(stdout)

    def test_pure_split_uses_paragraph_mark(self):
        body = para("今年完成全区校舍维修工作。明年启动操场改造工程。") + para("请认真落实。")
        revised = "今年完成全区校舍维修工作。\n明年启动操场改造工程。\n请认真落实。\n"
        code, out, stdout, err, _ = self.revise(body, revised, "--json")
        self.assertEqual(code, 0, err)
        report = self.report(stdout)
        self.assertEqual(report["summary"]["paragraphs_split"], 1)
        self.assertEqual(report["summary"]["paragraphs_inserted"], 0)
        self.assertEqual(report["summary"]["paragraphs_deleted"], 0)
        root = self.root_of(out)
        paragraphs = body_paragraphs(root)
        self.assertEqual(len(paragraphs), 3)
        # 前段的段落符记为插入，文字没有删除，只有一个修订元素（段落符）
        self.assertIsNotNone(paragraphs[0].find(W_INS_MARK))
        self.assertIsNone(paragraphs[1].find(W_INS_MARK))
        self.assertFalse(list(root.iter(W + "delText")))
        self.assertEqual(report["summary"]["revision_elements"], 1)
        self.assertEqual(report["summary"]["changes"], 1)
        # 两段都沿用原段落属性
        self.assertIsNotNone(paragraphs[0].find(W + "pPr/" + W + "jc"))
        self.assertEqual(rd.replay_lines(root, "accept"),
                         ["今年完成全区校舍维修工作。", "明年启动操场改造工程。", "请认真落实。"])
        self.assertEqual(rd.replay_lines(root, "reject"),
                         ["今年完成全区校舍维修工作。明年启动操场改造工程。", "请认真落实。"])

    def test_split_with_inline_edits_and_formatting(self):
        body = ('<w:p><w:pPr><w:jc w:val="both"/></w:pPr>%s%s</w:p>'
                % (run("各学校要在1月10日前完成校舍排查，", bold=True), run("并于1月20日前报送整改清单。")))
        revised = "各学校务必在1月10日前完成校舍排查。\n各学校于1月20日前报送整改清单。\n"
        code, out, stdout, err, _ = self.revise(body, revised, "--json")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.report(stdout)["summary"]["paragraphs_split"], 1)
        root = self.root_of(out)
        paragraphs = body_paragraphs(root)
        self.assertEqual(len(paragraphs), 2)
        self.assertIsNotNone(paragraphs[0].find(W_INS_MARK))
        # 前段的文字沿用加粗
        self.assertTrue(any(r.find(W + "rPr/" + W + "b") is not None for r in paragraphs[0].iter(W + "r")))
        self.assertEqual(rd.replay_lines(root, "accept"), revised.split())
        self.assertEqual(rd.replay_lines(root, "reject"), ["各学校要在1月10日前完成校舍排查，并于1月20日前报送整改清单。"])

    def test_merge_deletes_paragraph_mark(self):
        body = para("本次检查覆盖全区所有中小学，") + para("重点检查校舍、消防和食品安全。")
        revised = "本次检查覆盖全区所有中小学，重点检查校舍、消防和食品安全。\n"
        code, out, stdout, err, _ = self.revise(body, revised, "--json")
        self.assertEqual(code, 0, err)
        report = self.report(stdout)
        self.assertEqual(report["summary"]["paragraphs_merged"], 1)
        self.assertEqual(report["summary"]["paragraphs_deleted"], 0)
        self.assertEqual(report["summary"]["paragraphs_inserted"], 0)
        root = self.root_of(out)
        paragraphs = body_paragraphs(root)
        self.assertIsNotNone(paragraphs[0].find(W_DEL_MARK))
        self.assertIsNone(paragraphs[1].find(W_DEL_MARK))
        self.assertFalse(list(root.iter(W + "delText")))
        self.assertEqual(rd.replay_lines(root, "accept"), [revised.strip()])
        self.assertEqual(rd.replay_lines(root, "reject"),
                         ["本次检查覆盖全区所有中小学，", "重点检查校舍、消防和食品安全。"])

    def test_merge_over_empty_paragraph_and_leading_spaces(self):
        body = (para("本次检查覆盖全区所有中小学，") + "<w:p/>"
                + para("\u3000\u3000重点检查校舍、消防和食品安全工作。"))
        revised = "本次检查覆盖全区所有中小学，重点检查校舍、消防和食品安全。\n"
        code, out, stdout, err, _ = self.revise(body, revised, "--json")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.report(stdout)["summary"]["paragraphs_merged"], 1)
        root = self.root_of(out)
        paragraphs = body_paragraphs(root)
        self.assertIsNotNone(paragraphs[0].find(W_DEL_MARK))
        self.assertIsNotNone(paragraphs[1].find(W_DEL_MARK))  # 中间的空段落一并合并
        self.assertEqual(rd.replay_lines(root, "accept"), [revised.strip()])

    def test_new_paragraph_is_not_mistaken_for_split(self):
        body = para("各学校要在1月10日前完成校舍排查。")
        revised = "各学校务必在1月10日前完成校舍排查。\n另请各校报送联系人名单和值班安排表。\n"
        code, out, stdout, err, _ = self.revise(body, revised, "--json")
        self.assertEqual(code, 0, err)
        summary = self.report(stdout)["summary"]
        self.assertEqual(summary["paragraphs_split"], 0)
        self.assertEqual(summary["paragraphs_inserted"], 1)
        self.assertEqual(summary["paragraphs_modified"], 1)

    def test_split_and_merge_alignment_units(self):
        ops = rd.align(["甲乙丙丁戊己。庚辛壬癸子丑。"], ["甲乙丙丁戊己。", "庚辛壬癸子丑。"], [True], [False])
        self.assertEqual([(o.kind, o.a, o.b, o.b2) for o in ops], [("split", 0, 0, 1)])
        ops = rd.align(["甲乙丙丁戊己，", "庚辛壬癸子丑。"], ["甲乙丙丁戊己，庚辛壬癸子丑。"], [True, True], [True, False])
        self.assertEqual([(o.kind, o.a, o.a2, o.b) for o in ops], [("merge", 0, 1, 0)])
        # 不可合并（如段落有分节符）时退回一配一加整段删除
        ops = rd.align(["甲乙丙丁戊己，", "庚辛壬癸子丑。"], ["甲乙丙丁戊己，庚辛壬癸子丑。"], [True, True], [False, False])
        self.assertNotIn("merge", [o.kind for o in ops])
        self.assertEqual(rd.split_point([(2, 3, "XY")], 6, 3), (3, [(2, 3, "X")], [(0, 0, "Y")]))

    def test_fact_change_inside_split_is_reported(self):
        body = para("全区共有82所中小学参加检查。检查结果将于月底通报。")
        revised = "全区共有85所中小学参加检查。\n检查结果将于月底通报。\n"
        code, out, stdout, err, _ = self.revise(body, revised, "--json")
        self.assertEqual(code, 0, err)
        report = self.report(stdout)
        self.assertEqual(report["summary"]["paragraphs_split"], 1)
        self.assertEqual(len(report["fact_changes"]), 1)
        self.assertIn("82所", report["fact_changes"][0]["missing"])


class TabCellTest(RevisionTestCase):
    """P2-1：版记等单元格段落含制表符时按格处理并写入修订。"""

    def test_imprint_date_change_is_written(self):
        body = para("正文。") + single_cell_table(tab_para("某区教育局办公室", "2026年10月7日印发"))
        revised = "正文。\n某区教育局办公室\t2026年10月8日印发\n"
        code, out, stdout, err, _ = self.revise(body, revised, "--json")
        self.assertEqual(code, 0, err)
        report = json.loads(stdout)
        self.assertEqual(report["not_written"], [])
        root = self.root_of(out)
        tbl = root.find(W + "body").find(W + "tbl")
        self.assertTrue(list(tbl.iter(W + "ins")))
        self.assertTrue(list(tbl.iter(W + "del")))
        self.assertEqual(rd.replay_lines(root, "accept")[-1], "某区教育局办公室\t2026年10月8日印发")
        self.assertEqual(rd.replay_lines(root, "reject")[-1], "某区教育局办公室\t2026年10月7日印发")
        # 制表符本身不动
        p = tbl.find(".//" + W + "p")
        self.assertEqual(len(list(p.iter(W + "tab"))), 2)  # 段落属性中的制表位 1 个 + 正文制表符 1 个

    def test_cell_with_tab_next_to_plain_cell(self):
        body = ("<w:tbl><w:tr><w:tc><w:p>%s</w:p></w:tc><w:tc>%s</w:tc></w:tr></w:tbl>"
                % (run("抄送"), tab_para("区政府办", "区财政局")))
        revised = "抄送\t区政府办\t区财政局、区应急局\n"
        code, out, stdout, err, _ = self.revise(body, revised, "--json")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(stdout)["not_written"], [])
        self.assertEqual(rd.replay_lines(self.root_of(out), "accept"), ["抄送\t区政府办\t区财政局、区应急局"])

    def test_real_column_change_still_reported(self):
        body = single_cell_table(tab_para("某区教育局办公室", "2026年10月7日印发"))
        revised = "某区教育局办公室\t2026年10月8日\t印发\n"
        code, _, stdout, err, _ = self.revise(body, revised, "--json")
        self.assertEqual(code, 0, err)
        reasons = [item["reason"] for item in json.loads(stdout)["not_written"]]
        self.assertTrue(any("列数" in r for r in reasons), reasons)


def docx_with_comments(path: Path, body: str) -> Path:
    """带 document.xml.rels 与两条原有批注（编号 0、7）的原稿。"""
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="%s">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/comments.xml" ContentType="%s"/>'
        '</Types>' % (CT_NS, rd.COMMENTS_CONTENT_TYPE))
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="%s">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
            'Target="styles.xml"/>'
            '<Relationship Id="rId2" Type="%s" Target="comments.xml"/></Relationships>' % (REL_NS, rd.COMMENTS_REL_TYPE))
    comments = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<w:comments xmlns:w="%s">'
                '<w:comment w:id="0" w:author="审稿人" w:initials="审"><w:p><w:r><w:t>原有批注一</w:t></w:r></w:p></w:comment>'
                '<w:comment w:id="7" w:author="审稿人" w:initials="审"><w:p><w:r><w:t>原有批注二</w:t></w:r></w:p></w:comment>'
                '</w:comments>' % W_NS)
    root_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                 '<Relationships xmlns="%s"><Relationship Id="rId1" '
                 'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
                 'Target="word/document.xml"/></Relationships>' % REL_NS)
    with zipfile.ZipFile(str(path), "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("word/document.xml", document_xml(body))
        zf.writestr("word/_rels/document.xml.rels", rels)
        zf.writestr("word/comments.xml", comments)
        zf.writestr("word/styles.xml", '<?xml version="1.0"?><w:styles xmlns:w="%s"/>' % W_NS)
    return path


class CommentFactsTest(RevisionTestCase):
    BODY = para("今年安排校舍维修经费150万元，于2026年10月16日前完成。") + para("请认真落实。")
    REVISED = "今年安排校舍维修经费180万元，于2026年10月16日前完成。\n请认真落实。\n"

    def read_part(self, path: Path, name: str) -> bytes:
        with zipfile.ZipFile(str(path)) as zf:
            return zf.read(name)

    def test_new_comments_part(self):
        code, out, stdout, err, original = self.revise(self.BODY, self.REVISED, "--json", "--comment-facts",
                                                       "--author", "张审核")
        self.assertEqual(code, 0, err)
        report = json.loads(stdout)
        self.assertTrue(report["comment_facts"])
        self.assertEqual(report["summary"]["fact_comments"], 1)
        self.assertEqual(report["fact_changes"][0]["comment"], "已写批注")
        comments = rd.parse_xml(self.read_part(out, "word/comments.xml"))
        items = list(comments.iter(W + "comment"))
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].get(W + "author"), "张审核")
        self.assertEqual(items[0].get(W + "date"), FIXED_DATE)
        text = self.texts(items[0], "t")
        self.assertIn("疑似改动事实：原“150万元”→改“180万元”，请核对", text)
        self.assertIsNotNone(items[0].find(".//" + W + "annotationRef"))
        cid = items[0].get(W + "id")
        root = self.root_of(out)
        first = body_paragraphs(root)[0]
        for tag in ("commentRangeStart", "commentRangeEnd", "commentReference"):
            self.assertEqual([el.get(W + "id") for el in root.iter(W + tag)], [cid], tag)
        # 批注范围落在修订所在的段落，且引用 run 不在修订元素里
        self.assertIsNotNone(first.find(W + "commentRangeStart"))
        for wrapper in root.iter(W + "ins"):
            self.assertFalse(list(wrapper.iter(W + "commentReference")))
        # 修订编号与批注编号不冲突
        rev_ids = {el.get(W + "id") for el in root.iter() if el.tag in (W + "ins", W + "del")}
        self.assertNotIn(cid, rev_ids)
        # 内容类型与关系
        types = self.read_part(out, "[Content_Types].xml").decode("utf-8")
        self.assertIn('PartName="/word/comments.xml"', types)
        self.assertIn(rd.COMMENTS_CONTENT_TYPE, types)
        rels = rd.parse_xml(self.read_part(out, "word/_rels/document.xml.rels"))
        self.assertTrue(any(r.get("Type") == rd.COMMENTS_REL_TYPE and r.get("Target") == "comments.xml" for r in rels))
        # 回放不受批注影响；未动的部件逐字节照抄
        self.assertEqual(rd.replay_lines(root, "accept"), self.REVISED.split())
        with zipfile.ZipFile(str(original)) as a, zipfile.ZipFile(str(out)) as b:
            for name in ("_rels/.rels", "docProps/core.xml", "word/styles.xml"):
                self.assertEqual(a.read(name), b.read(name))
            self.assertEqual(b.infolist()[0].filename, "[Content_Types].xml")
        # 报告里写明已写批注
        code, _, stdout, _, _ = self.revise(self.BODY, self.REVISED, "--comment-facts")
        self.assertIn("已在修订稿对应位置写入 1 条批注", stdout)

    def test_append_to_existing_comments(self):
        body = ('<w:p><w:commentRangeStart w:id="0"/>%s<w:commentRangeEnd w:id="0"/>'
                '<w:r><w:commentReference w:id="0"/></w:r></w:p>' % run("本次检查覆盖全区82所中小学。"))
        original = docx_with_comments(self.tmp / "原稿.docx", body)
        before_types = self.read_part(original, "[Content_Types].xml")
        before_rels = self.read_part(original, "word/_rels/document.xml.rels")
        rev = self.write_text("改稿.txt", "本次检查覆盖全区85所中小学。\n")
        out = self.tmp / "输出.docx"
        code, stdout, err = self.run_main(str(original), str(rev), "-o", str(out), "--date", FIXED_DATE,
                                          "--comment-facts", "--json")
        self.assertEqual(code, 0, err)
        comments = rd.parse_xml(self.read_part(out, "word/comments.xml"))
        ids = [c.get(W + "id") for c in comments.iter(W + "comment")]
        self.assertEqual(ids[:2], ["0", "7"])
        self.assertEqual(len(ids), 3)
        self.assertEqual(len(set(ids)), 3)
        self.assertGreater(int(ids[2]), 7)
        self.assertIn("原“82所”→改“85所”", self.texts(list(comments.iter(W + "comment"))[2], "t"))
        # 已有 Override 与关系时不重复添加，两个部件逐字节不动
        self.assertEqual(self.read_part(out, "[Content_Types].xml"), before_types)
        self.assertEqual(self.read_part(out, "word/_rels/document.xml.rels"), before_rels)
        root = self.root_of(out)
        self.assertEqual(sorted(el.get(W + "id") for el in root.iter(W + "commentReference")), sorted(["0", ids[2]]))

    def test_no_fact_change_no_comments_part(self):
        code, out, stdout, err, original = self.revise(para("请认真落实。"), "请务必认真落实。\n", "--json",
                                                       "--comment-facts")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(stdout)["summary"]["fact_comments"], 0)
        with zipfile.ZipFile(str(original)) as a, zipfile.ZipFile(str(out)) as b:
            self.assertEqual(sorted(a.namelist()), sorted(b.namelist()))

    def test_comment_follows_fact_inside_split(self):
        body = para("全区共有82所中小学参加检查。检查结果将于12月20日前通报。")
        cases = (("全区共有85所中小学参加检查。\n检查结果将于12月20日前通报。\n", 0),
                 ("全区共有82所中小学参加检查。\n检查结果将于12月25日前通报。\n", 1))
        for revised, index in cases:
            code, out, stdout, err, _ = self.revise(body, revised, "--json", "--comment-facts")
            self.assertEqual(code, 0, err)
            self.assertEqual(json.loads(stdout)["summary"]["paragraphs_split"], 1)
            paragraphs = body_paragraphs(self.root_of(out))
            self.assertEqual(len(paragraphs), 2)
            holders = [k for k, p in enumerate(paragraphs) if p.find(W + "commentRangeStart") is not None]
            self.assertEqual(holders, [index], revised)

    def test_comment_facts_needs_fact_check(self):
        code, out, _, err, _ = self.revise(self.BODY, self.REVISED, "--comment-facts", "--no-fact-check")
        self.assertEqual(code, 2)
        self.assertIn("--no-fact-check", err)
        self.assertFalse(out.exists())


class MarkdownRevisedTest(RevisionTestCase):
    """P2-2：.md 改稿去掉行首块级标记和行内 **，.txt 原样。"""

    def revise_md(self, body: str, text: str, *extra: str):
        original = make_docx(self.tmp / "原稿.docx", body)
        rev = self.write_text("改稿.md", text)
        out = self.tmp / "输出.docx"
        code, stdout, err = self.run_main(str(original), str(rev), "-o", str(out), "--date", FIXED_DATE, *extra)
        return code, out, stdout, err

    def test_markdown_markers_removed(self):
        body = (para("关于开展冬季校园安全检查的通知") + para("一、总体要求") + para("校舍安全。")
                + para("消防安全。") + para("请各校高度重视。") + para("联系人：李某"))
        text = ("# 关于开展冬季校园安全检查的通知\n\n## 一、总体要求\n\n- 校舍安全。\n* 消防安全。\n"
                "> 请各校**高度**重视。\n1. 联系人：李某\n\n---\n")
        code, out, stdout, err = self.revise_md(body, text, "--json")
        self.assertEqual(code, 0, err)
        root = self.root_of(out)
        self.assertFalse(list(root.iter(W + "ins")))
        self.assertFalse(list(root.iter(W + "del")))
        report = json.loads(stdout)
        self.assertEqual(report["markdown_lines_cleaned"], 7)  # 两个标题、两条列表、引用、有序列表、分隔线

    def test_txt_is_not_cleaned(self):
        code, out, stdout, err, _ = self.revise(para("一、总体要求"), "## 一、总体要求\n", "--json")
        self.assertEqual(code, 0, err)
        self.assertIsNone(json.loads(stdout)["markdown_lines_cleaned"])
        self.assertEqual(rd.replay_lines(self.root_of(out), "accept"), ["## 一、总体要求"])

    def test_numbered_original_keeps_ordered_markers(self):
        body = para("附件：1. 鉴定报告") + para("2. 维修预算表")
        code, out, _, err = self.revise_md(body, "附件：1. 鉴定报告\n2. 维修预算表\n")
        self.assertEqual(code, 0, err)
        self.assertFalse(list(self.root_of(out).iter(W + "del")))

    def test_strip_markdown_rules(self):
        cases = {
            "### 三、工作要求": "三、工作要求",
            "#3机组检修": "#3机组检修",
            "> > 引文": "引文",
            "- **加强**组织领导": "加强组织领导",
            "+ 项目": "项目",
            "1) 第一项": "第一项",
            "| 项目 | **金额** |": "项目\t金额",
            "|---|:---:|": "",
            "***": "",
            "2026年**10月**": "2026年10月",
            "-5℃以下": "-5℃以下",
        }
        for src, want in cases.items():
            self.assertEqual(rd.strip_markdown(src), want, src)
        self.assertEqual(rd.strip_markdown("1. 第一项", keep_numbered=True), "1. 第一项")


class OriginalNotWordTest(RevisionTestCase):
    def test_txt_and_md_original_give_commands(self):
        rev = self.write_text("改稿.txt", "文字。\n")
        for name in ("原稿.txt", "原稿.md"):
            src = self.write_text(name, "文字。\n")
            code, _, err = self.run_main(str(src), str(rev))
            self.assertEqual(code, 2)
            self.assertIn("原稿不是 Word 文件", err)
            self.assertIn("build_docx.py", err)
            self.assertIn("lite_docx.py", err)
            self.assertIn(str(src.with_suffix(".docx")), err)
            self.assertFalse(list(self.tmp.glob("*-修订*.docx")))


class NotesAndCountsTest(RevisionTestCase):
    def test_fixed_note_in_json_and_markdown(self):
        code, _, stdout, err, _ = self.revise(para("重点抓好四个方面。"), "重点抓好五个方面。\n", "--json")
        self.assertEqual(code, 0, err)
        self.assertIn(rd.NOTE_UNCOUNTED, json.loads(stdout)["notes"])
        code, _, stdout, _, _ = self.revise(para("重点抓好四个方面。"), "重点抓好五个方面。\n")
        self.assertIn("## 提示", stdout)
        self.assertIn("汉字数量词", stdout)

    def test_changes_and_revision_elements(self):
        # 一处删除（“乙丙”）跨批注锚点，写成两个 w:del：改动 1 处，修订元素 2 个
        body = ('<w:p>%s<w:commentRangeStart w:id="0"/>%s<w:commentRangeEnd w:id="0"/>'
                '<w:r><w:commentReference w:id="0"/></w:r></w:p>') % (run("甲乙"), run("丙丁戊己庚。"))
        code, out, stdout, err, _ = self.revise(body, "甲丁戊己庚。\n", "--json")
        self.assertEqual(code, 0, err)
        summary = json.loads(stdout)["summary"]
        root = self.root_of(out)
        elements = [el for el in root.iter() if el.tag in (W + "ins", W + "del")]
        self.assertEqual(summary["revision_elements"], len(elements))
        self.assertEqual(summary["revision_elements"], 2)
        self.assertEqual(summary["changes"], 1)
        code, _, stdout, _, _ = self.revise(body, "甲丁戊己庚。\n")
        self.assertIn("改动 1 处", stdout)
        self.assertIn("修订元素 2 个", stdout)

    def test_version(self):
        self.assertEqual(rd.VERSION, "1.2.0")


if __name__ == "__main__":
    import unittest
    unittest.main()
