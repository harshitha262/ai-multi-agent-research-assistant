"""
Report Agent.

Responsibilities (per spec):
  * Create detailed reports (from a chat session, a free-text topic, and/or
    a retrieved document's content)
  * Export the report as a PDF

Delegates the actual PDF rendering to services/pdf_export.py so this agent
focuses purely on *composing* the report content via the LLM.
"""
import os

from backend.agents.base_agent import BaseAgent
from backend.services.pdf_export import export_report_to_pdf
from backend.core.config import settings
from backend.utils.helpers import slugify

SYSTEM_PROMPT = """You are the Report Agent inside a multi-agent AI research assistant.
Produce a well-structured, professional report based on the material provided.
Use this exact markdown-style structure:

# <Report Title>
## Executive Summary
<2-4 sentences>
## Key Findings
- finding 1
- finding 2
- ...
## Detailed Analysis
<several paragraphs of detailed analysis>
## Conclusion
<concise conclusion>
## Recommendations
- recommendation 1
- recommendation 2

Be thorough, factual, and well-organized. Do not invent data that is not supported by the
provided material; if material is sparse, keep sections proportionally brief rather than
fabricating detail."""


class ReportAgent(BaseAgent):
    name = "report"
    description = "Composes detailed reports from chat history, topics, or documents and exports them as PDF."

    def run(self, title: str, source_material: str, **kwargs) -> dict:
        self._log_call(title=title)

        user_prompt = f"Report title: {title}\n\nSource material to base the report on:\n{source_material[:8000]}"
        content = self.llm.chat(SYSTEM_PROMPT, user_prompt, temperature=0.3, max_tokens=2500)

        os.makedirs(settings.REPORTS_DIR, exist_ok=True)
        filename = f"{slugify(title)}.pdf"
        output_path = os.path.join(settings.REPORTS_DIR, filename)
        # avoid overwriting an existing report with the same slug
        counter = 1
        base_path = output_path
        while os.path.exists(output_path):
            output_path = base_path.replace(".pdf", f"-{counter}.pdf")
            counter += 1

        export_report_to_pdf(title, content, output_path)

        return {"response": content, "filepath": output_path, "sources": []}


report_agent = ReportAgent()
