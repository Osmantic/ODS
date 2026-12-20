"""Context budgeting and KV-cache prefix reuse for native Windows local chat.

When chatting with llama-server.exe, sliding the context window by 1 message on
every turn invalidates the entire KV cache and forces llama.cpp to re-evaluate
thousands of prompt tokens on every follow-up message.

This module anchors the conversation window at ``context_start`` so that the
prompt prefix sent to llama-server stays byte-identical across turns until the
window fills. Only when the budgeted prompt exceeds the usable context window
does ``context_start`` advance to a clean user-turn boundary, reclaiming space
so the next several turns reuse the new prefix in <1s.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Any

DEFAULT_CONTEXT_WINDOW = 8192
MIN_CONTEXT_WINDOW = 2048
DEFAULT_RESERVE_OUTPUT_TOKENS = 4096
MIN_RESERVE_OUTPUT_TOKENS = 256
MESSAGE_FRAMING_TOKENS = 6


@dataclass(frozen=True)
class BudgetedContext:
    """Result of planning a conversation turn's prompt within a context window."""

    messages: list[dict[str, Any]]
    context_start: int
    estimated_prompt_tokens: int
    max_completion_tokens: int
    context_window: int
    usable_prompt_budget: int
    truncated: bool
    dropped_messages: int


def estimate_text_tokens(text: str) -> int:
    """Conservative token estimate for English/code/multilingual UTF-8 text."""
    if not text:
        return 0
    utf8_len = len(text.encode("utf-8", errors="replace"))
    # ~3.2 UTF-8 bytes per token on average for Qwen/Llama tokenizers; use 3.0
    # so we never underestimate and overflow llama-server's n_ctx.
    return max(1, math.ceil(utf8_len / 3.0))


def estimate_message_tokens(message: dict[str, Any]) -> int:
    """Estimate the token cost of a single OpenAI-format chat message."""
    extra = 0
    tool_calls = message.get("tool_calls")
    if isinstance(tool_calls, list) and tool_calls:
        extra += estimate_text_tokens(
            json.dumps(tool_calls, separators=(",", ":"), ensure_ascii=False)
        )
    if message.get("tool_call_id"):
        extra += estimate_text_tokens(str(message["tool_call_id"]))
    if message.get("name"):
        extra += estimate_text_tokens(str(message["name"]))

    content = message.get("content", "")
    if isinstance(content, str):
        return MESSAGE_FRAMING_TOKENS + extra + estimate_text_tokens(content)
    if isinstance(content, list):
        total = MESSAGE_FRAMING_TOKENS + extra
        for part in content:
            if not isinstance(part, dict):
                continue
            part_type = part.get("type", "")
            if part_type == "text":
                total += estimate_text_tokens(str(part.get("text", "")))
            elif part_type == "image_url":
                # Multimodal vision embeddings typically consume ~256-512 tokens
                total += 384
        return total
    return MESSAGE_FRAMING_TOKENS + extra + estimate_text_tokens(str(content))


def _truncate_text_to_token_budget(text: str, max_tokens: int) -> str:
    """Truncate a single oversized message text so it fits within max_tokens."""
    if max_tokens <= 0:
        return ""
    if estimate_text_tokens(text) <= max_tokens:
        return text
    max_bytes = max(32, int(max_tokens * 2.8))
    encoded = text.encode("utf-8", errors="replace")
    if len(encoded) <= max_bytes:
        return text
    marker = "\n\n[... content truncated to fit model context window ...]\n\n"
    marker_bytes = len(marker.encode("utf-8"))
    keep_bytes = max(16, max_bytes - marker_bytes)
    head_bytes = int(keep_bytes * 0.7)
    tail_bytes = max(8, keep_bytes - head_bytes)
    head = encoded[:head_bytes].decode("utf-8", errors="ignore")
    tail = encoded[-tail_bytes:].decode("utf-8", errors="ignore")
    return f"{head}{marker}{tail}"


