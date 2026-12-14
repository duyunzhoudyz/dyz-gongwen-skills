# -*- coding: utf-8 -*-
"""revise_docx.py 1.2.0 新增功能的单元测试：表格整行增删修订、与已有修订共存（--keep-existing）、
只拒绝本次修订的回放自检、新统计字段。

运行：python -m unittest tests.revise.test_revise_docx_v12
"""
from __future__ import annotations

import json
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from tests.revise.test_revise_docx import (FIXED_DATE, W, RevisionTestCase, make_docx, para, read_document, run,
                                           table)
from tests.revise.test_revise_docx import rd

W_TRPR_INS = W + "trPr/" + W + "ins"
W_TRPR_DEL = W + "trPr/" + W + "del"
INTRO = para("附表如下。")
ROWS = [["项目", "金额"], ["外墙维修", "35万元"], ["屋面防水", "20万元"], ["电路改造", "28万元"]]


def styled_table(rows) -> str:
    """单元格带 tcPr、段落带 pPr、行带 trPr 的表格，便于核对新增行沿用属性。"""
    body = ""
    for row in rows:
        cells = "".join('<w:tc><w:tcPr><w:tcW w:w="3000" w:type="dxa"/></w:tcPr>'
                        '<w:p><w:pPr><w:jc w:val="center"/></w:pPr>%s</w:p></w:tc>' % run(c, bold=True) for c in row)
        body += '<w:tr><w:trPr><w:trHeight w:val="567"/></w:trPr>%s</w:tr>' % cells
    return '<w:tbl><w:tblPr><w:tblW w:w="0" w:type="auto"/></w:tblPr>%s</w:tbl>' % body


def table_rows(root: ET.Element):
    return list(root.find(W + "body").find(W + "tbl").findall(W + "tr"))


