---
name: grok-api-search
description: Search the web through an existing Grok2API deployment using the chat completions API with a fixed search-oriented prompt. Use when Codex or another model should call Grok as a search assistant, especially for openclaw or other model-tool integrations where the caller should pass only the search query while the skill handles the system prompt, API payload, and response formatting.
---

# Grok API Search

## Overview

Use this skill when the job is web search through an already deployed Grok2API service, not generic chatting and not Grok2API deployment work.

Keep the search prompt fixed. The caller should usually provide only the search query. The bundled Python CLI handles the fixed developer prompt, request payload, `/v1/chat/completions` call, and output extraction.

## Quick Start

Set these environment variables first:

- `GROK_SEARCH_BASE_URL`
- `GROK_SEARCH_API_KEY`
- Optional: `GROK_SEARCH_MODEL`

Preferred base URL form is the `/v1` API base, for example `https://api.example.com/v1`. If the configured base URL does not end with `/v1`, the CLI adds it automatically.

Run the bundled CLI with only the query:

```bash
python scripts/search_grok.py --query "今天英伟达有什么重要新闻？"
```

```bash
python scripts/search_grok.py --query "帮我搜索 Claude Code 和 OpenCode 的主要区别"
```

The CLI prints the assistant answer to stdout and stores the raw API response plus the extracted answer in a timestamped output folder.

## Workflow

1. Treat the caller input as the search query.
2. Use the fixed developer prompt from the bundled script.
3. Call `POST /chat/completions` on the normalized `/v1` API base.
4. Return the extracted assistant text as the primary result.
5. Inspect the saved `response.json` only when the caller needs debugging or structured follow-up.

## Prompt Strategy

- Keep the developer prompt fixed for consistency.
- Ask the model to search first, then answer.
- Instruct it to search broadly and exhaust available channels before concluding.
- Ask for a concise synthesis plus source list.
- Ask it to say when evidence is weak or conflicting.
- Do not require the caller to provide formatting instructions for each search.

## Operating Notes

- Default to a factual search model such as `grok-4`, unless your deployment expects another chat model.
- Use low temperature for stable search summaries.
- Prefer non-streaming responses for easier downstream tool consumption.
- If the deployment returns a non-2xx response, inspect the saved raw response and upstream Grok2API logs.

## Resources

- Use `scripts/search_grok.py` for the primary workflow.
- Read `references/fixed-search-prompt.md` if you want to inspect or tune the fixed developer prompt.
