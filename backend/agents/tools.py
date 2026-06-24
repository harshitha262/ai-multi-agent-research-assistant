"""
Concrete tools the agents can call.

Two tools are provided, matching the most commonly requested "function
calling" primitives for an assistant like this:

  * calculator_tool -- safe arithmetic evaluation (no `eval()` on raw
    user input; expressions are parsed into an AST and only a whitelist
    of numeric operators/functions is allowed to execute).
  * web_search_tool -- live web search via DuckDuckGo's HTML endpoint
    (no API key required). Falls back to a clear, labelled offline
    message if the network call fails, so the tool layer degrades the
    same way the rest of this app does without OPENAI_API_KEY / network
    access, rather than throwing.

Each tool function returns a small dict: {"ok": bool, "result"/"error": ...}
so the calling agent can format a response uniformly regardless of which
tool ran.
"""
import ast
import operator
import requests

from backend.core.logging_config import logger

# --------------------------------------------------------------- calculator ----
_ALLOWED_BINOPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Mod: operator.mod, ast.Pow: operator.pow,
    ast.FloorDiv: operator.floordiv,
}
_ALLOWED_UNARYOPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_ALLOWED_FUNCS = {
    "abs": abs, "round": round, "min": min, "max": max,
    "sqrt": lambda x: x ** 0.5,
}


def _eval_node(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_BINOPS:
        return _ALLOWED_BINOPS[type(node.op)](_eval_node(node.left), _eval_node(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_UNARYOPS:
        return _ALLOWED_UNARYOPS[type(node.op)](_eval_node(node.operand))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _ALLOWED_FUNCS:
        args = [_eval_node(a) for a in node.args]
        return _ALLOWED_FUNCS[node.func.id](*args)
    raise ValueError(f"Disallowed expression element: {type(node).__name__}")


def calculator_tool(expression: str) -> dict:
    """Safely evaluate an arithmetic expression, e.g. '12 * (4 + 7) / sqrt(9)'."""
    try:
        tree = ast.parse(expression, mode="eval")
        value = _eval_node(tree.body)
        return {"ok": True, "tool": "calculator", "expression": expression, "result": value}
    except Exception as exc:
        return {"ok": False, "tool": "calculator", "expression": expression, "error": str(exc)}


# -------------------------------------------------------------- web search ----
def web_search_tool(query: str, max_results: int = 5, timeout: float = 6.0) -> dict:
    """Live web search via DuckDuckGo's HTML lite endpoint (no API key needed).

    Degrades to a clearly-labelled offline result (rather than raising) if
    there's no network access in this environment -- consistent with how
    `llm_client` handles the missing-API-key case.
    """
    try:
        resp = requests.post(
            "https://html.duckduckgo.com/html/",
            data={"q": query},
            headers={"User-Agent": "Mozilla/5.0 (compatible; AIResearchAssistant/1.0)"},
            timeout=timeout,
        )
        resp.raise_for_status()

        # Lightweight extraction without pulling in a full HTML parser
        # dependency: DuckDuckGo's lite markup wraps each result title in
        # a predictable `result__a` anchor and snippet in `result__snippet`.
        import re
        titles = re.findall(r'class="result__a"[^>]*>(.*?)</a>', resp.text, re.DOTALL)
        snippets = re.findall(r'class="result__snippet"[^>]*>(.*?)</a>', resp.text, re.DOTALL)
        urls = re.findall(r'class="result__a" href="(.*?)"', resp.text)

        def clean(s: str) -> str:
            return re.sub(r"<.*?>", "", s).strip()

        results = []
        for t, s, u in zip(titles, snippets, urls):
            results.append({"title": clean(t), "snippet": clean(s), "url": u})
            if len(results) >= max_results:
                break

        if not results:
            return {"ok": True, "tool": "web_search", "query": query, "results": [],
                     "note": "No results parsed (DuckDuckGo markup may have changed, or query returned nothing)."}

        return {"ok": True, "tool": "web_search", "query": query, "results": results}
    except Exception as exc:
        logger.warning(f"web_search_tool failed (offline?): {exc}")
        return {
            "ok": False, "tool": "web_search", "query": query,
            "error": (
                "Web search is unavailable right now (no network access or the search "
                f"provider could not be reached: {exc}). This tool requires outbound "
                "internet access to https://html.duckduckgo.com."
            ),
        }


TOOL_REGISTRY = {
    "calculator": calculator_tool,
    "web_search": web_search_tool,
}

# OpenAI-style function/tool schemas, used when the LLM is live so it can
# decide for itself which tool (if any) to call.
TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "calculator",
            "description": "Evaluate an arithmetic expression and return the numeric result.",
            "parameters": {
                "type": "object",
                "properties": {"expression": {"type": "string", "description": "e.g. '(12 + 8) * 3'"}},
                "required": ["expression"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Search the live web for current information (news, prices, facts not in any uploaded document).",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
        },
    },
]