class TableRowTest(RevisionTestCase):
    REVISED = "附表如下。\n项目\t金额\n外墙维修\t36万元\n电路改造\t28万元\n围墙加固\t15万元\n"

    def test_insert_delete_and_cell_edit(self):
        code, out, stdout, err, _ = self.revise(INTRO + styled_table(ROWS), self.REVISED, "--json")
        self.assertEqual(code, 0, err)
        report = json.loads(stdout)
        summary = report["summary"]
        self.assertEqual(report["not_written"], [])
        self.assertEqual(summary["rows_inserted"], 1)
        self.assertEqual(summary["rows_deleted"], 1)
        self.assertEqual(summary["existing_revisions_kept"], 0)
        self.assertFalse(report["keep_existing"])
        root = self.root_of(out)
        rows = table_rows(root)
        self.assertEqual(len(rows), 5)
        # 删除行：trPr/w:del，文字全部是 w:delText
        deleted = [r for r in rows if r.find(W_TRPR_DEL) is not None]
        self.assertEqual(len(deleted), 1)
        self.assertEqual(self.texts(deleted[0], "delText"), "屋面防水20万元")
        self.assertEqual(self.texts(deleted[0], "t"), "")
        # 新增行：trPr/w:ins，在最后，各格文字包在 w:ins 中，沿用相邻行的行高、单元格宽度、段落居中、加粗
        inserted = [r for r in rows if r.find(W_TRPR_INS) is not None]
        self.assertEqual(inserted, [rows[-1]])
        new = inserted[0]
        self.assertIsNotNone(new.find(W + "trPr/" + W + "trHeight"))
        for tc in new.findall(W + "tc"):
            self.assertIsNotNone(tc.find(W + "tcPr/" + W + "tcW"))
            p = tc.find(W + "p")
            self.assertIsNotNone(p.find(W + "pPr/" + W + "jc"))
            self.assertIsNotNone(p.find(W + "ins/" + W + "r/" + W + "rPr/" + W + "b"))
        self.assertEqual(self.texts(new, "t"), "围墙加固15万元")
        # 保留行的单元格差异照常按字写
        self.assertTrue(list(rows[1].iter(W + "ins")))
        self.assertEqual(rd.replay_lines(root, "accept"), self.REVISED.split("\n")[:-1])
        self.assertEqual(rd.replay_lines(root, "reject"),
                         ["附表如下。"] + ["\t".join(r) for r in ROWS])
        # 修订元素数：单元格 1 删 1 增、删除行 1 个 trPr + 2 个 w:del、新增行 1 个 trPr + 2 个 w:ins
        self.assertEqual(summary["revision_elements"], 8)
        ids = [el.get(W + "id") for el in root.iter() if el.tag in (W + "ins", W + "del")]
        self.assertEqual(len(ids), len(set(ids)))

    def test_insert_first_row_and_markdown_report(self):
        body = INTRO + table([["外墙维修", "35万元"]])
        code, out, stdout, err, _ = self.revise(body, "附表如下。\n项目\t金额\n外墙维修\t35万元\n")
        self.assertEqual(code, 0, err)
        rows = table_rows(self.root_of(out))
        self.assertIsNotNone(rows[0].find(W_TRPR_INS))
        self.assertIsNone(rows[1].find(W_TRPR_INS))
        self.assertIn("整行新增 1 行，整行删除 0 行", stdout)

    def test_inserted_row_column_mismatch_drops_table(self):
        body = INTRO + table([["项目", "金额"], ["外墙维修", "35万元"]])
        original = make_docx(self.tmp / "原稿.docx", body)
        before = ET.tostring(rd.parse_xml(read_document(original)).find(W + "body").find(W + "tbl"))
        code, out, stdout, err, _ = self.revise(body, "附表如下。\n项目\t金额\n外墙维修\t35万元\n电路\t改造\t28万元\n",
                                                "--json")
        self.assertEqual(code, 0, err)
        reasons = [item["reason"] for item in json.loads(stdout)["not_written"]]
        self.assertIn(rd.REASON_COLS, reasons)
        self.assertEqual(ET.tostring(self.root_of(out).find(W + "body").find(W + "tbl")), before)

    def test_locked_row_delete_not_written(self):
        link = ('<w:tr><w:tc><w:p><w:hyperlink r:id="rId9">%s</w:hyperlink></w:p></w:tc>'
                '<w:tc><w:p>%s</w:p></w:tc></w:tr>' % (run("网站链接"), run("备注")))
        body = INTRO + table([["项目", "金额"], ["外墙维修", "35万元"]]).replace("</w:tbl>", link + "</w:tbl>")
        code, out, stdout, err, _ = self.revise(body, "附表如下。\n项目\t金额\n外墙维修\t36万元\n", "--json")
        self.assertEqual(code, 0, err)
        report = json.loads(stdout)
        self.assertEqual([i["reason"] for i in report["not_written"]], ["含超链接"])
        self.assertEqual(report["summary"]["rows_deleted"], 0)
        root = self.root_of(out)
        self.assertEqual(rd.replay_lines(root, "accept")[-1], "网站链接\t备注")
        self.assertEqual(rd.replay_lines(root, "accept")[-2], "外墙维修\t36万元")

    def test_rows_sharing_words_are_not_paired(self):
        # 各行有相同的部门名称、百分号：删一行、增一行不应被误配成改一行
        rows = [["学段", "学校数", "比例", "牵头单位"], ["高中", "7", "50%", "区教育局安全科"],
                ["幼儿园", "10", "30%", "区教育局学前科"]]
        revised = "学段\t学校数\t比例\t牵头单位\n高中\t7\t40%\t区教育局安全科\n中职\t3\t50%\t区教育局职成科\n"
        code, out, stdout, err, _ = self.revise(table(rows), revised, "--json")
        self.assertEqual(code, 0, err)
        summary = json.loads(stdout)["summary"]
        self.assertEqual((summary["rows_inserted"], summary["rows_deleted"], summary["paragraphs_modified"]), (1, 1, 1))
        self.assertEqual(rd.replay_lines(self.root_of(out), "accept"), revised.split("\n")[:-1])

    def test_identical_headers_across_tables(self):
        # 两个表格表头相同、改稿在第一个表格前新增段落和行时，对齐可能串表：整表不写，但不能自检失败
        body = (table([["项目", "金额"], ["外墙维修", "35万元"]]) + para("中间说明文字。")
                + table([["项目", "金额"], ["屋面防水", "20万元"]]))
        revised = "项目\t金额\n新增一行\t1万元\n另起一段新的说明。\n项目\t金额\n屋面防水\t20万元\n"
        code, out, _, err, _ = self.revise(body, revised, "--json")
        self.assertEqual(code, 0, err)


