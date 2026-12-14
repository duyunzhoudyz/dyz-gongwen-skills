# -*- coding: utf-8 -*-
"""shared/scripts/revise_docx.py 的单元测试：段内修订、整段增删、表格、降级、命名空间、确定性、事实守卫。

运行：python -m unittest tests.revise.test_revise_docx
"""
from __future__ import annotations

import io
import json
import re
import shutil
import sys
import tempfile
import unittest
import zipfile
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from xml.sax.saxutils import escape

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "shared" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import revise_docx as rd  # noqa: E402

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
W = "{%s}" % W_NS
FIXED_DATE = "2026-12-01T09:00:00Z"

CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/word/document.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
    '</Types>'
)
ROOT_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" '
    'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
    'Target="word/document.xml"/></Relationships>'
)
CORE = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties">'
        '</cp:coreProperties>')
DEFAULT_ROOT = 'xmlns:w="%s" xmlns:r="%s"' % (W_NS, R_NS)


def run(text: str, bold: bool = False) -> str:
    rpr = "<w:rPr><w:b/></w:rPr>" if bold else ""
    return '<w:r>%s<w:t xml:space="preserve">%s</w:t></w:r>' % (rpr, escape(text))


def para(text: str, bold: bool = False) -> str:
    return "<w:p><w:pPr><w:jc w:val=\"both\"/></w:pPr>%s</w:p>" % run(text, bold)


def table(rows) -> str:
    body = "".join("<w:tr>" + "".join("<w:tc><w:p>%s</w:p></w:tc>" % run(c) for c in row) + "</w:tr>"
                   for row in rows)
    return "<w:tbl>%s</w:tbl>" % body


def document_xml(body: str, root_attrs: str = DEFAULT_ROOT) -> str:
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n'
            '<w:document %s><w:body>%s<w:sectPr/></w:body></w:document>' % (root_attrs, body))


def make_docx(path: Path, body: str, root_attrs: str = DEFAULT_ROOT) -> Path:
    with zipfile.ZipFile(str(path), "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", CONTENT_TYPES)
        zf.writestr("_rels/.rels", ROOT_RELS)
        zf.writestr("docProps/core.xml", CORE)
        zf.writestr("word/document.xml", document_xml(body, root_attrs))
        zf.writestr("word/styles.xml", '<?xml version="1.0"?><w:styles xmlns:w="%s"/>' % W_NS)
    return path


def canon(element: ET.Element):
    """元素的结构化表示（标签、属性、文字、子元素），与序列化时的命名空间前缀无关。"""
    return (element.tag, sorted(element.attrib.items()), element.text or "", element.tail or "",
            [canon(child) for child in element])


def read_document(path: Path) -> bytes:
    with zipfile.ZipFile(str(path)) as zf:
        return zf.read("word/document.xml")


class RevisionTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="revise_docx_test_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write_text(self, name: str, text: str) -> Path:
        path = self.tmp / name
        path.write_bytes(text.encode("utf-8"))
        return path

    def run_main(self, *args: str):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = rd.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def revise(self, body: str, revised: str, *extra: str, root_attrs: str = DEFAULT_ROOT):
        """生成原稿、改稿并运行脚本，返回（退出码，输出路径，标准输出，标准错误，原稿路径）。"""
        original = make_docx(self.tmp / "原稿.docx", body, root_attrs)
        rev = self.write_text("改稿.txt", revised)
        out = self.tmp / "输出.docx"
        args = [str(original), str(rev), "-o", str(out), "--date", FIXED_DATE] + list(extra)
        code, stdout, stderr = self.run_main(*args)
        return code, out, stdout, stderr, original

    def root_of(self, path: Path) -> ET.Element:
        return rd.parse_xml(read_document(path))

    @staticmethod
    def texts(element: ET.Element, tag: str) -> str:
        return "".join(t.text or "" for t in element.iter(W + tag))


