"""验证 PDF 真正生成链接注释。测试不需要网络、模型或系统级 PDF 工具。"""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pypdf import PdfReader

from app.utils.word_converter import convert_md_to_pdf


class PdfSourceLinksTest(unittest.TestCase):
    def convert(self, markdown: str) -> tuple[set[str], str]:
        with TemporaryDirectory() as directory:
            source = Path(directory) / "report.md"
            pdf = source.with_suffix(".pdf")
            source.write_text(markdown, encoding="utf-8")
            result = convert_md_to_pdf(source, pdf)
            self.assertTrue(result.startswith("成功转换"), result)
            reader = PdfReader(pdf)
            uris = {
                str(action["/URI"])
                for page in reader.pages
                for annotation in page.get("/Annots", [])
                if (action := annotation.get_object().get("/A"))
                and action.get("/S") == "/URI"
            }
            return uris, "".join(page.extract_text() or "" for page in reader.pages)

    def test_keeps_links_in_body_and_evidence_table(self):
        urls, text = self.convert(
            "**[公开来源](https://example.org/report_(a)?year=2026&lang=zh)**\n\n"
            "| 编号 | 出处 |\n"
            "| --- | --- |\n"
            "| S1 | [统计公报](https://example.org/table) |\n\n"
            "- <http://example.org/data>\n"
        )
        self.assertEqual(urls, {
            "https://example.org/report_(a)?year=2026&lang=zh",
            "https://example.org/table",
            "http://example.org/data",
        })
        self.assertIn("公开来源", text)
        self.assertIn("统计公报", text)

    def test_keeps_non_web_targets_and_inline_code_inert(self):
        urls, text = self.convert(
            "[本地文件](file:///report.pdf) [本报告](#section)\n\n"
            '<a href="https://example.org/raw">原样文字</a>\n\n'
            "`[example](https://example.org/code)`\n"
        )
        self.assertEqual(urls, set())
        self.assertIn("本地文件", text)
        self.assertIn("原样文字", text)
        self.assertIn("[example]", text)
