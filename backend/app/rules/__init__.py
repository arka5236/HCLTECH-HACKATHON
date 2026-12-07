"""Business-rules engine (Phase 2) — pure Python, no AI, no I/O.

These functions are the enforcement layer behind ProcureHub's core principle: *the LLM
understands and explains; code calculates and enforces*. Every price, tax, total, budget
decision, approval route and invoice match is computed here, deterministically, from plain
inputs (``Decimal`` money and small dataclasses) — never from an LLM and never read back
from a value an LLM produced.

Each function is pure: same inputs, same output, no database and no clock except an explicit
``today`` argument. Phase 4 adapts ORM rows into these inputs; the rules never import models.
"""
