# -*- coding: utf-8 -*-
"""revise_docx.py 1.2.0：格式修订（w:rPrChange、w:pPrChange、w:trPrChange、w:tblPrChange、w:sectPrChange 等）
算作“已有修订”的单元测试。

运行：python -m unittest tests.revise.test_revise_docx_v12_format
"""
from __future__ import annotations

import json
import re
import zipfile
from unittest import mock

from tests.revise.test_revise_docx import (FIXED_DATE, W, RevisionTestCase, canon, make_docx, para, read_document,
                                           run, table)
from tests.revise.test_revise_docx import rd

ATTRS = 'w:author="张三" w:date="2026-01-01T00:00:00Z"'
RPR_CHANGE_RUN = ('<w:r><w:rPr><w:b/><w:rPrChange w:id="1" %s><w:rPr/></w:rPrChange></w:rPr>'
                  '<w:t xml:space="preserve">第一段文字带张三的格式修订。</w:t></w:r>' % ATTRS)
LISI_INS = '<w:ins w:id="2" w:author="李四" w:date="2026-01-02T00:00:00Z">%s</w:ins>' % run("李四加的一句。")
ROWS = [["项目", "金额"], ["外墙维修", "35万元"], ["屋面防水", "20万元"]]


def mine_ids(root, author: str = rd.DEFAULT_AUTHOR) -> frozenset:
    return frozenset(el.get(W + "id") for el in root.iter() if el.get(W + "author") == author)


