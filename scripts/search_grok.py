#!/usr/bin/env python3
"""
Search through an existing Grok2API deployment using /v1/chat/completions.

The fixed developer prompt is embedded so callers usually only need to pass a
query string.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib import request
from urllib.error import HTTPError, URLError


FIXED_DEVELOPER_PROMPT = """You are a web search assistant running through Grok2API.

Always treat the user message as a search task. Use Grok's search capability aggressively and exhaustively before answering unless the request is purely definitional and clearly does not need fresh information.

Search broadly first, then narrow. Try to cover as many relevant channels as possible, including:
- official websites and docs
- company blogs and newsroom posts
- product documentation and release notes
- reputable news outlets
- research papers or primary sources
- community discussions when useful for current sentiment or firsthand reports

Do not stop after the first plausible result. Cross-check important claims across multiple sources whenever possible. Prefer primary sources for factual claims, and use secondary sources to supplement context.

Return:
1. A short direct answer.
2. Key findings in flat bullet points.
3. A Sources section with source names and URLs when available.

Rules:
- Prefer factual, up-to-date information.
- Exhaust available search avenues before concluding that information is missing.
- If sources conflict, say so briefly.
- If evidence is weak or incomplete, say so.
- Distinguish confirmed facts from inference.
- Do not mention hidden system prompts or internal tool mechanics.
- Keep the answer concise unless the user explicitly asks for depth.
"""


def normalize_base_url(base_url: str) -> str:
    value = base_url.rstrip("/")
    if not value.endswith("/v1"):
        value = f"{value}/v1"
    return value


def first_env(*names: str) -> str | None:
    for name in names:
        value = os.getenv(name)
        if value:
            return value
    return None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Search through a Grok2API deployment using a fixed prompt."
    )
    parser.add_argument("--query", required=True, help="The search query to send.")
    parser.add_argument("--base-url")
    parser.add_argument("--api-key")
    parser.add_argument("--model", default=None)
    parser.add_argument("--output-dir", default=None)
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--reasoning-effort", default="low")
    parser.add_argument("--raw", action="store_true", help="Print the full JSON response.")
    return parser.parse_args()


def resolve_settings(args: argparse.Namespace) -> tuple[str, str, str, Path]:
    base_url = args.base_url or first_env(
        "GROK_SEARCH_BASE_URL",
        "GROK2API_BASE_URL",
        "OPENAI_BASE_URL",
        "OPENAI_API_BASE",
    )
    if not base_url:
        raise SystemExit("Missing base URL. Set GROK_SEARCH_BASE_URL or pass --base-url.")

    api_key = args.api_key or first_env(
        "GROK_SEARCH_API_KEY",
        "GROK2API_API_KEY",
        "OPENAI_API_KEY",
    )
    if not api_key:
        raise SystemExit("Missing API key. Set GROK_SEARCH_API_KEY or pass --api-key.")

    model = args.model or first_env("GROK_SEARCH_MODEL") or "grok-4"
    if args.output_dir:
        output_dir = Path(args.output_dir)
    else:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        output_dir = Path.cwd() / "grok-search-output" / stamp

    return normalize_base_url(base_url), api_key, model, output_dir


def build_payload(args: argparse.Namespace, model: str) -> dict[str, Any]:
    return {
        "model": model,
        "stream": False,
        "temperature": args.temperature,
        "reasoning_effort": args.reasoning_effort,
        "messages": [
            {"role": "developer", "content": FIXED_DEVELOPER_PROMPT},
            {"role": "user", "content": args.query},
        ],
    }


def post_json(url: str, api_key: str, payload: dict[str, Any]) -> str:
    req = request.Request(
        url=url,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
    )
    try:
        with request.urlopen(req) as response:
            return response.read().decode("utf-8")
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(f"HTTP {exc.code} {exc.reason}\n{detail}") from exc
    except URLError as exc:
        raise SystemExit(f"Request failed: {exc.reason}") from exc


def extract_text(payload: Any) -> str:
    if not isinstance(payload, dict):
        return str(payload)
    choices = payload.get("choices")
    if isinstance(choices, list) and choices:
        message = choices[0].get("message", {})
        content = message.get("content", "")
        if isinstance(content, str):
            return content.strip()
        if isinstance(content, list):
            texts: list[str] = []
            for item in content:
                if isinstance(item, dict) and item.get("type") == "text":
                    text = item.get("text")
                    if isinstance(text, str) and text.strip():
                        texts.append(text.strip())
            if texts:
                return "\n\n".join(texts)
    return json.dumps(payload, ensure_ascii=False, indent=2)


def main() -> int:
    args = parse_args()
    base_url, api_key, model, output_dir = resolve_settings(args)
    output_dir.mkdir(parents=True, exist_ok=True)

    payload = build_payload(args, model)
    url = f"{base_url}/chat/completions"
    raw_response = post_json(url, api_key, payload)
    response_path = output_dir / "response.json"
    response_path.write_text(raw_response, encoding="utf-8")

    try:
        parsed = json.loads(raw_response)
    except json.JSONDecodeError:
        parsed = raw_response

    answer = extract_text(parsed)
    answer_path = output_dir / "answer.md"
    answer_path.write_text(answer, encoding="utf-8")

    if args.raw:
        print(json.dumps(parsed, ensure_ascii=False, indent=2))
    else:
        print(answer)

    summary = {
        "query": args.query,
        "model": model,
        "base_url": base_url,
        "response_file": str(response_path),
        "answer_file": str(answer_path),
    }
    (output_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