def _truncate_message_to_budget(message: dict[str, Any], max_tokens: int) -> dict[str, Any]:
    """Return a copy of message truncated to fit within max_tokens."""
    content = message.get("content", "")
    text_budget = max(16, max_tokens - MESSAGE_FRAMING_TOKENS)
    if isinstance(content, str):
        return {
            **message,
            "content": _truncate_text_to_token_budget(content, text_budget),
        }
    if isinstance(content, list):
        new_parts = []
        remaining = text_budget
        for part in content:
            if isinstance(part, dict) and part.get("type") == "image_url":
                new_parts.append(part)
                remaining = max(16, remaining - 384)
            elif isinstance(part, dict) and part.get("type") == "text":
                truncated_text = _truncate_text_to_token_budget(str(part.get("text", "")), remaining)
                new_parts.append({**part, "text": truncated_text})
                remaining = max(16, remaining - estimate_text_tokens(truncated_text))
        return {**message, "content": new_parts}
    return message


def plan_context_budget(
    history: list[dict[str, Any]],
    *,
    system_prompt: str = "",
    context_window: int = DEFAULT_CONTEXT_WINDOW,
    context_start: int = 0,
    reserve_output_tokens: int = DEFAULT_RESERVE_OUTPUT_TOKENS,
) -> BudgetedContext:
    """Plan the prompt messages and KV-cache anchor index for a chat turn.

    Parameters
    ----------
    history:
        Chronological user/assistant messages (excluding the system prompt).
    system_prompt:
        System instructions prepended at index 0 when non-empty.
    context_window:
        Total token capacity (`n_ctx`) of the active `llama-server.exe` runtime.
    context_start:
        Index into `history` where the current KV-cache prefix begins.
    reserve_output_tokens:
        Tokens reserved for the assistant's completion.
    """
    effective_window = max(MIN_CONTEXT_WINDOW, int(context_window or DEFAULT_CONTEXT_WINDOW))
    # Allow up to 50% of the context window for completions when context window is large enough
    effective_reserve = min(
        max(MIN_RESERVE_OUTPUT_TOKENS, int(reserve_output_tokens or DEFAULT_RESERVE_OUTPUT_TOKENS)),
        max(MIN_RESERVE_OUTPUT_TOKENS, int(effective_window * 0.50)),
    )

    system_msg: list[dict[str, Any]] = []
    system_tokens = 0
    if system_prompt and system_prompt.strip():
        sys_entry = {"role": "system", "content": system_prompt.strip()}
        system_msg = [sys_entry]
        system_tokens = estimate_message_tokens(sys_entry)

    usable_prompt_budget = max(256, effective_window - effective_reserve - system_tokens)

    clean_history = [
        {"role": str(m.get("role", "user")), "content": m.get("content", "")}
        for m in history
        if isinstance(m, dict) and m.get("role") in ("user", "assistant")
    ]
    total_messages = len(clean_history)
    if total_messages == 0:
        return BudgetedContext(
            messages=list(system_msg),
            context_start=0,
            estimated_prompt_tokens=system_tokens,
            max_completion_tokens=effective_reserve,
            context_window=effective_window,
            usable_prompt_budget=usable_prompt_budget,
            truncated=False,
            dropped_messages=0,
        )

    anchor = max(0, min(int(context_start or 0), total_messages - 1))
    # Ensure anchor starts on a user message when possible so conversation role alternation stays valid
    while anchor < total_messages - 1 and clean_history[anchor]["role"] != "user":
        anchor += 1

    msg_costs = [estimate_message_tokens(m) for m in clean_history]
    window_tokens = sum(msg_costs[anchor:])

    if window_tokens <= usable_prompt_budget:
        selected = clean_history[anchor:]
        return BudgetedContext(
            messages=system_msg + selected,
            context_start=anchor,
            estimated_prompt_tokens=system_tokens + window_tokens,
            max_completion_tokens=effective_reserve,
            context_window=effective_window,
            usable_prompt_budget=usable_prompt_budget,
            truncated=anchor > 0,
            dropped_messages=anchor,
        )

    # The current prefix overflowed usable_prompt_budget.
    # Advance context_start to reclaim at least 25% headroom so the next several
    # follow-up turns reuse the new KV-cache prefix without shifting every turn.
    target_budget = max(192, int(usable_prompt_budget * 0.75))
    new_anchor = anchor
    while new_anchor < total_messages - 1 and sum(msg_costs[new_anchor:]) > target_budget:
        new_anchor += 1
        while new_anchor < total_messages - 1 and clean_history[new_anchor]["role"] != "user":
            new_anchor += 1

    # If even starting at the latest message exceeds usable_prompt_budget,
    # truncate the latest message so llama-server never rejects with HTTP 400.
    selected = list(clean_history[new_anchor:])
    selected_tokens = sum(estimate_message_tokens(m) for m in selected)
    if selected_tokens > usable_prompt_budget and len(selected) > 1:
        new_anchor = total_messages - 1
        selected = [clean_history[-1]]
        selected_tokens = estimate_message_tokens(selected[0])

    if selected_tokens > usable_prompt_budget and selected:
        selected[-1] = _truncate_message_to_budget(selected[-1], usable_prompt_budget)
        selected_tokens = sum(estimate_message_tokens(m) for m in selected)

    return BudgetedContext(
        messages=system_msg + selected,
        context_start=new_anchor,
        estimated_prompt_tokens=system_tokens + selected_tokens,
        max_completion_tokens=effective_reserve,
        context_window=effective_window,
        usable_prompt_budget=usable_prompt_budget,
        truncated=True,
        dropped_messages=new_anchor,
    )


