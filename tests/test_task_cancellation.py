import asyncio
import os
import unittest
from unittest.mock import patch

from httpx import ASGITransport, AsyncClient

# 只初始化应用，测试使用本地协程模拟 Agent，不发出任何第三方请求。
with patch.dict(os.environ, {
    "LLM_QWEN_MAX": "qwen-max",
    "OPENAI_API_KEY": "test-key",
    "TAVILY_API_KEY": "tvly-test",
    "RAGFLOW_API_KEY": "test-key",
    "RAGFLOW_API_URL": "http://127.0.0.1:9380",
}):
    from app.api import server


class TaskCancellationTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        server.active_tasks.clear()
        self.addCleanup(server.active_tasks.clear)
        self.client = await self.enterAsyncContext(
            AsyncClient(transport=ASGITransport(app=server.app), base_url="http://test")
        )

    async def start_background_task(self, worker, started):
        task = asyncio.create_task(worker())
        server.active_tasks["research"] = task
        task.add_done_callback(lambda finished: server._forget_task("research", finished))
        await asyncio.wait_for(started.wait(), timeout=1)
        return task

    async def test_timeout_and_repeated_request_allow_cleanup_to_finish(self):
        started = asyncio.Event()
        cleanup_finished = asyncio.Event()
        finish_cleanup = asyncio.Event()

        async def worker():
            started.set()
            try:
                await asyncio.Future()
            finally:
                await finish_cleanup.wait()
                cleanup_finished.set()

        task = await self.start_background_task(worker, started)
        try:
            with patch.object(server, "CANCEL_WAIT_SECONDS", 0.02, create=True):
                for _ in range(2):
                    response = await self.client.post("/api/task/research/cancel")
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.json(), {"status": "cancelling", "thread_id": "research"})
                    self.assertIs(server.active_tasks.get("research"), task)
                    self.assertFalse(task.done())
        finally:
            finish_cleanup.set()
            with self.assertRaises(asyncio.CancelledError):
                await asyncio.wait_for(task, timeout=1)

        self.assertTrue(cleanup_finished.is_set())
        self.assertNotIn("research", server.active_tasks)

    async def test_immediate_cancellation_keeps_existing_response(self):
        started = asyncio.Event()

        async def worker():
            started.set()
            await asyncio.Future()

        task = await self.start_background_task(worker, started)
        response = await self.client.post("/api/task/research/cancel")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "cancelled", "thread_id": "research"})
        self.assertTrue(task.cancelled())
        self.assertNotIn("research", server.active_tasks)

    async def test_unknown_task_returns_not_found(self):
        response = await self.client.post("/api/task/research/cancel")
        self.assertEqual(response.status_code, 404)
