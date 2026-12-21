import asyncio
import json
import sys
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from lab import diagnostics as d
from lab.archive import ask, retrieve
from lab.local import LAB, ROOT


class LabTests(TestCase):
    def test_stdio(self):
        async def run():
            params = StdioServerParameters(
                command=sys.executable, args=["-m", "lab.server"], cwd=ROOT
            )
            async with stdio_client(params) as (reader, writer):
                async with ClientSession(reader, writer) as client:
                    await client.initialize()
                    tools = (await client.list_tools()).tools
                    self.assertEqual(len(tools), 6)
                    self.assertTrue(all(t.annotations.readOnlyHint for t in tools))
                    result = await client.call_tool(
                        "ask_archive", {"question": "Annual dividends?"}
                    )
                    self.assertFalse(result.isError)
                    self.assertIn("No supporting note", result.content[0].text)

        asyncio.run(run())

    def test_search(self):
        for key, q, expected in json.loads((LAB / "questions.json").read_text()):
            hits = retrieve(q)
            self.assertEqual(hits[0]["id"] if hits else None, expected, key)

    @patch(
        "lab.archive.generate", return_value={"text": "7|Revenue rose by a billion."}
    )
    def test_bad_citation(self, _):
        result = ask("Leadership handover")
        self.assertFalse(result["generated"])
        self.assertIn(result["sources"][0]["quote"], result["answer"])
        self.assertNotIn("billion", result["answer"])

    @patch("lab.diagnostics.github")
    def test_pull_to_job(self, api):
        api.side_effect = [
            {"head": {"sha": "a"}, "merge_commit_sha": "b", "html_url": "pr"},
            [{"filename": "a.py"}],
            {"workflow_runs": []},
            {"workflow_runs": [{"id": 22}]},
            {
                "jobs": [
                    dict(
                        id=45,
                        name="test",
                        html_url="link",
                        conclusion="failure",
                        steps=[dict(name="test api", conclusion="failure")],
                    )
                ]
            },
        ]
        run = d.trace_pr(3)["runs"][0]
        self.assertEqual(d.failed_steps(run["id"])[0]["steps"], ["test api"])
        with self.assertRaises(ValueError):
            d.trace_pr(-1)

    @patch("lab.diagnostics.github")
    def test_failure_before_jobs_start(self, api):
        api.side_effect = [{"jobs": []}, {"html_url": "run", "conclusion": "failure"}]
        self.assertIn("YAML", d.failed_steps(42)[0]["hint"])

    @patch("lab.diagnostics.subprocess.run")
    def test_docker(self, run):
        run.side_effect = [
            SimpleNamespace(stdout="exited exit=1"),
            SimpleNamespace(stdout="failure\nAPI_KEY=secret\nBearer testtoken"),
        ]
        result = d.container_logs(10)
        self.assertIn("failure", result["untrusted_log"])
        self.assertNotIn("secret", str(result))
        self.assertNotIn("testtoken", str(result))
        self.assertEqual(run.call_args.args[0][-1], d.CONTAINER)
        with self.assertRaises(ValueError):
            d.container_logs(1000)
