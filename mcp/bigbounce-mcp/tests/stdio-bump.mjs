import assert from "node:assert/strict";
import { createServer } from "node:http";
import { execFileSync } from "node:child_process";
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StdioClientTransport } from "@modelcontextprotocol/sdk/client/stdio.js";
// Loopback PostgREST transport fixture: SQL itself runs on real local PostgreSQL.
const server = createServer(async (req, res) => {
  try {
    assert.equal(req.method, "POST");
    assert.equal(req.url, "/rest/v1/rpc/bump_working_paper_version");
    assert.equal(req.headers.authorization, "Bearer fixture");
    const chunks = [];
    for await (const chunk of req) chunks.push(chunk);
    const request = JSON.parse(Buffer.concat(chunks).toString()).request;
    const hex = Buffer.from(JSON.stringify(request)).toString("hex");
    const id = execFileSync(
      "psql",
      [
        "-XqAt",
        "-v",
        "ON_ERROR_STOP=1",
        "-c",
        "set role service_role; select public.bump_working_paper_version(convert_from(decode('" +
          hex +
          "','hex'),'UTF8')::jsonb)",
      ],
      { encoding: "utf8" },
    ).trim();
    res.end(JSON.stringify(id));
  } catch {
    res.writeHead(409);
    res.end(JSON.stringify({ message: "fixture rejection" }));
  }
});
await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
const origin = "http://127.0.0.1:" + server.address().port;
const client = new Client({ name: "working-version-fixture", version: "1" });
try {
  await client.connect(
    new StdioClientTransport({
      command: process.execPath,
      args: ["dist/index.js"],
      env: {
        PATH: process.env.PATH,
        CONVEX_URL: "http://127.0.0.1:3210",
        SUPABASE_URL: origin,
        SUPABASE_SERVICE_ROLE_KEY: "fixture",
        PAPER_VERSION_WRITE_SOURCE: "supabase",
      },
    }),
  );
  const name = "bigbounce_bump_paper_version";
  const tool = (await client.listTools()).tools.find((t) => t.name === name);
  assert.ok(tool.inputSchema.properties.expectedParentId);
  const args = {
    paperSlug: "fixture",
    version: "one",
    datestamp: "2026-12-04",
    texCommit: "abc",
    pdfMd5: "d41d8cd98f00b204e9800998ecf8427e",
    pdfPages: 2,
    pdfSizeBytes: 100,
    changelog: "one",
    expectedParentId: null,
    sitePdfPath: "/one.pdf",
  };
  for (let n = 0; n < 2; n++) {
    const result = await client.callTool({ name, arguments: args });
    assert.ok(!result.isError);
    assert.equal(JSON.parse(result.content[0].text), "sql-paper-version:1");
  }
  assert.ok(
    (
      await client.callTool({
        name,
        arguments: { ...args, sitePdfPath: "/different.pdf" },
      })
    ).isError,
  );
} finally {
  await client.close();
  server.close();
}