def _truncate_tool_message_to_budget(message: dict[str, Any], max_tokens: int) -> dict[str, Any]:
    """Truncate a tool role message while keeping metadata and JSON structure valid."""
    if estimate_message_tokens(message) <= max_tokens:
        return dict(message)

    meta_overhead = MESSAGE_FRAMING_TOKENS
    if message.get("tool_call_id"):
        meta_overhead += estimate_text_tokens(str(message["tool_call_id"]))
    if message.get("name"):
        meta_overhead += estimate_text_tokens(str(message["name"]))

    content_token_budget = max(8, max_tokens - meta_overhead)
    content = message.get("content", "")
    if not isinstance(content, str):
        return _truncate_message_to_budget(message, max_tokens)

    try:
        parsed = json.loads(content)
    except Exception:
        parsed = None

    if isinstance(parsed, dict) and isinstance(parsed.get("content"), str):
        orig_text = parsed["content"]
        orig_bytes = int(
            parsed.get("sizeBytes") or len(orig_text.encode("utf-8", errors="replace"))
        )
        truncated_obj = dict(parsed)
        truncated_obj["truncated"] = True
        truncated_obj["originalSizeBytes"] = orig_bytes
        truncated_obj["content"] = ""
        truncated_obj["returnedBytes"] = 0
        shell_tokens = estimate_text_tokens(json.dumps(truncated_obj, ensure_ascii=False))
        inner_budget = max(8, content_token_budget - shell_tokens - 6)

        serialized = ""
        for _ in range(8):
            truncated_inner = _truncate_text_to_token_budget(orig_text, inner_budget)
            truncated_obj["content"] = truncated_inner
            truncated_obj["returnedBytes"] = len(truncated_inner.encode("utf-8", errors="replace"))
            serialized = json.dumps(truncated_obj, ensure_ascii=False)
            if estimate_text_tokens(serialized) <= content_token_budget or inner_budget <= 8:
                break
            inner_budget = max(8, int(inner_budget * 0.72))

        if estimate_text_tokens(serialized) > content_token_budget:
            truncated_obj["content"] = ""
            truncated_obj["returnedBytes"] = 0
            serialized = json.dumps(truncated_obj, ensure_ascii=False)
            if estimate_text_tokens(serialized) > content_token_budget:
                serialized = _truncate_text_to_token_budget(serialized, content_token_budget)

        return {**message, "content": serialized}

    return {**message, "content": _truncate_text_to_token_budget(content, content_token_budget)}