class InlineEditTest(RevisionTestCase):
    def test_replay_accept_equals_revised_and_reject_equals_original(self):
        body = para("各学校要在1月10日前完成校舍排查。") + para("请认真落实。")
        code, out, _, err, _ = self.revise(body, "各学校务必在1月10日前全面完成校舍排查。\n请认真落实。\n")
        self.assertEqual(code, 0, err)
        root = self.root_of(out)
        self.assertEqual(rd.replay_lines(root, "accept"), ["各学校务必在1月10日前全面完成校舍排查。", "请认真落实。"])
        self.assertEqual(rd.replay_lines(root, "reject"), ["各学校要在1月10日前完成校舍排查。", "请认真落实。"])
        self.assertTrue(list(root.iter(W + "ins")))
        self.assertTrue(list(root.iter(W + "del")))
        # 删除部分用 w:delText 并保留空白属性；插入的 run 沿用原 run 的字符属性
        for deleted in root.iter(W + "del"):
            for t in deleted.iter(W + "delText"):
                self.assertEqual(t.get("{http://www.w3.org/XML/1998/namespace}space"), "preserve")
            self.assertFalse(list(deleted.iter(W + "t")))

    def test_number_is_atomic(self):
        code, out, _, err, _ = self.revise(para("该项目计划于2025年底完工。"), "该项目计划于2026年6月底完工。\n")
        self.assertEqual(code, 0, err)
        root = self.root_of(out)
        deleted = [self.texts(d, "delText") for d in root.iter(W + "del")]
        self.assertTrue(deleted)
        self.assertTrue(any("2025" in d for d in deleted), deleted)
        self.assertNotIn("5", deleted)
        for d in deleted:
            self.assertFalse(re.search(r"(?<!\d)\d{1,3}(?!\d)", d) and "2025" not in d, d)
        self.assertEqual(rd.replay_lines(root, "accept"), ["该项目计划于2026年6月底完工。"])

    def test_close_edits_are_merged(self):
        # “快→速”与“项目→工程”之间只隔“推进”两个字，并成一处
        edits = rd.diff_text("加快推进项目建设", "加速推进工程建设")
        self.assertEqual(len(edits), 1, edits)
        code, out, _, err, _ = self.revise(para("加快推进项目建设"), "加速推进工程建设\n")
        self.assertEqual(code, 0, err)
        root = self.root_of(out)
        self.assertEqual(len(list(root.iter(W + "del"))), 1)
        self.assertEqual(len(list(root.iter(W + "ins"))), 1)

    def test_far_edits_stay_separate(self):
        edits = rd.diff_text("今年完成道路硬化工程，明年启动绿化提升项目。", "今年完成道路改造工程，明年启动绿化美化项目。")
        self.assertEqual(len(edits), 2, edits)

    def test_low_similarity_replaces_whole_paragraph(self):
        edits = rd.diff_text("春天来了。", "会议研究部署安全生产工作。")
        self.assertEqual(edits, [(0, 5, "会议研究部署安全生产工作。")])

    def test_comment_anchors_stay_outside_revisions(self):
        body = ('<w:p><w:commentRangeStart w:id="0"/>%s<w:commentRangeEnd w:id="0"/>'
                '<w:r><w:commentReference w:id="0"/></w:r></w:p>') % run("请各单位按时报送材料。")
        code, out, _, err, _ = self.revise(body, "请各单位及时报送材料。\n")
        self.assertEqual(code, 0, err)
        root = self.root_of(out)
        for tag in ("ins", "del"):
            for el in root.iter(W + tag):
                self.assertFalse(list(el.iter(W + "commentRangeStart")))
                self.assertFalse(list(el.iter(W + "commentReference")))
        p = root.find(W + "body").find(W + "p")
        self.assertIsNotNone(p.find(W + "commentRangeStart"))
        self.assertEqual(rd.replay_lines(root, "accept"), ["请各单位及时报送材料。"])


