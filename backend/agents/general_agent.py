"""
General Agent.

Handles plain conversational/knowledge questions ("What is machine
learning?", "Explain photosynthesis", "Who won the 2018 World Cup?")
the same way ChatGPT's default mode does: answer directly from the LLM,
with no document retrieval involved at all.

This is the orchestrator's default fallback. Without it, every message
that didn't match a more specific intent (coding/debug/tool/planner/
explicit document selection) had nowhere to go except the Research
agent -- which only ever has something useful to say if the user has
actually uploaded documents. That mismatch is what caused "What is
machine learning?" to return "No documents are available to search yet."
"""
from backend.agents.base_agent import BaseAgent

SYSTEM_PROMPT = """You are the General Agent inside a multi-agent AI research assistant.
Answer the user's question directly and helpfully, the way a knowledgeable assistant would.
You are not given any retrieved documents for this request -- rely on your own knowledge.
If the question would be better answered by referencing the user's own uploaded documents,
you can mention that they can select a document or ask you to search their files, but still
give the best direct answer you can in the meantime."""


class GeneralAgent(BaseAgent):
    name = "general"
    description = "Answers general questions directly from the LLM, with no document retrieval."

    def run(self, query: str, **kwargs) -> dict:
        self._log_call(query=query)
        answer = self.llm.chat(SYSTEM_PROMPT, query)
        return {"response": answer, "sources": []}


general_agent = GeneralAgent()