class FormatRevisionTest(RevisionTestCase):
    BODY = ("<w:p>%s</w:p>" % RPR_CHANGE_RUN + "<w:p>%s</w:p>" % LISI_INS + para("第三段保持原样。"))
    REVISED = "第一段文字带张三的格式修订了。\n李四加的一句。\n第三段务必保持原样。\n"

    def test_rpr_change_without_flag_exit_3(self):
        body = "<w:p>%s</w:p>" % RPR_CHANGE_RUN + para("第二段。")
        code, out, _, err, _ = self.revise(body, "第一段文字带张三的格式修订了。\n第二段。\n")
        self.assertEqual(code, 3)
        self.assertIn("--keep-existing", err)
        self.assertFalse(out.exists())

    def test_rpr_change_kept_with_flag(self):
        code, out, stdout, err, original = self.revise(self.BODY, self.REVISED, "--keep-existing", "--json")
        self.assertEqual(code, 0, err)
        report = json.loads(stdout)
        self.assertEqual(report["summary"]["existing_revisions_kept"], 2)  # 张三的 rPrChange + 李四的 ins
        self.assertEqual(report["not_written"], [{"location": "原稿第1段", "reason": rd.REASON_EXISTING,
                                                  "excerpt": "第一段文字带张三的格式修订。"}])
        before = rd.parse_xml(read_document(original))
        root = self.root_of(out)
        changes = list(root.iter(W + "rPrChange"))
        self.assertEqual(len(changes), 1)
        self.assertEqual((changes[0].get(W + "id"), changes[0].get(W + "author")), ("1", "张三"))
        # 第一段原样不动，第三段照常写新修订
        paragraphs = root.find(W + "body").findall(W + "p")
        self.assertEqual(canon(paragraphs[0]), canon(before.find(W + "body").findall(W + "p")[0]))
        self.assertTrue(list(paragraphs[2].iter(W + "ins")))
        self.assertEqual(rd.existing_revisions(before, frozenset()), rd.existing_revisions(root, mine_ids(root)))
        self.assertIn("原有修订 2 个", self.run_main(str(original), str(self.tmp / "改稿.txt"), "-o",
                                                   str(self.tmp / "再一次.docx"), "--keep-existing")[1])

    def test_ppr_change_paragraph_locked(self):
        changed = ('<w:p><w:pPr><w:jc w:val="center"/><w:pPrChange w:id="5" %s><w:pPr><w:jc w:val="both"/></w:pPr>'
                   '</w:pPrChange></w:pPr>%s</w:p>' % (ATTRS, run("标题段落改过居中。")))
        body = changed + para("正文保持原样。")
        code, _, _, _, _ = self.revise(body, "标题段落改过居中了。\n正文保持原样。\n")
        self.assertEqual(code, 3)
        # 改第一段、并在第一段后新增一段（新段落沿用第一段的段落属性，但不能复制 pPrChange）
        revised = "标题段落改过居中了。\n新增的一段说明。\n正文保持原样。\n"
        code, out, stdout, err, original = self.revise(body, revised, "--keep-existing", "--json")
        self.assertEqual(code, 0, err)
        report = json.loads(stdout)
        self.assertEqual([i["reason"] for i in report["not_written"]], [rd.REASON_EXISTING])
        self.assertEqual(report["summary"]["existing_revisions_kept"], 1)
        self.assertEqual(report["summary"]["paragraphs_inserted"], 1)
        root = self.root_of(out)
        self.assertEqual(len(list(root.iter(W + "pPrChange"))), 1)
        paragraphs = root.find(W + "body").findall(W + "p")
        self.assertTrue(rd.para_mark(paragraphs[1], W + "ins"))
        self.assertIsNotNone(paragraphs[1].find(W + "pPr/" + W + "jc"))
        self.assertEqual(rd.replay_lines(root, "accept"), ["标题段落改过居中。", "新增的一段说明。", "正文保持原样。"])

    def test_tr_pr_change_row_locked(self):
        changed = ('<w:tr><w:trPr><w:trHeight w:val="567"/><w:trPrChange w:id="7" %s><w:trPr/></w:trPrChange>'
                   '</w:trPr>' % ATTRS)
        tbl = table(ROWS)
        index = tbl.index("<w:tr>", tbl.index("<w:tr>") + 1)  # 第 2 行（外墙维修）
        body = para("附表如下。") + tbl[:index] + changed + tbl[index + len("<w:tr>"):]
        code, _, _, _, _ = self.revise(body, "附表如下。\n项目\t金额\n外墙维修\t36万元\n屋面防水\t20万元\n")
        self.assertEqual(code, 3)
        revised = "附表如下。\n项目\t金额\n外墙维修\t36万元\n新增一行\t5万元\n屋面防水\t22万元\n"
        code, out, stdout, err, original = self.revise(body, revised, "--keep-existing", "--json")
        self.assertEqual(code, 0, err)
        report = json.loads(stdout)
        self.assertEqual([i["reason"] for i in report["not_written"]], [rd.REASON_EXISTING_ROW])
        self.assertEqual(report["summary"]["existing_revisions_kept"], 1)
        self.assertEqual(report["summary"]["rows_inserted"], 1)
        root = self.root_of(out)
        rows = root.find(W + "body").find(W + "tbl").findall(W + "tr")
        self.assertEqual(len(list(root.iter(W + "trPrChange"))), 1)
        self.assertIsNotNone(rows[1].find(W + "trPr/" + W + "trPrChange"))
        self.assertFalse(list(rows[1].iter(W + "ins")))  # 锁定行不叠加新修订
        new = rows[2]  # 新增行沿用第 2 行的行高，但不复制 trPrChange
        self.assertIsNotNone(new.find(W + "trPr/" + W + "ins"))
        self.assertIsNotNone(new.find(W + "trPr/" + W + "trHeight"))
        self.assertIsNone(new.find(W + "trPr/" + W + "trPrChange"))
        self.assertEqual(rd.replay_lines(root, "accept"),
                         ["附表如下。", "项目\t金额", "外墙维修\t35万元", "新增一行\t5万元", "屋面防水\t22万元"])

    def test_tc_pr_change_and_cell_ins_lock_row(self):
        cell = ('<w:tc><w:tcPr><w:tcW w:w="3000" w:type="dxa"/><w:cellIns w:id="8" %s/></w:tcPr><w:p>%s</w:p></w:tc>'
                % (ATTRS, run("备注")))
        body = table([["项目", "金额"], ["外墙维修", "35万元"]]).replace("</w:tr></w:tbl>", cell + "</w:tr></w:tbl>")
        code, out, stdout, err, _ = self.revise(body, "项目\t金额\n外墙维修\t36万元\t备注\n", "--keep-existing", "--json")
        self.assertEqual(code, 0, err)
        report = json.loads(stdout)
        self.assertEqual([i["reason"] for i in report["not_written"]], [rd.REASON_EXISTING_ROW])
        self.assertEqual(len(list(self.root_of(out).iter(W + "cellIns"))), 1)

    def test_tbl_pr_change_drops_table(self):
        tbl = table(ROWS).replace("<w:tbl>", '<w:tbl><w:tblPr><w:tblW w:w="0" w:type="auto"/>'
                                  '<w:tblPrChange w:id="9" %s><w:tblPr/></w:tblPrChange></w:tblPr>' % ATTRS)
        body = para("附表如下。") + tbl + para("表后说明。")
        original = make_docx(self.tmp / "原稿.docx", body)
        before = canon(rd.parse_xml(read_document(original)).find(W + "body").find(W + "tbl"))
        revised = "附表如下，请核对。\n项目\t金额\n外墙维修\t36万元\n屋面防水\t20万元\n电路改造\t8万元\n表后说明。\n"
        code, out, stdout, err, _ = self.revise(body, revised, "--keep-existing", "--json")
        self.assertEqual(code, 0, err)
        report = json.loads(stdout)
        self.assertEqual([i["reason"] for i in report["not_written"]], [rd.REASON_EXISTING_TABLE])
        root = self.root_of(out)
        self.assertEqual(canon(root.find(W + "body").find(W + "tbl")), before)
        self.assertEqual(rd.replay_lines(root, "accept")[0], "附表如下，请核对。")  # 表外段落照常写

    def test_body_sect_pr_change_kept(self):
        original = make_docx(self.tmp / "原稿.docx", para("原来的文字。"))
        sect = ('<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:sectPrChange w:id="10" %s><w:sectPr/>'
                '</w:sectPrChange></w:sectPr>' % ATTRS)
        replace_document(original, lambda xml: xml.replace("<w:sectPr/>", sect))
        rev = self.write_text("改稿.txt", "修改后的文字。\n")
        out = self.tmp / "输出.docx"
        code, _, _ = self.run_main(str(original), str(rev), "-o", str(out), "--date", FIXED_DATE)
        self.assertEqual(code, 3)
        code, stdout, err = self.run_main(str(original), str(rev), "-o", str(out), "--date", FIXED_DATE,
                                          "--keep-existing", "--json")
        self.assertEqual(code, 0, err)
        report = json.loads(stdout)
        self.assertEqual(report["not_written"], [])
        self.assertEqual(report["summary"]["existing_revisions_kept"], 1)
        root = self.root_of(out)
        self.assertEqual(len(list(root.iter(W + "sectPrChange"))), 1)
        self.assertEqual(rd.replay_lines(root, "accept"), ["修改后的文字。"])

    def test_self_check_catches_lost_format_revision(self):
        code, out, _, err, original = self.revise(self.BODY, self.REVISED, "--keep-existing")
        self.assertEqual(code, 0, err)
        before = rd.parse_xml(read_document(original))
        data = read_document(out)
        root = rd.parse_xml(data)
        mine = mine_ids(root)
        accept = rd.replay_lines(root, "accept")
        reject = rd.replay_lines(before, "reject")
        rd.self_check(data, accept, reject, before, mine)  # 原样通过
        # 构造：去掉张三的 rPrChange（文字不变，回放三项都不受影响），自检应报原有修订没有原样保留
        tampered, n = re.subn(rb"<w:rPrChange\b.*?</w:rPrChange>", b"", data, flags=re.S)
        self.assertEqual(n, 1)
        with self.assertRaises(rd.SelfCheckError):
            rd.self_check(tampered, accept, reject, before, mine)

    def test_old_lock_rule_is_caught_by_self_check(self):
        # 模拟 1.2.0 修复前的锁定口径（只认 ins/del/moveFrom/moveTo）：第一段不锁定、改字时重建 run 丢掉 rPrChange，
        # 自检必须拦下，退出码 4，不留输出文件
        def old_has_revision(element):
            return any(el.tag in rd.REVISION_TAGS for el in element.iter())

        with mock.patch.object(rd, "has_revision", old_has_revision):
            code, out, _, err, _ = self.revise(self.BODY, self.REVISED, "--keep-existing")
        self.assertEqual(code, 4, err)
        self.assertIn("原有修订没有原样保留", err)
        self.assertFalse(out.exists())


def replace_document(path, edit) -> None:
    """改写 docx 中的 word/document.xml（其他部件照抄）。"""
    with zipfile.ZipFile(str(path)) as zf:
        items = [(info, zf.read(info.filename)) for info in zf.infolist()]
    with zipfile.ZipFile(str(path), "w", zipfile.ZIP_DEFLATED) as zf:
        for info, data in items:
            if info.filename == "word/document.xml":
                data = edit(data.decode("utf-8")).encode("utf-8")
            zf.writestr(info, data)


if __name__ == "__main__":
    import unittest
    unittest.main()