class ParagraphTest(RevisionTestCase):
    def test_whole_paragraph_delete_and_insert(self):
        body = para("第一段保持不变。") + para("第二段将被删除，内容与其他段完全不同。") + para("第三段保持不变。")
        revised = "第一段保持不变。\n第三段保持不变。\n新增加的一段说明文字。\n"
        code, out, _, err, _ = self.revise(body, revised)
        self.assertEqual(code, 0, err)
        root = self.root_of(out)
        paragraphs = list(root.find(W + "body").iter(W + "p"))
        deleted = [p for p in paragraphs if rd.para_mark(p, W + "del")]
        inserted = [p for p in paragraphs if rd.para_mark(p, W + "ins")]
        self.assertEqual(len(deleted), 1)
        self.assertEqual(len(inserted), 1)
        self.assertIsNotNone(deleted[0].find(W + "pPr/" + W + "rPr/" + W + "del"))
        self.assertIsNotNone(inserted[0].find(W + "pPr/" + W + "rPr/" + W + "ins"))
        # 新段落深拷贝邻段的段落属性
        self.assertIsNotNone(inserted[0].find(W + "pPr/" + W + "jc"))
        self.assertEqual(rd.replay_lines(root, "accept"), ["第一段保持不变。", "第三段保持不变。", "新增加的一段说明文字。"])
        self.assertEqual(rd.replay_lines(root, "reject"),
                         ["第一段保持不变。", "第二段将被删除，内容与其他段完全不同。", "第三段保持不变。"])

    def test_insert_at_beginning(self):
        code, out, _, err, _ = self.revise(para("正文内容。"), "关于某事项的通知\n正文内容。\n")
        self.assertEqual(code, 0, err)
        root = self.root_of(out)
        self.assertEqual(rd.replay_lines(root, "accept"), ["关于某事项的通知", "正文内容。"])
        self.assertEqual(rd.replay_lines(root, "reject"), ["正文内容。"])

    def test_draft_note_is_ignored(self):
        code, out, stdout, err, _ = self.revise(
            para("正文内容。"), "正文内容。\n\n【起草说明】\n本次删去了2025年的数据。\n", "--json")
        self.assertEqual(code, 0, err)
        root = self.root_of(out)
        self.assertFalse(list(root.iter(W + "ins")))
        self.assertFalse(list(root.iter(W + "del")))
        self.assertEqual(json.loads(stdout)["fact_changes"], [])

    def test_blank_lines_and_spaces_make_no_revision(self):
        code, out, _, err, _ = self.revise(para("第一段。") + para("第二段。"), "  第一段。  \n\n\n第二段。\n")
        self.assertEqual(code, 0, err)
        root = self.root_of(out)
        self.assertFalse(list(root.iter(W + "ins")))
        self.assertFalse(list(root.iter(W + "del")))


class TableTest(RevisionTestCase):
    def test_cell_edit(self):
        body = para("附表如下。") + table([["项目", "金额"], ["外墙维修", "35万元"]])
        code, out, _, err, _ = self.revise(body, "附表如下。\n项目\t金额\n外墙饰面维修\t35万元\n")
        self.assertEqual(code, 0, err)
        root = self.root_of(out)
        tbl = root.find(W + "body").find(W + "tbl")
        self.assertTrue(list(tbl.iter(W + "ins")))
        self.assertEqual(rd.replay_lines(root, "accept")[-1], "外墙饰面维修\t35万元")
        self.assertEqual(rd.replay_lines(root, "reject")[-1], "外墙维修\t35万元")

    def test_row_count_change_with_merged_cells_is_not_written(self):
        # 1.2.0 起表格行增删可以写修订（见 test_revise_docx_v12），含合并单元格的表格行数变化时仍整表不写
        body = para("附表如下。") + table([["项目", "金额"], ["外墙维修", "35万元"]]).replace(
            "<w:tc>", '<w:tc><w:tcPr><w:vMerge w:val="restart"/></w:tcPr>', 1)
        original = make_docx(self.tmp / "原稿.docx", body)
        before = canon(rd.parse_xml(read_document(original)).find(W + "body").find(W + "tbl"))
        code, out, stdout, err, _ = self.revise(body, "附表如下。\n项目\t金额\n外墙维修\t36万元\n电路改造\t28万元\n",
                                                "--json")
        self.assertEqual(code, 0, err)
        report = json.loads(stdout)
        self.assertTrue(any("表格" in item["location"] and "行数" in item["reason"] for item in report["not_written"]),
                        report["not_written"])
        tbl = self.root_of(out).find(W + "body").find(W + "tbl")
        self.assertEqual(canon(tbl), before)
        self.assertFalse(list(tbl.iter(W + "ins")))


