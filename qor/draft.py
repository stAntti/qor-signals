"""First-message drafts. A human reads and sends them; nothing goes out automatically.

With ANTHROPIC_API_KEY set, Claude writes the draft from the facts we collected.
Every number in a Claude draft must appear in those facts; otherwise the draft
goes back for a rewrite, and after a second miss we fall back to the template.
"""
import os
import re

from .http import HttpError, request_json

NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def numbers_in(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in NUM.findall(text)}


def facts_text(item: dict) -> str:
    s = item["signals"]
    lines = [f"Project: {s.get('name')} ({s.get('symbol')}) on Solana"]
    lines += [f"- {h.get('say') or h['reason']}" for h in item["hits"]]
    return "\n".join(lines)


def template_draft(item: dict, offer: dict) -> str:
    s = item["signals"]
    said = [h["say"] for h in item["hits"] if h.get("say")][:2]
    name = s.get("name") or s.get("symbol")
    return (f"Hi {name} team,\n\n"
            f"{' '.join(said)}\n\n"
            f"{offer['pitch'].strip()}\n\n{offer['cta']}")


def _claude(prompt: str, model: str, key: str) -> str:
    resp = request_json(
        "https://api.anthropic.com/v1/messages",
        headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
        payload={"model": model, "max_tokens": 400,
                 "messages": [{"role": "user", "content": prompt}]},
        retries=2, timeout=60)
    return "".join(b.get("text", "") for b in resp.get("content", []) if b.get("type") == "text").strip()


PROMPT = """You write a first direct message (X or Telegram) from {seller} to a new Solana project.

Facts you may use (collected today from CoinGecko and Solana RPC):
{facts}

What we offer: {pitch}
Close with: {cta}

Rules:
- Under 90 words, plain English, no hype words, no emojis, no subject line.
- Lead with the one fact that makes this message relevant today.
- Use only numbers that appear in the facts above, written the same way. Do not invent any other number.
- Output only the message text.{retry}"""


def make_draft(item: dict, offer: dict) -> tuple[str, str]:
    """Return (draft, source) where source is 'claude' or 'template'."""
    key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not key:
        return template_draft(item, offer), "template"
    model = os.environ.get("QOR_LLM_MODEL", "claude-sonnet-5-5")
    facts = facts_text(item)
    allowed = numbers_in(facts + " " + offer["pitch"] + " " + offer["cta"])
    retry = ""
    for _ in range(2):
        try:
            text = _claude(PROMPT.format(seller=offer["seller"], facts=facts,
                                         pitch=offer["pitch"].strip(), cta=offer["cta"],
                                         retry=retry), model, key)
        except (HttpError, OSError):
            break
        invented = numbers_in(text) - allowed
        if text and not invented:
            return text, "claude"
        retry = ("\n\nYour previous draft used numbers not in the facts: "
                 + ", ".join(sorted(invented)) + ". Rewrite it without them.")
    return template_draft(item, offer), "template"
