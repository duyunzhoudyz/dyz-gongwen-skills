# -*- coding: utf-8 -*-
"""本机工具箱（xinchuang/local_toolbox.py）“生成修订稿”接口（/api/revise）的单元测试。

运行：python -m unittest tests.tools.test_local_toolbox_revise -v
"""
from __future__ import annotations

import base64
import http.client
import importlib.util
import io
import json
import shutil
import sys
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[2]
XINCHUANG_DIR = REPO_ROOT / "xinchuang"
if str(XINCHUANG_DIR) not in sys.path:
    sys.path.insert(0, str(XINCHUANG_DIR))

import local_toolbox as tb  # noqa: E402
from tests.revise.test_revise_docx import make_docx, para  # noqa: E402

SHARED_SCRIPT = REPO_ROOT / "shared" / "scripts" / "revise_docx.py"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
BODY = para("今年安排校舍维修经费150万元，于2026年10月16日前完成。") + para("请认真落实。")
REVISED = "今年安排校舍维修经费180万元，务必于2026年10月16日前完成。\n请认真落实。\n"


def load_shared_revise():
    """按文件路径加载 shared/scripts 下的源文件（各技能副本由主控同步，可能落后于源文件）。"""
    saved = list(sys.path)
    try:
        spec = importlib.util.spec_from_file_location("_revise_docx_shared_for_test", str(SHARED_SCRIPT))
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
    finally:
        sys.path[:] = saved
    return module


class ToolboxReviseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="toolbox_revise_test_"))
        cls.docx = make_docx(cls.tmp / "原稿.docx", BODY).read_bytes()
        cls.shared = load_shared_revise()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def payload(self, **extra):
        data = {"filename": "关于校舍维修的通知.docx", "data_b64": base64.b64encode(self.docx).decode("ascii"),
                "b": REVISED}
        data.update(extra)
        return data

    @staticmethod
    def unpack(res):
        return zipfile.ZipFile(io.BytesIO(base64.b64decode(res["docx"])))

    def test_registered_and_page_entry(self):
        self.assertIs(tb.OPS["revise"], tb.op_revise)
        self.assertIn('id="fileRevise"', tb.PAGE)
        self.assertIn("/api/revise", tb.PAGE)
        self.assertIn('id="revComment"', tb.PAGE)
        self.assertIn("生成修订稿", tb.PAGE)

    def test_revise_with_installed_script(self):
        """默认从 skills/gongwen-review/scripts 取脚本，旧版、新版都能生成。"""
        res = tb.op_revise(self.payload())
        self.assertIn("docx", res, res.get("text"))
        self.assertEqual(res["filename"], "关于校舍维修的通知-修订.docx")
        self.assertIn("已生成修订稿", res["note"])
        self.assertIn("# 修订稿生成报告", res["text"])
        self.assertIn("关于校舍维修的通知.docx", res["text"])
        self.assertNotIn(str(Path(tempfile.gettempdir())), res["text"])
        with self.unpack(res) as zf:
            data = zf.read("word/document.xml")
        self.assertIn(b"w:ins", data)
        self.assertIn(b"w:del", data)
        self.assertFalse(res["ok"])  # 有疑似改动事实（150万元→180万元）时标红提示核对

    def test_revise_with_shared_script_and_comments(self):
        with patch.object(tb, "_load_revise", return_value=self.shared):
            res = tb.op_revise(self.payload(comment_facts=True, author="核稿人"))
        self.assertIn("docx", res, res.get("text"))
        self.assertIn("修订元素", res["note"])
        self.assertIn("疑似改动事实 1 条", res["note"])
        self.assertIn("汉字数量词", res["text"])
        with self.unpack(res) as zf:
            comments = zf.read("word/comments.xml").decode("utf-8")
        self.assertIn("疑似改动事实：原“150万元”→改“180万元”，请核对", comments)
        self.assertIn('w:author="核稿人"', comments)

    def test_markdown_revised(self):
        with patch.object(tb, "_load_revise", return_value=self.shared):
            res = tb.op_revise(self.payload(b="# 今年安排校舍维修经费150万元，于2026年10月16日前完成。\n- 请认真落实。\n",
                                            revised_md=True))
        self.assertTrue(res["ok"], res)
        with self.unpack(res) as zf:
            data = zf.read("word/document.xml")
        self.assertNotIn(b"w:ins", data)
        self.assertNotIn("#".encode("utf-8"), data.split(b"<w:body>")[-1])

    def test_old_script_without_comment_support(self):
        class Old:
            DEFAULT_AUTHOR = "改稿助手"
            OUTPUT_SUFFIX = "-修订"

            @staticmethod
            def revise(original, revised, output=None, author="改稿助手", date=None, granularity="char",
                       fact_check=True):
                raise AssertionError("不应调用")

        with patch.object(tb, "_load_revise", return_value=Old):
            res = tb.op_revise(self.payload(comment_facts=True))
        self.assertFalse(res["ok"])
        self.assertIn("版本过旧", res["text"])

    def test_missing_script(self):
        with patch.object(tb, "_load_revise", side_effect=ImportError("x")):
            res = tb.op_revise(self.payload())
        self.assertFalse(res["ok"])
        self.assertIn("gongwen-review", res["text"])

    def test_input_errors(self):
        res = tb.op_revise(self.payload(b="   "))
        self.assertFalse(res["ok"])
        self.assertIn("右框没有改后正文", res["text"])
        res = tb.op_revise(self.payload(filename="原稿.txt"))
        self.assertFalse(res["ok"])
        self.assertIn("国标排版", res["text"])
        res = tb.op_revise(self.payload(filename="原稿.pdf"))
        self.assertFalse(res["ok"])
        res = tb.op_revise(self.payload(data_b64="不是base64!"))
        self.assertFalse(res["ok"])
        self.assertIn("解码失败", res["text"])
        res = tb.op_revise(self.payload(data_b64=base64.b64encode(b"not a zip").decode("ascii")))
        self.assertFalse(res["ok"])
        self.assertIn("输入有误", res["text"])
        self.assertNotIn("docx", res)

    def test_existing_revisions_unsupported(self):
        body = ('<w:p><w:ins w:id="1" w:author="甲" w:date="2026-01-01T00:00:00Z">'
                '<w:r><w:t>已有修订。</w:t></w:r></w:ins></w:p>')
        raw = make_docx(self.tmp / "已有修订.docx", body).read_bytes()
        res = tb.op_revise(self.payload(data_b64=base64.b64encode(raw).decode("ascii")))
        self.assertFalse(res["ok"])
        self.assertIn("文档不支持", res["text"])

    def test_http_roundtrip(self):
        server = tb.HTTPServer((tb.HOST, 0), tb.Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            conn = http.client.HTTPConnection(tb.HOST, port, timeout=30)
            conn.request("POST", "/api/revise", json.dumps(self.payload()), {"Content-Type": "application/json"})
            resp = conn.getresponse()
            data = json.loads(resp.read().decode("utf-8"))
            conn.close()
            self.assertEqual(resp.status, 200)
            self.assertIn("docx", data, data.get("text"))
            self.assertTrue(thread.is_alive())
        finally:
            server.shutdown()
            server.server_close()
            thread.join()


if __name__ == "__main__":
    unittest.main()