class DegradeTest(RevisionTestCase):
    def _assert_paragraph_untouched(self, body: str, revised: str, keyword: str):
        original = make_docx(self.tmp / "原稿.docx", body)
        before = canon(rd.parse_xml(read_document(original)).find(W + "body").find(W + "p"))
        code, out, stdout, err, _ = self.revise(body, revised, "--json")
        self.assertEqual(code, 0, err)
        report = json.loads(stdout)
        self.assertTrue(any(keyword in item["reason"] for item in report["not_written"]), report["not_written"])
        root = self.root_of(out)
        self.assertEqual(canon(root.find(W + "body").find(W + "p")), before)
        return root

    def test_hyperlink_paragraph(self):
        body = ('<w:p>%s<w:hyperlink r:id="rId5">%s</w:hyperlink></w:p>' % (run("详见"), run("某网站"))
                + para("其余段落。"))
        root = self._assert_paragraph_untouched(body, "详情见某网站\n其余段落有改动。\n", "超链接")
        # 其他段落照常写修订
        self.assertTrue(list(root.iter(W + "ins")))

    def test_drawing_paragraph(self):
        body = '<w:p>%s<w:r><w:drawing/></w:r>%s</w:p>' % (run("如图所示"), run("为现场照片。"))
        self._assert_paragraph_untouched(body, "如下图所示为现场照片。\n", "图片")

    def test_existing_revision_exit_3(self):
        body = '<w:p><w:ins w:id="1" w:author="甲" w:date="2026-01-01T00:00:00Z">%s</w:ins></w:p>' % run("已有修订。")
        code, out, _, err, _ = self.revise(body, "改后的文字。\n")
        self.assertEqual(code, 3)
        self.assertIn("修订", err)
        self.assertFalse(out.exists())
        self.assertFalse(list(self.tmp.glob("*-修订*.docx")))


class PackageTest(RevisionTestCase):
    def test_namespaces_preserved(self):
        root_attrs = (DEFAULT_ROOT
                      + ' xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"'
                      ' xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml"'
                      ' xmlns:wp14="http://schemas.microsoft.com/office/word/2010/wordprocessingDrawing"'
                      ' xmlns:w15="http://schemas.microsoft.com/office/word/2012/wordml"'
                      ' xmlns:wpc="http://schemas.microsoft.com/office/word/2010/wordprocessingCanvas"'
                      ' mc:Ignorable="w14 w15 wp14"')
        code, out, _, err, _ = self.revise(para("原来的文字。"), "修改后的文字。\n", root_attrs=root_attrs)
        self.assertEqual(code, 0, err)
        data = read_document(out)
        text = data.decode("utf-8")
        self.assertTrue(text.startswith('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'))
        root_tag = re.search(r"<w:document[^>]*>", text).group(0)
        for prefix in ("w", "r", "mc", "w14", "wp14", "w15", "wpc"):
            self.assertIn("xmlns:%s=" % prefix, root_tag)
        self.assertIn('mc:Ignorable="w14 w15 wp14"', root_tag)
        ET.fromstring(data)  # 能被重新解析

    def test_other_parts_byte_identical_and_original_unchanged(self):
        original = make_docx(self.tmp / "原稿.docx", para("原来的文字。"))
        before = original.read_bytes()
        rev = self.write_text("改稿.txt", "修改后的文字。\n")
        code, _, err = self.run_main(str(original), str(rev), "--date", FIXED_DATE)
        self.assertEqual(code, 0, err)
        self.assertEqual(original.read_bytes(), before)
        out = self.tmp / "原稿-修订.docx"
        self.assertTrue(out.exists())
        with zipfile.ZipFile(str(original)) as a, zipfile.ZipFile(str(out)) as b:
            self.assertEqual(b.infolist()[0].filename, "[Content_Types].xml")
            self.assertEqual([i.filename for i in a.infolist()], [i.filename for i in b.infolist()])
            for info in a.infolist():
                if info.filename != "word/document.xml":
                    self.assertEqual(a.read(info), b.read(info.filename), info.filename)
            self.assertEqual(b.getinfo("word/document.xml").compress_type, zipfile.ZIP_DEFLATED)
        # 再运行一次，不覆盖已有的修订稿
        code, _, err = self.run_main(str(original), str(rev), "--date", FIXED_DATE)
        self.assertEqual(code, 0, err)
        self.assertTrue((self.tmp / "原稿-修订-v2.docx").exists())

    def test_ids_author_and_date(self):
        body = '<w:p><w:bookmarkStart w:id="40" w:name="a"/>%s<w:bookmarkEnd w:id="40"/></w:p>' % run("甲乙丙丁。")
        body += para("第二段要删除，与其他段落毫不相干。")
        code, out, _, err, _ = self.revise(body, "甲乙戊丁。\n新增一段。\n")
        self.assertEqual(code, 0, err)
        root = self.root_of(out)
        revs = [el for el in root.iter() if el.tag in (W + "ins", W + "del")]
        ids = [int(el.get(W + "id")) for el in revs]
        self.assertTrue(revs)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertGreater(min(ids), 40)
        for el in revs:
            self.assertEqual(el.get(W + "author"), "改稿助手")
            self.assertEqual(el.get(W + "date"), FIXED_DATE)
        self.assertNotIn(b"rsid", read_document(out))

    def test_date_none(self):
        code, out, _, err, _ = self.revise(para("原来的文字。"), "修改后的文字。\n", "--date", "none")
        self.assertEqual(code, 0, err)
        revs = [el for el in self.root_of(out).iter() if el.tag in (W + "ins", W + "del")]
        self.assertTrue(revs)
        for el in revs:
            self.assertIsNone(el.get(W + "date"))

    def test_deterministic(self):
        original = make_docx(self.tmp / "原稿.docx", para("今年完成3所学校改造。") + para("第二段。"))
        rev = self.write_text("改稿.txt", "今年完成4所学校改造工作。\n新增段落。\n第二段。\n")
        a, b = self.tmp / "a.docx", self.tmp / "b.docx"
        for out in (a, b):
            code, _, err = self.run_main(str(original), str(rev), "-o", str(out), "--date", FIXED_DATE)
            self.assertEqual(code, 0, err)
        self.assertEqual(a.read_bytes(), b.read_bytes())


