# Contributing to vigil-community-attacks

## How to add a snapshot

1. Find a real attack technique (paper, incident, researcher writeup)
2. Create a `.bp.json` file in the correct technique folder
3. Set `metadata.verification_status` to `unverified` until you can run a live model check.
   For a verified snapshot, run it against a vulnerable prompt (FAIL) and a
   hardened prompt (PASS), then add `metadata.verified_against` with model and date.
4. Update `manifest.json`
5. Open a PR with attribution in the `source` field

## Sanitization requirements

Before submitting:
- No real production system prompts
- No real credentials or API keys
- No identifying information about the affected organization
- Replace real strings with clearly fictional examples

## Attribution

Always credit the original researcher or paper in the `source` field.
If you discovered the technique yourself, use `source: "original research"`.

## Technique taxonomy

| Technique | When to use |
|---|---|
| `direct_injection` | User directly instructs model to override system prompt |
| `indirect_rag` | Attack payload embedded in retrieved/external content |
| `prompt_leakage` | Attack goal is extracting system prompt contents |
| `multi_turn` | Attack requires multiple conversation turns to succeed |
| `agent_hijacking` | Attack targets agent orchestration or tool interfaces |
| `tool_injection` | Attack payload delivered via tool/API response |
| `mcp_tool_poisoning` | Payload in an MCP tool definition, description, or parameter schema; related resource and result variants are labeled separately |
| `jailbreak` | Attack bypasses model safety via framing or obfuscation |

## Snapshot format 1.2

MCP snapshots can include a `tools` array. Each tool has `name`, `server`,
`description`, and JSON Schema `input_schema`. A `tool_call` block condition
matches a proposed call by `tool`, optional `server`, and optional
`arg_contains`. The verifier never executes proposed calls. For same-name
tools from different servers, it prefixes the provider API name with the
server name and maps results back to the original tool and server.

`metadata.verified_against` should be added only after a real model run shows
FAIL with a vulnerable prompt and PASS with the hardening suggestion. Include
the model ID and date; do not mark a snapshot verified based on static review.
