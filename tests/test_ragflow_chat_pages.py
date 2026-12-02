import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.tools.ragflow_tools import get_assistant_list, ragflow_client


class ChatDiscoveryTests(unittest.TestCase):
    def test_lists_all_pages(self):
        for count, expected_pages in [(0, [1]), (1, [1]), (30, [1, 2]), (31, [1, 2])]:
            with self.subTest(count=count):
                chats = [
                    SimpleNamespace(id=str(i), name=f"chat-{i}", description="demo", kb_names=["kb"])
                    for i in range(count)
                ]
                pages = []

                def list_chats(page=1, page_size=30):
                    pages.append(page)
                    start = (page - 1) * page_size
                    return chats[start:start + page_size]

                with patch.object(ragflow_client, "list_chats", side_effect=list_chats):
                    result = get_assistant_list.invoke({})
                if count:
                    self.assertEqual(result.splitlines(), [
                        f"助手名称:{chat.name};功能介绍：demo; 关联的知识库：kb " for chat in chats
                    ])
                else:
                    self.assertEqual(result, "没有任何可用助手")
                self.assertEqual(pages, expected_pages)
