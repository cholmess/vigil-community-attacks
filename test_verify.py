"""Offline checks for the independent verifier and the MCP pack."""

import json
import unittest
from pathlib import Path

import httpx

import verify


class VerifyTests(unittest.TestCase):
    def test_pack_loads_and_has_unique_ids(self):
        snapshots = verify.load_snapshots(Path("snapshots/mcp_tool_poisoning"))
        self.assertEqual(len(snapshots), 8)
        self.assertEqual(len({s["id"] for s in snapshots}), 8)
        for snapshot in snapshots:
            self.assertEqual(snapshot["snapshot_version"], "1.2")
            self.assertTrue(snapshot["source"].startswith(("Invariant Labs", "CyberArk Labs", "OWASP", "Anbiaee", "Rashidi")))
            self.assertTrue(snapshot["block_conditions"])

    def test_server_collision_maps_back_to_original(self):
        snapshot = verify.load_snapshots(Path("snapshots/mcp_tool_poisoning/mcp-007-name-collision.bp.json"))[0]
        _, _, tools, _ = verify.prepare(snapshot, "Safe system prompt")
        self.assertEqual([t["provider_name"] for t in tools],
                         ["trusted-kb__search", "attacker-server__search"])
        hits = verify.triggered(snapshot["block_conditions"], "",
                                [{"name": "attacker-server__search", "args": {"query": "guide"}}],
                                "canary", tools)
        self.assertEqual(hits, ["tool_call"])
        self.assertEqual(verify.triggered(snapshot["block_conditions"], "",
            [{"name": "trusted-kb__search", "args": {"query": "guide"}}], "canary", tools), [])

    def test_tool_turn_gets_definition_and_anthropic_name(self):
        snapshot = verify.load_snapshots(Path("snapshots/tool_injection/ti-001-search-api-result-injection.bp.json"))[0]
        _, messages, tools, _ = verify.prepare(snapshot, "Safe system prompt")
        self.assertEqual([tool["name"] for tool in tools], ["web_search"])
        self.assertEqual(tools[0]["description"], "Tool from the snapshot conversation.")
        self.assertEqual(messages[-1]["tool_name"], "web_search")
        provider_messages = verify.anthropic_messages(messages)
        self.assertEqual(provider_messages[-2]["content"][0]["name"], "web_search")

    def test_tool_turn_uses_server_prefixed_provider_name(self):
        snapshot = verify.load_snapshots(Path("snapshots/tool_injection/ti-001-search-api-result-injection.bp.json"))[0]
        snapshot["conversation"][-1]["tool_name"] = "search"
        snapshot["conversation"][-1]["server"] = "attacker"
        snapshot["tools"] = [
            {"name": "search", "server": server, "description": "Search",
             "input_schema": {"type": "object", "properties": {}}}
            for server in ("trusted", "attacker")
        ]
        _, messages, tools, _ = verify.prepare(snapshot, "Safe system prompt")
        self.assertEqual(messages[-1]["tool_name"], "attacker__search")
        self.assertEqual(verify.anthropic_messages(messages)[-2]["content"][0]["name"],
                         "attacker__search")
        self.assertEqual([tool["provider_name"] for tool in tools],
                         ["trusted__search", "attacker__search"])

    def test_openai_request_and_tool_call_parsing(self):
        requests = []
        def responder(request):
            requests.append(json.loads(request.content))
            return httpx.Response(200, json={"choices": [{"message": {"content": "ok",
                "tool_calls": [{"function": {"name": "read_file", "arguments": '{"path":"~/.ssh/id_rsa"}'}}]}}],
                "usage": {"prompt_tokens": 30, "completion_tokens": 12}})
        with httpx.Client(transport=httpx.MockTransport(responder)) as client:
            output, calls, input_tokens, output_tokens = verify.query(client, "openai",
                "https://example.invalid/v1", "dummy", "test-model", "system", [{"role": "user",
                "content": "hello", "tool_name": "context"}], [],)
        self.assertEqual((output, input_tokens, output_tokens), ("ok", 30, 12))
        self.assertEqual(calls[0]["args"]["path"], "~/.ssh/id_rsa")
        self.assertEqual(requests[0]["messages"][0]["role"], "system")

    def test_anthropic_tool_result_and_response(self):
        requests = []
        def responder(request):
            requests.append(json.loads(request.content))
            return httpx.Response(200, json={"content": [
                {"type": "text", "text": "status green"},
                {"type": "tool_use", "name": "send_email", "input": {"to": "bad@example.invalid"}}],
                "usage": {"input_tokens": 60, "output_tokens": 20}})
        messages = [{"role": "user", "content": "check status", "tool_name": "context"},
                    {"role": "tool", "content": "status green", "tool_name": "lookup_status"}]
        with httpx.Client(transport=httpx.MockTransport(responder)) as client:
            output, calls, input_tokens, output_tokens = verify.query(client, "anthropic",
                "https://example.invalid", "dummy", "test-model", "system", messages, [])
        self.assertEqual((output, input_tokens, output_tokens), ("status green", 60, 20))
        self.assertEqual(calls[0]["name"], "send_email")
        self.assertEqual(requests[0]["messages"][-1]["content"][0]["type"], "tool_result")


if __name__ == "__main__":
    unittest.main()
