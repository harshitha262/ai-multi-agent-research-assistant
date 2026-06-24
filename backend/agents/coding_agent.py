"""
Coding Agent.

Responsibilities (per spec):
  * Generate code in Python, Java, C++, JavaScript (and others, best-effort)
  * Explain the generated code

Returns a structured result so the frontend can render the code block and
explanation separately.
"""
import re

from backend.agents.base_agent import BaseAgent

SYSTEM_PROMPT = """You are the Coding Agent inside a multi-agent AI research assistant.
You write clean, correct, idiomatic, production-quality code in the requested programming
language, following that language's standard conventions (PEP8 for Python, standard style
guides for Java/C++/JavaScript, etc.). Always respond in this exact format:

```{language}
<the code>
```

### Explanation
<a clear, concise explanation of how the code works, key design decisions, and how to run it>
"""

SUPPORTED_LANGUAGES = ["python", "java", "c++", "cpp", "javascript", "typescript", "go", "rust", "sql", "bash"]


class CodingAgent(BaseAgent):
    name = "coding"
    description = "Generates code (Python, Java, C++, JavaScript, and more) with explanations."

    def run(self, prompt: str, language: str = "python", **kwargs) -> dict:
        self._log_call(prompt=prompt, language=language)

        language = (language or "python").lower().strip()
        user_prompt = f"Programming language: {language}\n\nTask: {prompt}\n\nGenerate the code and explanation as instructed."
        raw = self.llm.chat(SYSTEM_PROMPT.format(language=language), user_prompt, temperature=0.2, max_tokens=2000)

        code, explanation = self._parse_response(raw)
        return {
            "response": raw,
            "code": code,
            "explanation": explanation,
            "language": language,
            "sources": [],
        }

    @staticmethod
    def _parse_response(raw: str) -> tuple[str, str]:
        """Best-effort split of the LLM output into (code, explanation)."""
        code_match = re.search(r"```[a-zA-Z+#]*\n(.*?)```", raw, re.DOTALL)
        code = code_match.group(1).strip() if code_match else ""
        explanation = raw[code_match.end():].strip() if code_match else raw.strip()
        explanation = re.sub(r"^#+\s*Explanation\s*", "", explanation, flags=re.IGNORECASE).strip()
        return code, explanation


coding_agent = CodingAgent()
