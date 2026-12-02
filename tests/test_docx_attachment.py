import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import docx

from app.tools.upload_file_read_tool import read_file_content


class WordAttachmentTests(unittest.TestCase):
    def test_table_and_paragraphs_in_document_order(self):
        with tempfile.TemporaryDirectory() as folder:
            document = docx.Document()
            document.add_paragraph("Before")
            table = document.add_table(rows=2, cols=2)
            for row, values in zip(table.rows, [("Item", "Qty"), ("Tea", "12")]):
                for cell, value in zip(row.cells, values):
                    cell.text = value
            document.add_paragraph("After")
            document.save(Path(folder) / "report.docx")
            with patch("app.tools.upload_file_read_tool.get_session_context", return_value=folder):
                result = read_file_content.invoke({"filename": "report.docx"})
            self.assertEqual(result, "Before\nItem\tQty\nTea\t12\nAfter")