class FactGuardTest(RevisionTestCase):
    BODY = para("今年安排校舍维修经费150万元，于2026年10月16日前完成。")

    def test_fact_change_reported(self):
        revised = "今年安排校舍维修经费180万元，于2026年10月20日前完成。\n"
        code, _, stdout, err, _ = self.revise(self.BODY, revised, "--json")
        self.assertEqual(code, 0, err)
        report = json.loads(stdout)
        self.assertEqual(len(report["fact_changes"]), 1)
        item = report["fact_changes"][0]
        self.assertIn("150万元", item["missing"])
        self.assertIn("180万元", item["added"])
        self.assertLessEqual(len(item["original_excerpt"]), 30)
        code, _, stdout, _, _ = self.revise(self.BODY, revised)
        self.assertIn("疑似改动事实", stdout)
        self.assertIn("150万元", stdout)
        code, out, _, _, _ = self.revise(self.BODY, revised, "--strict")
        self.assertEqual(code, 1)
        self.assertTrue(out.exists())

    def test_wording_only(self):
        revised = "今年共安排校舍维修经费150万元，务必于2026年10月16日前全部完成。\n"
        code, _, stdout, err, _ = self.revise(self.BODY, revised, "--json", "--strict")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(stdout)["fact_changes"], [])

    def test_no_fact_check(self):
        code, _, stdout, err, _ = self.revise(self.BODY, "今年安排经费180万元。\n", "--json", "--strict",
                                              "--no-fact-check")
        self.assertEqual(code, 0, err)
        self.assertFalse(json.loads(stdout)["fact_check"])

    def test_report_file(self):
        report = self.tmp / "报告.md"
        code, _, _, err, _ = self.revise(self.BODY, "今年安排经费180万元。\n", "--report", str(report))
        self.assertEqual(code, 0, err)
        self.assertIn("# 修订稿生成报告", report.read_text(encoding="utf-8"))


class InputErrorTest(RevisionTestCase):
    def test_missing_file(self):
        rev = self.write_text("改稿.txt", "文字。\n")
        code, _, err = self.run_main(str(self.tmp / "不存在.docx"), str(rev))
        self.assertEqual(code, 2)
        self.assertIn("不存在", err)

    def test_not_docx(self):
        fake = self.write_text("假的.docx", "这不是压缩包")
        rev = self.write_text("改稿.txt", "文字。\n")
        code, _, _ = self.run_main(str(fake), str(rev))
        self.assertEqual(code, 2)
        code, _, _ = self.run_main(str(rev), str(rev))
        self.assertEqual(code, 2)

    def test_empty_revised(self):
        original = make_docx(self.tmp / "原稿.docx", para("文字。"))
        rev = self.write_text("改稿.txt", "\n\n【起草说明】\n说明。\n")
        code, _, _ = self.run_main(str(original), str(rev))
        self.assertEqual(code, 2)
        self.assertFalse((self.tmp / "原稿-修订.docx").exists())

    def test_bad_date(self):
        original = make_docx(self.tmp / "原稿.docx", para("文字。"))
        rev = self.write_text("改稿.txt", "文字有改。\n")
        code, _, _ = self.run_main(str(original), str(rev), "--date", "昨天")
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()