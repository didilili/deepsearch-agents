import os
import unittest
from unittest.mock import Mock, patch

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