def chain(case: RevisionTestCase, body: str, first: str, second: str, *extra: str):
    """甲先改出修订稿，乙再以它为原稿加 --keep-existing 改。返回（甲稿，乙稿，乙的报告）。"""
    original = make_docx(case.tmp / "原稿.docx", body)
    rev1 = case.write_text("甲改稿.txt", first)
    doc1 = case.tmp / "甲修订.docx"
    code, _, err = case.run_main(str(original), str(rev1), "-o", str(doc1), "--author", "甲", "--date", FIXED_DATE)
    case.assertEqual(code, 0, err)
    rev2 = case.write_text("乙改稿.txt", second)
    doc2 = case.tmp / "乙修订.docx"
    code, stdout, err = case.run_main(str(doc1), str(rev2), "-o", str(doc2), "--author", "乙",
                                      "--date", "2026-12-02T09:00:00Z", "--keep-existing", "--json", *extra)
    case.assertEqual(code, 0, err)
    return doc1, doc2, json.loads(stdout)


class KeepExistingTest(RevisionTestCase):
    BODY = para("第一段由甲修改过。") + para("第二段保持原样。") + para("第三段也保持原样。")
    FIRST = "第一段由甲认真修改过。\n第二段保持原样。\n第三段也保持原样。\n"

    def test_two_authors(self):
        second = "第一段由甲认真修改过了。\n第二段务必保持原样。\n第三段也保持原样。\n"
        doc1, doc2, report = chain(self, self.BODY, self.FIRST, second)
        self.assertTrue(report["keep_existing"])
        root1, root2 = self.root_of(doc1), self.root_of(doc2)
        kept = [el for el in root1.iter() if el.tag in (W + "ins", W + "del")]
        self.assertEqual(report["summary"]["existing_revisions_kept"], len(kept))
        self.assertEqual(report["not_written"],
                         [{"location": "原稿第1段", "reason": "该段已有他人修订，未叠加", "excerpt": "第一段由甲认真修改过。"}])
        # 甲的修订原样保留，第一段没有乙的修订；第二段只有乙的修订
        paragraphs = root2.find(W + "body").findall(W + "p")
        self.assertEqual({el.get(W + "author") for el in paragraphs[0].iter() if el.tag in (W + "ins", W + "del")},
                         {"甲"})
        self.assertEqual({el.get(W + "author") for el in paragraphs[1].iter() if el.tag in (W + "ins", W + "del")},
                         {"乙"})
        self.assertEqual(rd.existing_revisions(root1, frozenset()),
                         rd.existing_revisions(root2, frozenset(el.get(W + "id") for el in root2.iter()
                                                                if el.get(W + "author") == "乙")))
        # 新编号大于原有编号，不重复
        old_ids = {int(el.get(W + "id")) for el in kept}
        new_ids = [int(el.get(W + "id")) for el in root2.iter()
                   if el.tag in (W + "ins", W + "del") and el.get(W + "author") == "乙"]
        self.assertEqual(report["summary"]["revision_elements"], len(new_ids))
        self.assertGreater(min(new_ids), max(old_ids))
        self.assertEqual(len(new_ids), len(set(new_ids)))
        # 全部接受：第一段按甲接受后的文字（乙的改动未叠加），其余按乙；全部拒绝：原稿
        self.assertEqual(rd.replay_lines(root2, "accept"),
                         ["第一段由甲认真修改过。", "第二段务必保持原样。", "第三段也保持原样。"])
        self.assertEqual(rd.replay_lines(root2, "reject"), ["第一段由甲修改过。", "第二段保持原样。", "第三段也保持原样。"])
        # 只拒绝乙的修订 = 甲的修订稿
        mine = frozenset(el.get(W + "id") for el in root2.iter() if el.get(W + "author") == "乙")
        self.assertEqual(rd.revision_signature(root2, mine), rd.revision_signature(root1, frozenset()))

    def test_unchanged_paragraph_with_existing_revision_is_not_reported(self):
        _, doc2, report = chain(self, self.BODY, self.FIRST, "第一段由甲认真修改过。\n第二段保持原样。\n第三段保持原样。\n")
        self.assertEqual(report["not_written"], [])
        self.assertEqual(report["summary"]["paragraphs_modified"], 1)

    def test_merged_paragraphs_count_as_one(self):
        body = para("本次检查覆盖全区所有中小学，") + para("重点检查校舍、消防和食品安全。") + para("请认真落实。")
        first = "本次检查覆盖全区所有中小学，重点检查校舍、消防和食品安全。\n请认真落实。\n"
        second = "本次检查覆盖全区所有中小学，重点检查校舍、消防和食品安全。\n请务必认真落实。\n"
        doc1, doc2, report = chain(self, body, first, second)
        self.assertEqual(report["not_written"], [])
        root2 = self.root_of(doc2)
        self.assertEqual(rd.replay_lines(root2, "accept"), second.split())
        # 新段落不会插进甲合并的两段中间
        third = "开头新增一段说明文字。\n" + first
        rev3 = self.write_text("丙改稿.txt", third)
        doc3 = self.tmp / "丙修订.docx"
        code, _, err = self.run_main(str(doc1), str(rev3), "-o", str(doc3), "--author", "丙", "--keep-existing")
        self.assertEqual(code, 0, err)
        root3 = self.root_of(doc3)
        self.assertEqual(rd.replay_lines(root3, "accept"), third.split())
        paragraphs = root3.find(W + "body").findall(W + "p")
        self.assertTrue(rd.para_mark(paragraphs[0], W + "ins"))

    def test_move_paragraphs_are_existing(self):
        attrs = 'w:author="甲" w:date="2026-01-01T00:00:00Z"'
        body = ('<w:p><w:moveFrom w:id="11" %s>%s</w:moveFrom></w:p>' % (attrs, run("挪走的一段文字。"))
                + para("中间段落保持。")
                + '<w:p><w:moveTo w:id="12" %s>%s</w:moveTo></w:p>' % (attrs, run("挪走的一段文字。"))
                + para("最后一段。"))
        code, out, stdout, err, _ = self.revise(body, "中间段落务必保持。\n挪走的一段文字有改动。\n最后一段。\n",
                                                "--keep-existing", "--json")
        self.assertEqual(code, 0, err)
        report = json.loads(stdout)
        self.assertEqual(report["summary"]["existing_revisions_kept"], 2)
        self.assertEqual([i["reason"] for i in report["not_written"]], [rd.REASON_EXISTING])
        root = self.root_of(out)
        self.assertEqual(len(list(root.iter(W + "moveFrom"))), 1)
        self.assertEqual(len(list(root.iter(W + "moveTo"))), 1)
        self.assertEqual(rd.replay_lines(root, "accept"), ["中间段落务必保持。", "挪走的一段文字。", "最后一段。"])
        # 不加 --keep-existing 仍是退出码 3
        code, _, _, err, _ = self.revise(body, "中间段落务必保持。\n")
        self.assertEqual(code, 3)
        self.assertIn("--keep-existing", err)

    def test_table_rows_with_existing_revisions(self):
        body = INTRO + table(ROWS)
        first = "附表如下。\n项目\t金额\n外墙维修\t36万元\n屋面防水\t20万元\n电路改造\t28万元\n围墙加固\t15万元\n"
        second = "附表如下。\n项目\t金额\n外墙维修\t37万元\n屋面防水\t22万元\n围墙加固\t16万元\n"
        _, doc2, report = chain(self, body, first, second)
        reasons = sorted(item["reason"] for item in report["not_written"])
        self.assertEqual(reasons, [rd.REASON_EXISTING_ROW, rd.REASON_EXISTING_ROW])
        self.assertEqual(report["summary"]["rows_deleted"], 1)  # 电路改造行没有原有修订，可以整行删除
        root = self.root_of(doc2)
        self.assertEqual(rd.replay_lines(root, "accept"),
                         ["附表如下。", "项目\t金额", "外墙维修\t36万元", "屋面防水\t22万元", "围墙加固\t15万元"])
        self.assertEqual(rd.replay_lines(root, "reject"), ["附表如下。"] + ["\t".join(r) for r in ROWS])

    def test_both_features_with_comments(self):
        body = INTRO + table(ROWS) + para("今年安排经费150万元。")
        first = "附表如下。\n项目\t金额\n外墙维修\t35万元\n电路改造\t28万元\n今年安排经费150万元。\n"
        second = ("附表如下，请核对。\n项目\t金额\n外墙维修\t35万元\n电路改造\t30万元\n围墙加固\t15万元\n"
                  "今年安排经费180万元。\n")
        _, doc2, report = chain(self, body, first, second, "--comment-facts")
        self.assertEqual(report["summary"]["rows_inserted"], 1)
        self.assertGreater(report["summary"]["fact_comments"], 0)
        self.assertEqual(rd.replay_lines(self.root_of(doc2), "accept"), second.split("\n")[:-1])

    def test_ids_above_other_parts(self):
        original = make_docx(self.tmp / "原稿.docx", para("原来的文字。"))
        with zipfile.ZipFile(str(original), "a") as zf:
            zf.writestr("word/header1.xml", '<w:hdr xmlns:w="%s"><w:p><w:bookmarkStart w:id="500" w:name="x"/>'
                        '</w:p></w:hdr>' % W[1:-1])
        rev = self.write_text("改稿.txt", "修改后的文字。\n")
        out = self.tmp / "输出.docx"
        code, _, err = self.run_main(str(original), str(rev), "-o", str(out), "--date", FIXED_DATE)
        self.assertEqual(code, 0, err)
        ids = [int(el.get(W + "id")) for el in self.root_of(out).iter() if el.tag in (W + "ins", W + "del")]
        self.assertTrue(ids)
        self.assertGreater(min(ids), 500)

    def test_self_check_catches_changed_existing_revision(self):
        doc1, doc2, _ = chain(self, self.BODY, self.FIRST, "第一段由甲认真修改过。\n第二段务必保持原样。\n第三段也保持原样。\n")
        original = self.root_of(doc1)
        data = read_document(doc2)
        root2 = rd.parse_xml(data)
        mine = frozenset(el.get(W + "id") for el in root2.iter() if el.get(W + "author") == "乙")
        accept = rd.replay_lines(root2, "accept")
        reject = rd.replay_lines(original, "reject")
        rd.self_check(data, accept, reject, original, mine)  # 原样通过
        tampered = data.replace("甲".encode("utf-8"), "丁".encode("utf-8"), 1)
        with self.assertRaises(rd.SelfCheckError):
            rd.self_check(tampered, accept, reject, original, mine)
        # 把乙的一处修订当成原有修订：只拒绝本次修订后与原稿不一致
        with self.assertRaises(rd.SelfCheckError):
            rd.self_check(data, accept, reject, original, frozenset(sorted(mine)[1:]))

    def test_markdown_report_mentions_existing(self):
        original = make_docx(self.tmp / "原稿.docx", self.BODY)
        rev1 = self.write_text("甲改稿.txt", self.FIRST)
        doc1 = self.tmp / "甲修订.docx"
        self.assertEqual(self.run_main(str(original), str(rev1), "-o", str(doc1), "--author", "甲")[0], 0)
        rev2 = self.write_text("乙改稿.txt", "第一段由甲认真修改过。\n第二段务必保持原样。\n第三段也保持原样。\n")
        code, stdout, err = self.run_main(str(doc1), str(rev2), "-o", str(self.tmp / "乙.docx"), "--keep-existing")
        self.assertEqual(code, 0, err)
        self.assertIn("原有修订 1 个，已原样保留", stdout)


if __name__ == "__main__":
    import unittest
    unittest.main()
