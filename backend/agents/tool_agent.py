"""
Tool Agent.

Implements "Tool Use / Function Calling" as a first-class agent:
  * When the LLM is live, it uses real OpenAI function-calling -- the
    model is given the tool schemas (backend/agents/tools.py) and decides
    for itself whether/which tool to call and with what arguments.
  * When offline (no API key / call failure), it falls back to fast
    regex heuristics so calculator/web-search routing still works without
    any model: a message that's "mostly math" goes to the calculator;
    anything else routed here goes to web search.

This keeps the same "always degrade gracefully, never crash" pattern the
rest of the codebase uses (see llm_client.py's offline fallback).
"""
import json
import re

from backend.agents.base_agent import BaseAgent
from backend.agents.tools import TOOL_REGISTRY, TOOL_SCHEMAS, calculator_tool, web_search_tool
from backend.core.config import settings

SYSTEM_PROMPT = """You are the Tool Agent inside a multi-agent AI research assistant.
You have access to a calculator and a live web search tool. Decide whether the user's
request needs a tool call. If it does, call exactly one appropriate tool. After getting
the tool result, answer the user's question clearly using that result."""

_MATH_EXPR_RE = re.compile(r"^[\s\d\.\+\-\*/\(\)%a-z_,]+$", re.IGNORECASE)
_MATH_HINT_RE = re.compile(r"\b(calculate|compute|what is|what's)\b.*[\d\(].*[\+\-\*/]", re.IGNORECASE)


class ToolAgent(BaseAgent):
    name = "tool"
    description = "Calls the calculator or live web search tool (function calling) to answer the request."

    def run(self, query: str, **kwargs) -> dict:
        self._log_call(query=query)

        if self.llm.is_live:
            return self._run_with_function_calling(query)
        return self._run_offline_heuristic(query)

    # ---------------------------------------------------- offline path ----
    def _run_offline_heuristic(self, query: str) -> dict:
        stripped = query.strip().rstrip("?")
        looks_like_math = bool(_MATH_EXPR_RE.match(stripped)) and any(c.isdigit() for c in stripped)

        if looks_like_math or _MATH_HINT_RE.search(query):
            expr = re.sub(r"(?i)\b(calculate|compute|what is|what's|=)\b", "", stripped).strip()
            result = calculator_tool(expr or stripped)
            return self._format_result(query, "calculator", result)

        result = web_search_tool(query)
        return self._format_result(query, "web_search", result)

    # ---------------------------------------------- live function-calling ----
    def _run_with_function_calling(self, query: str) -> dict:
        client = self.llm._client  # OpenAI-compatible client (already configured)
        try:
            first = client.chat.completions.create(
                model=settings.LLM_MODEL,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": query},
                ],
                tools=TOOL_SCHEMAS,
                tool_choice="auto",
                temperature=0,
            )
            msg = first.choices[0].message
            tool_calls = getattr(msg, "tool_calls", None)

            if not tool_calls:
                return {"response": msg.content or "", "sources": [], "extra": {"tool_used": None}}

            call = tool_calls[0]
            fn_name = call.function.name
            try:
                args = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}

            tool_fn = TOOL_REGISTRY.get(fn_name)
            if not tool_fn:
                return self._run_offline_heuristic(query)

            tool_result = tool_fn(**args)

            followup = client.chat.completions.create(
                model=settings.LLM_MODEL,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": query},
                    {"role": "assistant", "content": None, "tool_calls": [call]},
                    {"role": "tool", "tool_call_id": call.id, "content": json.dumps(tool_result)},
                ],
                temperature=0.2,
            )
            answer = followup.choices[0].message.content or ""
            return {"response": answer, "sources": [], "extra": {"tool_used": fn_name, "tool_result": tool_result}}

        except Exception as exc:
            from backend.core.logging_config import logger
            logger.warning(f"Function-calling failed, falling back to heuristic tool routing: {exc}")
            return self._run_offline_heuristic(query)

    # ------------------------------------------------------------- shared ----
    def _format_result(self, query: str, tool_name: str, result: dict) -> dict:
        if tool_name == "calculator":
            if result["ok"]:
                text = f"🧮 **Calculator**\n\n`{result['expression']}` = **{result['result']}**"
            else:
                text = f"🧮 **Calculator** could not evaluate `{result['expression']}`: {result['error']}"
        else:
            if result["ok"] and result.get("results"):
                lines = [f"🔎 **Web search results for:** {query}\n"]
                for r in result["results"]:
                    lines.append(f"- **{r['title']}** — {r['snippet']}  \n  {r['url']}")
                text = "\n".join(lines)
            elif result["ok"]:
                text = f"🔎 Searched the web for \"{query}\" but found no results."
            else:
                text = f"🔎 {result['error']}"
        return {"response": text, "sources": [], "extra": {"tool_used": tool_name, "tool_result": result}}


tool_agent = ToolAgent()
