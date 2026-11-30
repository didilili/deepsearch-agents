import json
import os
import unittest
from unittest.mock import Mock, call, patch

from requests import ConnectionError, Response

# The SDK is initialized on import. These values only construct the client;
# every request below is replaced by an offline test double.
with patch.dict(
    os.environ,
    {"RAGFLOW_API_KEY": "offline-test", "RAGFLOW_API_URL": "http://localhost"},
):
    from app.tools import ragflow_tools


class RagflowSessionCleanupTests(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.chat = Mock(id="test-chat")
        self.chat.create_session.return_value = Mock(id="test-session")
        self.client.list_chats.return_value = [self.chat]
        self.response = Response()
        self.response.status_code = 200
        self.response.iter_lines = Mock(
            return_value=[
                'data: {"data": {"answer": "测试"}}',
                'data: {"data": {"answer": "测试答案"}}',
                "data: [DONE]",
            ]
        )
        self.response.close = Mock()
        self.client.post.return_value = self.response
        self.enterContext(patch.object(ragflow_tools, "ragflow_client", self.client))

    def ask(self):
        return ragflow_tools.create_ask_delete.invoke(
            {"chat_name": "test-chat", "question": "测试问题"}
        )

    def assert_cleanup(self):
        self.response.close.assert_called_once_with()
        self.chat.delete_sessions.assert_called_once_with(ids=["test-session"])

    def test_success_closes_stream_and_deletes_session(self):
        self.assertEqual(self.ask(), "测试答案")
        self.assert_cleanup()

    def test_sse_without_charset_decodes_chinese_as_utf8(self):
        data = json.dumps({"data": {"answer": "内部知识库"}}, ensure_ascii=False)
        self.response.headers["Content-Type"] = "text/event-stream"
        self.response.encoding = "ISO-8859-1"
        self.response._content = f"data: {data}\n\ndata: [DONE]\n\n".encode("utf-8")
        self.response._content_consumed = True
        del self.response.iter_lines

        self.assertEqual(self.ask(), "内部知识库")
        self.assert_cleanup()

    def test_request_failure_still_deletes_session(self):
        self.client.post.side_effect = ConnectionError("connection interrupted")

        self.assertIn("connection interrupted", self.ask())
        self.chat.delete_sessions.assert_called_once_with(ids=["test-session"])
        self.response.close.assert_not_called()

    def test_http_failure_closes_stream_without_reading_body(self):
        self.response.status_code = 503

        self.assertIn("503", self.ask())
        self.response.iter_lines.assert_not_called()
        self.assert_cleanup()
        self.client.post.assert_called_once()

    def test_legacy_not_found_reuses_session_on_new_route(self):
        missing = Response()
        missing.status_code = 404
        missing.close = Mock()
        self.client.post.side_effect = [missing, self.response]
        payload = {
            "messages": [{"role": "user", "content": "测试问题"}],
            "stream": True,
            "session_id": "test-session",
        }

        self.assertEqual(self.ask(), "测试答案")
        self.assertEqual(
            self.client.post.call_args_list,
            [
                call("/chats/test-chat/completions", payload, stream=True),
                call(
                    "/chat/completions",
                    {**payload, "chat_id": "test-chat"},
                    stream=True,
                ),
            ],
        )
        missing.close.assert_called_once_with()
        self.chat.create_session.assert_called_once()
        self.assert_cleanup()

    def test_invalid_stream_closes_response_and_deletes_session(self):
        self.response.iter_lines.return_value = ["data: invalid JSON"]

        self.assertTrue(self.ask().startswith("提问失败"))
        self.assert_cleanup()

    def test_delete_failure_keeps_successful_answer(self):
        self.chat.delete_sessions.side_effect = RuntimeError("cleanup failure")

        with self.assertLogs(ragflow_tools.__name__, level="WARNING"):
            self.assertEqual(self.ask(), "测试答案")
        self.assert_cleanup()

    def test_delete_failure_keeps_original_error(self):
        self.response.iter_lines.side_effect = ConnectionError("stream interrupted")
        self.chat.delete_sessions.side_effect = RuntimeError("cleanup failure")

        with self.assertLogs(ragflow_tools.__name__, level="WARNING"):
            self.assertEqual(self.ask(), "提问失败，错误原因：stream interrupted")
        self.assert_cleanup()
