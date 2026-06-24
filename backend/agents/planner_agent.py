"""
Planner Agent.

Implements "Planning & Task Decomposition": for queries that bundle
multiple distinct sub-questions (comparisons, multi-part asks, "first do
X then Y"), instead of sending the whole thing to one agent in one shot,
this agent:

  1. Decomposes the request into an ordered list of smaller subtasks.
  2. Executes each subtask against the most appropriate retrieval source
     (the research agent over the user's documents).
  3. Synthesizes the subtask results into one coherent final answer.

Decomposition strategy
-----------------------
* When the LLM is live: ask it to split the request into 2-5 atomic
  subtasks as a JSON list. This handles arbitrary phrasing.
* Offline fallback: split on strong textual separators that humans use
  to bundle sub-questions ("and", "then", ";", multiple "?"), which
  needs no model and degrades gracefully like the rest of the app.

This agent is intentionally orchestration-only -- it does not retrieve or
generate content itself; it delegates each subtask to `research_agent`
(documents) so the heavy lifting / grounding logic stays in one place.
"""
import json
import re

from backend.agents.base_agent import BaseAgent
from backend.agents.research_agent import research_agent
from backend.utils.helpers import truncate

SYNTHESIS_PROMPT = """You are the Planner Agent inside a multi-agent AI research assistant.
You were given a multi-part request, broke it into subtasks, and already gathered an answer
for each subtask below. Combine them into a single, well-organized final answer that directly
addresses the original request. Avoid repeating subtask labels verbatim; write naturally."""

_SPLIT_RE = re.compile(r"\s*(?:;|\bthen\b|\band then\b)\s*", re.IGNORECASE)
_MAX_SUBTASKS = 5


class PlannerAgent(BaseAgent):
    name = "planner"
    description = "Decomposes multi-part requests into subtasks, executes each, and synthesizes a final answer."

    # ------------------------------------------------------------- plan ----
    def decompose(self, query: str) -> list[str]:
        if self.llm.is_live:
            subtasks = self._decompose_with_llm(query)
            if subtasks:
                return subtasks
        return self._decompose_heuristic(query)

    def _decompose_with_llm(self, query: str) -> list[str]:
        system = (
            "Split the user's request into 2-5 atomic, independently-answerable subtasks. "
            'Respond ONLY with JSON: {"subtasks": ["...", "..."]}. If the request is already '
            'a single atomic task, respond with {"subtasks": ["<the request unchanged>"]}.'
        )
        try:
            raw = self.llm.chat(system, query, temperature=0.0, max_tokens=300)
            cleaned = re.sub(r"^```(json)?|```$", "", raw.strip(), flags=re.MULTILINE).strip()
            data = json.loads(cleaned)
            subtasks = [s.strip() for s in data.get("subtasks", []) if s.strip()]
            return subtasks[:_MAX_SUBTASKS]
        except Exception:
            return []

    def _decompose_heuristic(self, query: str) -> list[str]:
        # Split on question marks first (multiple distinct questions),
        # then on "and"/"then"/";" connectors within each piece.
        pieces = [p.strip() for p in re.split(r"(?<=\?)\s+", query) if p.strip()]
        subtasks = []
        for piece in pieces:
            parts = [p.strip() for p in _SPLIT_RE.split(piece) if p.strip()]
            subtasks.extend(parts if len(parts) > 1 else [piece])
        subtasks = subtasks or [query]
        return subtasks[:_MAX_SUBTASKS]

    # ------------------------------------------------------------- run ----
    def run(self, query: str, collection_names: list[str] | None = None, **kwargs) -> dict:
        self._log_call(query=query)
        collection_names = collection_names or []

        subtasks = self.decompose(query)

        if len(subtasks) <= 1:
            # Nothing to decompose -- just delegate straight to research agent.
            result = research_agent.run(query=query, collection_names=collection_names)
            return {**result, "extra": {"plan": subtasks}}

        subtask_results = []
        all_sources: list[str] = []
        for i, subtask in enumerate(subtasks, start=1):
            result = research_agent.run(query=subtask, collection_names=collection_names)
            subtask_results.append({"step": i, "subtask": subtask, "answer": result["response"]})
            for s in result.get("sources", []):
                if s not in all_sources:
                    all_sources.append(s)

        synthesis_input = "\n\n".join(
            f"Subtask {r['step']}: {r['subtask']}\nFindings: {truncate(r['answer'], 1200)}"
            for r in subtask_results
        )
        user_prompt = f"Original request: {query}\n\nSubtask results:\n{synthesis_input}\n\nFinal synthesized answer:"
        final_answer = self.llm.chat(SYNTHESIS_PROMPT, user_prompt)

        return {
            "response": final_answer,
            "sources": all_sources,
            "extra": {"plan": subtasks, "subtask_results": subtask_results},
        }


planner_agent = PlannerAgent()
