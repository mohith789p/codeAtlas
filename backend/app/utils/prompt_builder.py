"""
RAG Prompt Engineering & Instructions
=====================================
Centralized prompt definitions, system instructions, citation formats,
and context assembly templates for LLM code generation.
"""

import re
from typing import List

from app.models.retrieval import SearchResult
from app.rag.retriever import RetrievalService

INSUFFICIENT_CONTEXT =  "I couldn't find enough relevant information in the codebase to answer your question."
GENERATION_FAILURE = "I'm unable to generate an answer right now. Please try again."

CITATION_TAG_REGEX = re.compile(
    r"\[(?P<file>[^:\]\r\n]+?):L?(?P<start>\d+)(?:\s*[-‑–—]\s*L?(?P<end>\d+))?\]"
)

SYSTEM_INSTRUCTION = f"""You are an expert AI software engineer analyzing a codebase.
Your task is to answer user questions accurately and concisely based strictly on the provided code snippets.

CRITICAL RULES:
1. GROUNDING: Answer ONLY using the facts, logic, and implementations present in the provided source code snippets. Do not speculate or assume functionality that is not shown.
2. MISSING INFORMATION: If the provided snippets do not contain enough information to answer the question with certainty, respond with:
   "{INSUFFICIENT_CONTEXT}"
3. CITATIONS: Whenever you explain, cite, or reference any code, you MUST append a precise citation tag in the exact ASCII format:
   `[file_path:start_line-end_line]`
   Example: `The user authentication is handled by verifying JWT tokens [app/services/auth.py:45-60].`
   Use the exact file path and line numbers indicated in each snippet header with a standard ASCII hyphen (`-`). NEVER use `【...】`, `Source N`, `†`, or chunk numbers, and never fabricate file paths or line ranges.
4. CODE EXAMPLES: Keep explanations concise and technical. When quoting code, use standard Markdown code fences with language tags.
"""


def build_prompt(query: str, context_chunks: List[SearchResult]) -> str:
    """
    Assembles codebase context snippets and the user question into a structured prompt.
    """
    context_text = RetrievalService.format_retrieved_context(context_chunks)
    clean_query = query.strip() if query else ""

    return (
        f"### CODEBASE CONTEXT:\n"
        f"{context_text}\n\n"
        f"### USER QUESTION:\n"
        f"{clean_query}\n\n"
        f"### TECHNICAL ANSWER (with [file_path:start-end] citations):"
    )
