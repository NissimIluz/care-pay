"""Business logic layer. Blueprints call into here; no HTTP concerns live in services.

Modules:
    term_initializer  - seed an employee's components from defaults
    calculation       - compute payment-sheet line amounts (once, immutable)
    lifecycle         - payment-sheet state transitions
    validation        - close-gate validation + overdue warning
    ai/               - pluggable LLM provider
"""
