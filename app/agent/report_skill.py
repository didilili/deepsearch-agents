"""将随项目发布的报告技能装入 Agent 的会话文件系统。"""

from pathlib import Path

from deepagents import FilesystemPermission
from deepagents.backends.utils import create_file_data

SKILLS_ROOT = "/skills/"
EVIDENCE_SKILL_PATH = SKILLS_ROOT + "research-evidence/SKILL.md"
SKILLS_PERMISSIONS = [
    FilesystemPermission(operations=["write"], paths=["/skills/**"], mode="deny"),
]
_SKILL_FILE = Path(__file__).resolve().parents[1] / "skills" / "research-evidence" / "SKILL.md"
_SKILL_TEXT = _SKILL_FILE.read_text(encoding="utf-8")


def report_skill_files():
    """返回新的一份虚拟文件，保持原有的 StateBackend 和会话隔离。"""
    return {EVIDENCE_SKILL_PATH: create_file_data(_SKILL_TEXT)}
