"""
Base agent.

Every specialised agent (Research, RAG, Coding, Debug, Quiz, Report)
inherits from this so the orchestrator (backend/agents/orchestrator.py)
can treat them uniformly, and so cross-cutting concerns (logging, the
shared LLM client) live in exactly one place.
"""
from abc import ABC, abstractmethod

from backend.agents.llm_client import llm_client
from backend.core.logging_config import logger


class BaseAgent(ABC):
    name: str = "base"
    description: str = "Base agent"

    def __init__(self):
        self.llm = llm_client

    @abstractmethod
    def run(self, **kwargs) -> dict:
        """Execute the agent. Must return a dict with at least a 'response' key."""
        raise NotImplementedError

    def _log_call(self, **kwargs):
        logger.info(f"[{self.name}] invoked with keys={list(kwargs.keys())}")