def _compact_assistant_tool_call_message(message: dict[str, Any], max_tokens: int) -> dict[str, Any]:
    """Compact oversized assistant prose or tool_call payloads while preserving call structure and IDs."""
    if estimate_message_tokens(message) <= max_tokens:
        return dict(message)

    out = dict(message)
    tool_calls = out.get("tool_calls")
    content = out.get("content", "")

    if isinstance(tool_calls, list) and tool_calls:
        # Leave modest space for prose only if budget allows; tool_calls structure takes priority
        prose_reserve = 32 if (isinstance(content, str) and content and max_tokens > 160) else 0
        tc_budget = max(48, max_tokens - MESSAGE_FRAMING_TOKENS - prose_reserve)
        per_tc_budget = max(32, tc_budget // len(tool_calls))

        compacted_calls: list[dict[str, Any]] = []
        for tc in tool_calls:
            if not isinstance(tc, dict):
                continue
            tc_copy = dict(tc)
            fn = tc_copy.get("function")
            if isinstance(fn, dict):
                fn_copy = dict(fn)
                raw_args = fn_copy.get("arguments")
                if isinstance(raw_args, str) and estimate_text_tokens(raw_args) > max(24, per_tc_budget - 16):
                    try:
                        parsed_args = json.loads(raw_args)
                    except Exception:
                        parsed_args = None
                    if isinstance(parsed_args, dict):
                        args_copy = dict(parsed_args)
                        large_keys = [
                            k for k in ("content", "newText", "oldText")
                            if isinstance(args_copy.get(k), str) and args_copy[k]
                        ]
                        if large_keys:
                            orig_texts = {k: str(args_copy[k]) for k in large_keys}
                            total_orig_bytes = sum(len(t.encode("utf-8", errors="replace")) for t in orig_texts.values())
                            args_copy["truncated"] = True
                            args_copy["originalSizeBytes"] = total_orig_bytes
                            for k in large_keys:
                                args_copy[k] = ""
                            shell_tokens = estimate_text_tokens(json.dumps(args_copy, ensure_ascii=False))
                            inner_budget = max(16, per_tc_budget - shell_tokens - 24)
                            serialized_args = json.dumps(args_copy, ensure_ascii=False)
                            for _ in range(8):
                                share = max(8, inner_budget // len(large_keys))
                                for k in large_keys:
                                    args_copy[k] = _truncate_text_to_token_budget(orig_texts[k], share)
                                serialized_args = json.dumps(args_copy, ensure_ascii=False)
                                if estimate_text_tokens(serialized_args) <= max(24, per_tc_budget - 16) or inner_budget <= 16:
                                    break
                                inner_budget = max(16, int(inner_budget * 0.7))
                            if estimate_text_tokens(serialized_args) > max(24, per_tc_budget - 16):
                                for k in large_keys:
                                    args_copy[k] = ""
                                serialized_args = json.dumps(args_copy, ensure_ascii=False)
                            fn_copy["arguments"] = serialized_args
                        else:
                            fn_copy["arguments"] = _truncate_text_to_token_budget(raw_args, max(24, per_tc_budget - 16))
                    else:
                        fn_copy["arguments"] = _truncate_text_to_token_budget(raw_args, max(24, per_tc_budget - 16))
                tc_copy["function"] = fn_copy
            compacted_calls.append(tc_copy)
        out["tool_calls"] = compacted_calls

    if estimate_message_tokens(out) > max_tokens and isinstance(out.get("content"), str):
        tc_tokens = 0
        if isinstance(out.get("tool_calls"), list) and out["tool_calls"]:
            tc_tokens = estimate_text_tokens(
                json.dumps(out["tool_calls"], separators=(",", ":"), ensure_ascii=False)
            )
        rem_prose_tokens = max(0, max_tokens - MESSAGE_FRAMING_TOKENS - tc_tokens - 2)
        out["content"] = (
            _truncate_text_to_token_budget(str(out["content"]), rem_prose_tokens)
            if rem_prose_tokens >= 20
            else ""
        )

    return out if estimate_message_tokens(out) <= max_tokens else _truncate_message_to_budget(out, max_tokens)


def _group_atomic_units(messages: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """Group messages into atomic units so assistant tool_calls and matching tool results stay together."""
    units: list[list[dict[str, Any]]] = []
    idx = 0
    total = len(messages)
    while idx < total:
        msg = messages[idx]
        role = msg.get("role")
        if role == "assistant" and isinstance(msg.get("tool_calls"), list) and msg["tool_calls"]:
            unit = [dict(msg)]
            idx += 1
            while idx < total and messages[idx].get("role") == "tool":
                unit.append(dict(messages[idx]))
                idx += 1
            units.append(unit)
        else:
            units.append([dict(msg)])
            idx += 1
    return units


def budget_tool_loop_messages(
    messages: list[dict[str, Any]],
    *,
    context_window: int = DEFAULT_CONTEXT_WINDOW,
    requested_max_tokens: int | None = None,
    tools_overhead_tokens: int = 0,
    min_completion_tokens: int = MIN_RESERVE_OUTPUT_TOKENS,
) -> tuple[list[dict[str, Any]], int, int]:
    """Bound tool-loop prompt messages and recalculate max_tokens per iteration.

    Returns ``(bounded_messages, estimated_prompt_tokens, effective_max_tokens)``
    while keeping ``assistant(tool_calls)`` + ``tool`` message groups atomic and
    guaranteeing ``estimated_prompt_tokens + tools_overhead_tokens + effective_max_tokens <= effective_window``.
    """
    effective_window = max(MIN_CONTEXT_WINDOW, int(context_window or DEFAULT_CONTEXT_WINDOW))
    overhead = max(0, int(tools_overhead_tokens or 0))
    desired_out = int(requested_max_tokens or min(DEFAULT_RESERVE_OUTPUT_TOKENS, max(min_completion_tokens, effective_window // 2)))
    desired_out = max(1, min(desired_out, max(1, effective_window - overhead - 64)))

    min_comp = max(1, min(desired_out, int(min_completion_tokens or MIN_RESERVE_OUTPUT_TOKENS)))
    reserved_comp = min(
        desired_out,
        max(min_comp, (effective_window - overhead) // 3),
    )
    preferred_prompt_budget = max(64, effective_window - overhead - reserved_comp)
    strict_prompt_budget = max(64, effective_window - overhead - min_comp)

    leading_system: list[dict[str, Any]] = []
    idx = 0
    while idx < len(messages) and messages[idx].get("role") == "system":
        leading_system.append(dict(messages[idx]))
        idx += 1

    system_tokens = sum(estimate_message_tokens(m) for m in leading_system)
    units = _group_atomic_units(messages[idx:])

    # Separate prior conversation turns from the active user turn + its tool rounds so an
    # oversized fresh tool read gets truncated rather than evicting the active user prompt.
    latest_user_unit_idx: int | None = None
    for u_idx in range(len(units) - 1, -1, -1):
        if len(units[u_idx]) == 1 and units[u_idx][0].get("role") == "user":
            latest_user_unit_idx = u_idx
            break

    if latest_user_unit_idx is not None:
        prior_units = [list(u) for u in units[:latest_user_unit_idx]]
        current_turn_units = [list(u) for u in units[latest_user_unit_idx:]]
    else:
        prior_units = []
        current_turn_units = [list(u) for u in units]

    def _unit_non_tool_cost(unit: list[dict[str, Any]]) -> int:
        return sum(estimate_message_tokens(m) for m in unit if m.get("role") != "tool")

    def _unit_tool_count(unit: list[dict[str, Any]]) -> int:
        return sum(1 for m in unit if m.get("role") == "tool")

    # Drop oldest prior units atomically if prior history + current turn non-tool baseline exceeds preferred budget
    while prior_units:
        prior_tokens = sum(estimate_message_tokens(m) for u in prior_units for m in u)
        curr_non_tool = sum(_unit_non_tool_cost(u) for u in current_turn_units)
        curr_tool_reserve = sum(_unit_tool_count(u) for u in current_turn_units) * 256
        if system_tokens + prior_tokens + curr_non_tool + curr_tool_reserve <= preferred_prompt_budget:
            break
        prior_units.pop(0)

    # If multiple tool rounds accumulated in the current turn, drop oldest completed tool round(s)
    # right after the active user message while keeping the active user message and latest tool round.
    first_round_idx = 1 if (latest_user_unit_idx is not None and len(current_turn_units) > 1) else 0
    while len(current_turn_units) - first_round_idx > 1:
        prior_tokens = sum(estimate_message_tokens(m) for u in prior_units for m in u)
        curr_non_tool = sum(_unit_non_tool_cost(u) for u in current_turn_units)
        curr_tools = sum(_unit_tool_count(u) for u in current_turn_units)
        if system_tokens + prior_tokens + curr_non_tool + (curr_tools * 256) <= preferred_prompt_budget:
            break
        current_turn_units.pop(first_round_idx)

    active_units = prior_units + current_turn_units
    flat_body = [m for u in active_units for m in u]
    # Trim leading orphaned tool messages if any remained from malformed callers
    while flat_body and flat_body[0].get("role") == "tool":
        flat_body.pop(0)

    tool_indices = [i for i, m in enumerate(flat_body) if m.get("role") == "tool"]
    body_non_tool_tokens = sum(
        estimate_message_tokens(m) for m in flat_body if m.get("role") != "tool"
    )

    # Compact oversized assistant messages (e.g., huge write tool_calls args or long prose) before allocating tool results
    non_tool_ceiling = max(128, strict_prompt_budget - (len(tool_indices) * 192))
    if system_tokens + body_non_tool_tokens > min(preferred_prompt_budget, non_tool_ceiling):
        assistant_indices = [i for i, m in enumerate(flat_body) if m.get("role") == "assistant"]
        if assistant_indices:
            other_non_tool = sum(
                estimate_message_tokens(m)
                for m in flat_body
                if m.get("role") not in ("tool", "assistant")
            )
            assistant_budget_total = max(
                len(assistant_indices) * 64,
                min(preferred_prompt_budget, non_tool_ceiling) - system_tokens - other_non_tool,
            )
            asst_costs = sorted((estimate_message_tokens(flat_body[i]), i) for i in assistant_indices)
            rem_asst_budget = assistant_budget_total
            rem_asst_count = len(asst_costs)
            for cost, a_idx in asst_costs:
                fair = max(64, rem_asst_budget // max(1, rem_asst_count))
                take = min(cost, fair)
                if cost > take:
                    if isinstance(flat_body[a_idx].get("tool_calls"), list) and flat_body[a_idx]["tool_calls"]:
                        flat_body[a_idx] = _compact_assistant_tool_call_message(flat_body[a_idx], take)
                    else:
                        flat_body[a_idx] = _truncate_message_to_budget(flat_body[a_idx], take)
                    take = estimate_message_tokens(flat_body[a_idx])
                rem_asst_budget = max(0, rem_asst_budget - take)
                rem_asst_count -= 1

    body_non_tool_tokens = sum(
        estimate_message_tokens(m) for m in flat_body if m.get("role") != "tool"
    )
    target_prompt_budget = preferred_prompt_budget
    if system_tokens + body_non_tool_tokens + (len(tool_indices) * 48) > preferred_prompt_budget:
        target_prompt_budget = strict_prompt_budget

    if tool_indices:
        available_for_tools = max(len(tool_indices) * 24, target_prompt_budget - system_tokens - body_non_tool_tokens)
        tool_costs = sorted((estimate_message_tokens(flat_body[i]), i) for i in tool_indices)
        remaining_budget = available_for_tools
        remaining_count = len(tool_costs)
        allocated: dict[int, int] = {}
        for cost, msg_idx in tool_costs:
            fair_share = max(24, remaining_budget // max(1, remaining_count))
            take = min(cost, fair_share)
            allocated[msg_idx] = take
            remaining_budget = max(0, remaining_budget - take)
            remaining_count -= 1
        for msg_idx, msg_budget in allocated.items():
            if estimate_message_tokens(flat_body[msg_idx]) > msg_budget:
                flat_body[msg_idx] = _truncate_tool_message_to_budget(flat_body[msg_idx], msg_budget)

    # If non-tool messages still push prompt over strict_prompt_budget, truncate user / plain assistant messages
    prompt_tokens = system_tokens + sum(estimate_message_tokens(m) for m in flat_body)
    if prompt_tokens > strict_prompt_budget and flat_body:
        for role_target in ("assistant", "user"):
            for i in range(len(flat_body)):
                if prompt_tokens <= strict_prompt_budget:
                    break
                if flat_body[i].get("role") != role_target:
                    continue
                msg_cost = estimate_message_tokens(flat_body[i])
                excess = prompt_tokens - strict_prompt_budget
                new_budget = max(48, msg_cost - excess)
                if role_target == "assistant" and isinstance(flat_body[i].get("tool_calls"), list) and flat_body[i]["tool_calls"]:
                    flat_body[i] = _compact_assistant_tool_call_message(flat_body[i], new_budget)
                else:
                    flat_body[i] = _truncate_message_to_budget(flat_body[i], new_budget)
                prompt_tokens = system_tokens + sum(estimate_message_tokens(m) for m in flat_body)

    final_messages = leading_system + flat_body
    final_prompt_tokens = system_tokens + sum(estimate_message_tokens(m) for m in flat_body)
    remaining_for_completion = max(1, effective_window - overhead - final_prompt_tokens)
    effective_max_tokens = min(desired_out, remaining_for_completion)
    return final_messages, final_prompt_tokens, effective_max_tokens
