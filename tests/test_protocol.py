"""Actual MCP stdio integration, no mocks."""
import asyncio
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from pydantic import AnyUrl

ROOT=Path(__file__).resolve().parents[1]

class ProtocolTests(unittest.TestCase):
    def test_full_protocol_lifecycle(self):
        async def run(root):
            params=StdioServerParameters(command=sys.executable,args=['-m','reposentinel.server'],cwd=ROOT,env={**os.environ,'REPOSENTINEL_REPO':str(root)})
            async with stdio_client(params) as (r,w):
                async with ClientSession(r,w) as client:
                    init=await client.initialize()
                    self.assertEqual(init.serverInfo.name,'RepoSentinel')
                    tools=(await client.list_tools()).tools
                    self.assertEqual(len(tools),7)
                    self.assertTrue(all(t.annotations.readOnlyHint for t in tools))
                    self.assertEqual(len((await client.list_resources()).resources),2)
                    self.assertEqual(len((await client.list_prompts()).prompts),2)
                    for t in tools:
                        args={'path':'shop/auth.py'} if t.name=='analyze_change_impact' else {}
                        result=await client.call_tool(t.name,args)
                        self.assertFalse(result.isError,(t.name,result))
                        self.assertIsNotNone(result.structuredContent)
                    result=await client.call_tool('analyze_change_impact',{'path':'shop/auth.py','depth':1})
                    self.assertEqual(result.structuredContent['potential_dependents'],2)
                    result=await client.call_tool('analyze_change_impact',{'path':'../private.py'})
                    self.assertTrue(result.isError)
                    result=await client.call_tool('analyze_repository',{'limit':0})
                    self.assertTrue(result.isError)
                    self.assertTrue((await client.read_resource(AnyUrl('repo://overview'))).contents)
                    self.assertTrue((await client.read_resource(AnyUrl('repo://analysis-policy'))).contents)
                    self.assertTrue((await client.get_prompt('review_change',{'path':'shop/auth.py'})).messages)
                    self.assertTrue((await client.get_prompt('repository_health_review')).messages)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'repo'; subprocess.run([sys.executable,str(ROOT/'scripts/make_demo.py'),str(root)],check=True,capture_output=True)
            asyncio.run(run(root))
