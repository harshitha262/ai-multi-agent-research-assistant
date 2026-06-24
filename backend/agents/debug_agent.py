"""
Debug Agent.

Responsibilities (per spec):
  * Analyze submitted code
  * Detect bugs
  * Suggest fixes
  * Optimize code

Returns a structured response with distinct sections so the frontend can
render "Issues Found", "Fixed Code", and "Optimization Notes" separately.
"""
import re

from backend.agents.base_agent import BaseAgent

SYSTEM_PROMPT = """You are the Debug Agent inside a multi-agent AI research assistant.
You receive a code snippet (and optionally an error message/traceback) and you must:

1. Analyze the code carefully.
2. List the bugs / issues you find (logical errors, syntax errors, edge cases, security
   issues, performance problems) as a bullet list under a "### Issues Found" heading.
3. Provide the corrected, working code under a "### Fixed Code" heading, inside a fenced
   code block using the correct language tag.
4. Provide brief optimization suggestions (performance, readability, best practices) under
   an "### Optimization Notes" heading.

If the code has no bugs, say so explicitly in "### Issues Found" and still suggest at least
one optimization or best-practice improvement if relevant. Always respond using exactly
those three "###" headings, in that order."""


class DebugAgent(BaseAgent):
    name = "debug"
    description = "Analyzes code, detects bugs, suggests fixes, and proposes optimizations."

    def run(self, code: str, language: str = "python", error_message: str = "", **kwargs) -> dict:
        self._log_call(language=language, has_error=bool(error_message))

        language = (language or "python").lower().strip()
        user_prompt = f"Language: {language}\n\nCode:\n```{language}\n{code}\n```\n"
        if error_message:
            user_prompt += f"\nError message / traceback reported by the user:\n{error_message}\n"
        user_prompt += "\nAnalyze this code as instructed."

        raw = self.llm.chat(SYSTEM_PROMPT, user_prompt, temperature=0.2, max_tokens=2000)
        sections = self._parse_sections(raw)

        return {
            "response": raw,
            "issues_found": sections.get("issues found", ""),
            "fixed_code": sections.get("fixed code", ""),
            "optimization_notes": sections.get("optimization notes", ""),
            "sources": [],
        }

    @staticmethod
    def _parse_sections(raw: str) -> dict[str, str]:
        sections: dict[str, str] = {}
        parts = re.split(r"###\s*", raw)
        for part in parts:
            if not part.strip():
                continue
            lines = part.strip().split("\n", 1)
            heading = lines[0].strip().lower()
            body = lines[1].strip() if len(lines) > 1 else ""
            sections[heading] = body
        return sections


debug_agent = DebugAgent()
