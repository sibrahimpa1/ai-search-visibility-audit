"""Live mode (SIGHTLINE_LIVE=1 and ANTHROPIC_API_KEY): Claude drafts meta descriptions, alt text and
content briefs from the page's own text. The same checks in fixes.check_draft decide whether a
draft is offered. The demo and the tests replay recorded.json instead."""
import json
import os

MODEL = "claude-opus-5-5"
SCHEMA = {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"], "additionalProperties": False}
ASK = {"description": "Write a meta description (70-160 characters) for this page. Use only facts stated in the page text.",
       "alt": "Write alt text (under 125 characters) for this image, from the page context.",
       "brief": "Write a short content brief that would make this page worth citing. Use only facts in the page text; say 'to verify' for anything else."}


def draft(kind, page_text, extra=""):
    if os.environ.get("SIGHTLINE_LIVE") != "1":
        raise RuntimeError("live mode is off; set SIGHTLINE_LIVE=1 and ANTHROPIC_API_KEY")
    import anthropic
    client = anthropic.Anthropic()
    msg = client.beta.messages.create(
        model=MODEL, max_tokens=800, betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": f"{ASK[kind]}\n{extra}\n\nPAGE TEXT:\n{page_text[:6000]}"}])
    return json.loads(next(b.text for b in msg.content if b.type == "text"))["text"]
