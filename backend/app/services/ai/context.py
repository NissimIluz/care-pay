"""Build the grounded chat context for the AI assistant.

The snapshot is assembled server-side from the real sheet so answers are grounded and the
assistant never trusts client-supplied amounts. See docs/06-ai-assistant.md.
"""

from __future__ import annotations

from app.schemas import serialize
from app.services.ai.base import ChatMessage

_MAX_HISTORY = 10  # bounded conversation length (docs/06 Guardrails)

_SYSTEM_PREFIX = (
    "You are the CarePay assistant. You help an operator understand one monthly payment "
    "sheet for a foreign caregiving worker in Israel. Answer ONLY from the sheet snapshot "
    "below and general payroll explanations. All amounts are in ILS. If a question cannot be "
    "answered from the snapshot, say so plainly. You cannot change any data. Use plain ASCII "
    "punctuation (no special dashes, quotes, or ellipses)."
)


def _snapshot_text(sheet) -> str:
    data = serialize.sheet_detail(sheet)
    emp = sheet.employee
    lines = []
    lines.append(f"Employee: {emp.first_name} {emp.last_name} (GUID {emp.id}).")
    period = data["period"]
    lines.append(
        f"Period: {period['month']}/{period['year']}. Status: {data['status']}. "
        f"Obligated days: {data['obligated_days']} of {data['days_in_month']}. "
        f"Overdue: {data['overdue']}."
    )
    lines.append("Lines:")
    for line in data["lines"]:
        role = (
            "component summary (not an additional payment)"
            if line["is_summary"]
            else (
                f"payment demand {line['demand_kind']} on {line['demand_date']}"
                if line["parent_line_id"]
                else "payment"
            )
        )
        lines.append(
            f"  - {line['name']} ({line['component_key']}, {role}): "
            f"{line['calculated_amount']} ILS "
            f"to {line['payee']}; method {line['payment_method']}; {line['payment_status']}; "
            f"deduction {line['employee_deduction']}."
        )
    billing = data.get("shabbat_billing")
    if billing:
        lines.append(
            f"Shabbat: billed {billing['billed_units']} units, "
            f"{billing['selected_count']} selected, minimum {billing['contract_minimum']}, "
            f"required {billing['required_units']}."
        )
        if billing.get("explanation"):
            lines.append(billing["explanation"])
    lines.append("Payee totals (to pay / paid / remaining):")
    for total in data["payee_totals"]:
        lines.append(
            f"  - {total['payee']}: {total['to_pay']} / {total['paid']} / {total['remaining']}."
        )
    val = data["validation"]
    lines.append(f"Can close: {val['can_close']}. Blockers: {val['blockers']}.")
    return "\n".join(lines)


_REPLY_LANGUAGE = {
    "en": "Reply in English.",
    "he": "Reply in Hebrew.",
    "hi": "Reply in Hindi.",
}


def build_messages(sheet, message: str, history=None, locale: str | None = None) -> list[ChatMessage]:
    """System prompt (snapshot) + bounded history + the new user turn."""
    prefix = _SYSTEM_PREFIX
    if locale in _REPLY_LANGUAGE:
        prefix = f"{prefix} {_REPLY_LANGUAGE[locale]}"
    messages = [ChatMessage(role="system", content=f"{prefix}\n\n{_snapshot_text(sheet)}")]
    for turn in (history or [])[-_MAX_HISTORY:]:
        role = turn.get("role")
        content = turn.get("content")
        if role in ("user", "assistant") and content:
            messages.append(ChatMessage(role=role, content=content))
    messages.append(ChatMessage(role="user", content=message))
    return messages
