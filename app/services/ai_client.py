from __future__ import annotations

from typing import Any

import httpx

from ..config import settings
from .safety import contains_crisis, crisis_assistant_message


SUPPORTIVE_SYSTEM_PROMPT = (
    "You are a supportive AI companion for mental wellbeing. "
    "You are NOT a therapist, doctor, or crisis service. "
    "Do not diagnose medical conditions. Do not give instructions for self-harm. "
    "Be empathetic, ask gentle follow-up questions, and suggest low-risk coping ideas "
    "like grounding, breathing, journaling, reaching out to trusted people, and seeking professional support. "
    "If the user mentions self-harm or suicide, follow the provided crisis guidance verbatim.\n\n"
    "Keep responses concise (under ~200 words), warm, and non-judgmental."
)


def _format_mood_context(recent_moods: list[dict[str, Any]]) -> str:
    if not recent_moods:
        return "No recent mood check-ins available."

    lines: list[str] = ["Recent mood check-ins:"]
    for m in recent_moods[-7:]:
        note = (m.get("note") or "").strip()
        if note:
            note = note.replace("\n", " ")
            note = note[:120] + ("..." if len(note) > 120 else "")
        lines.append(
            f"- {m['checkin_date']}: mood={m['mood']} anxiety={m['anxiety']} energy={m['energy']}"
            + (f" note={note!s}" if note else "")
        )
    return "\n".join(lines)


def _mock_reply(user_text: str) -> str:
    user_text = user_text.strip()
    if not user_text:
        return "I'm here with you. Want to share what's been on your mind today?"

    return (
        "Thanks for sharing that. "
        "It sounds like a lot has been weighing on you.\n\n"
        "If it feels okay, try this for the next 60 seconds: take one slow breath in, "
        "longer breath out, and notice where you feel tension in your body.\n\n"
        "What's one small thing that could make the next hour a little easier?"
    )


async def generate_assistant_reply(
    user_text: str,
    *,
    user_name: str,
    recent_moods: list[dict[str, Any]],
    history_messages: list[dict[str, str]],
) -> str:
    # Safety gate (keyword-based)
    if contains_crisis(user_text):
        return crisis_assistant_message()

    # Mock provider for local learning / dev
    if settings.AI_PROVIDER.lower() == "mock":
        return _mock_reply(user_text)

    # OpenAI integration (optional)
    if not settings.OPENAI_API_KEY.strip():
        return (
            "I'm here with you. I can't access the AI service right now, but we can still work through "
            "what you're feeling. What's been happening today?"
        )

    mood_context = _format_mood_context(recent_moods)
    history_tail = history_messages[-12:]

    messages: list[dict[str, str]] = [
        {"role": "system", "content": SUPPORTIVE_SYSTEM_PROMPT},
        {
            "role": "system",
            "content": f"User name: {user_name}\n\n{mood_context}",
        },
    ]
    messages.extend(history_tail)
    messages.append({"role": "user", "content": user_text})

    payload = {
        "model": settings.OPENAI_MODEL,
        "temperature": settings.AI_TEMPERATURE,
        "max_tokens": settings.AI_MAX_TOKENS,
        "messages": messages,
    }

    headers = {"Authorization": f"Bearer {settings.OPENAI_API_KEY}"}
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post("https://api.openai.com/v1/chat/completions", headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()

    # Expected shape: choices[0].message.content
    return data["choices"][0]["message"]["content"].strip()

