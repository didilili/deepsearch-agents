"""用脚本模型验证技能发现与加载，不访问外部服务。"""

import asyncio
import unittest

from deepagents import create_deep_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage

from app.agent.report_skill import (
    EVIDENCE_SKILL_PATH,
    SKILLS_PERMISSIONS,
    SKILLS_ROOT,
    report_skill_files,
)


class ToolCallingFakeModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        if self.i == 0:
            assert any(EVIDENCE_SKILL_PATH in str(message.content) for message in messages)
        return super()._generate(messages, stop=stop, run_manager=run_manager, **kwargs)


class ReportSkillTest(unittest.TestCase):
    def test_discovers_and_reads_skill_from_session_files(self):
        model = ToolCallingFakeModel(responses=[
            AIMessage(content="", tool_calls=[
                {"id": "read", "name": "read_file", "args": {"file_path": EVIDENCE_SKILL_PATH}},
                {"id": "write", "name": "write_file", "args": {
                    "file_path": "/skills/research-evidence/note.md", "content": "test",
                }},
            ]),
            AIMessage(content="报告已核对"),
        ])
        agent = create_deep_agent(model=model, skills=[SKILLS_ROOT], permissions=SKILLS_PERMISSIONS)
        result = asyncio.run(agent.ainvoke({
            "messages": [{"role": "user", "content": "使用证据核查技能"}],
            "files": report_skill_files(),
        }))
        outputs = {message.tool_call_id: str(message.content) for message in result["messages"]
                   if message.type == "tool"}
        self.assertIn("分歧与局限", outputs["read"])
        self.assertIn("denied", outputs["write"].lower())
        self.assertNotIn("/skills/research-evidence/note.md", result["files"])
