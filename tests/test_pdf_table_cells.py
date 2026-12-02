import unittest

from app.utils.word_converter import _collect_table


class PdfTableTests(unittest.TestCase):
    def test_empty_cells_keep_their_columns(self):
        rows, _ = _collect_table(
            ["| Date | Name | Total |", "| --- | --- | --- |",
             "|| sample | 42 |", "| today | sample ||", "||||"], 0
        )
        self.assertEqual(rows[1:], [["", "sample", "42"], ["today", "sample", ""], ["", "", ""]])

    def test_optional_outer_delimiters(self):
        rows, _ = _collect_table(["Name | Total", "--- | ---", "sample | 42"], 0)
        self.assertEqual(rows, [["Name", "Total"], ["sample", "42"]])
