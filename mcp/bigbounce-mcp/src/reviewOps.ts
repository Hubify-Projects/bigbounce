type Args = Record<string, unknown>;
export async function reviewOperation(
  operation: string,
  args: Args,
  legacy: () => Promise<unknown>,
) {
  const provider = process.env.REVIEW_OPERATION_SOURCE ?? "convex";
  if (provider === "convex") {
    if (
      "expectedRevision" in args ||
      (operation === "findings" && "findingId" in args)
    )
      throw new Error(
        "Revision and finding lookup require staged SQL review operations",
      );
    return legacy();
  }
  if (
    provider !== "supabase" ||
    process.env.PAPER_VERSION_WRITE_SOURCE !== "supabase"
  )
    throw new Error("Review SQL requires both staged SQL providers");
  const base = process.env.SUPABASE_URL,
    jwt = process.env.REVIEW_OPERATOR_JWT,
    key = process.env.SUPABASE_ANON_KEY;
  if (!base || !jwt || !key)
    throw new Error("Missing scoped review operator credentials");
  const url = new URL("/rest/v1/rpc/stage_review_operation", base);
  if (
    url.protocol !== "https:" &&
    !(
      url.protocol === "http:" &&
      ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname)
    )
  )
    throw new Error("Invalid review operator origin");
  const res = await fetch(url, {
    method: "POST",
    redirect: "error",
    headers: {
      apikey: key,
      Authorization: "Bearer " + jwt,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ operation, args }),
  });
  if (!res.ok)
    throw new Error(
      "Review operation rejected (" +
        res.status +
        "); read the current revision before retrying",
    );
  const value = await res.json();
  if (operation === "findings" || operation === "caveats") {
    if (!Array.isArray(value)) throw new Error("Invalid review readback");
  } else if (["create_round", "create_finding", "upsert_caveat"].includes(operation)) {
    if (typeof value !== "string" || !value.trim()) throw new Error("Invalid review ID");
  } else if (value !== null) throw new Error("Invalid review receipt");
  return value;
}

// SQL-only intake. No fallback to a legacy mutation on a provider mismatch.
function intakeTool(
  operation: string,
  description: string,
  fields: string[],
  extra: Record<string, object> = {},
) {
  const required = ["paperSlug", ...fields];
  return {
    name: "bigbounce_" + operation,
    description,
    inputSchema: {
      type: "object",
      additionalProperties: false,
      properties: {
        ...Object.fromEntries(required.map(k => [k, { type: "string", minLength: 1 }])),
        ...extra,
      },
      required,
    },
    handler: (args: Args) => reviewOperation(operation, args, async () => {
      throw new Error("Intake requires staged Supabase review operations");
    }),
  };
}

export const intakeTools = [
  intakeTool("create_round", "Record a review for a registered paper version. Returns round ID. Does not contact reviewers or launch compute.",
    ["paperVersionReviewed", "roundLabel", "source", "vendors", "pdfSha256"], {
      paperVersionId: { type: "string", pattern: "^[1-9][0-9]{0,18}$", description: "Exact archived row ID for duplicate version and digest pairs." },
      pdfSha256: { type: "string", pattern: "^[0-9a-f]{64}$" },
      source: { enum: ["openrouter", "direct", "subagent", "houston-external"] },
      vendors: { type: "array", minItems: 1, items: { type: "string", minLength: 1 } },
    }),
  intakeTool("complete_round", "Finish recording findings. New findings are then refused.",
    ["roundId"]),
  intakeTool("create_finding", "Record an open finding for the specified paper and round. Returns row ID.",
    ["roundId", "reviewerName", "findingId", "classification", "location", "claim", "proposedFix"],
    { classification: { enum: ["BLOCKER", "MAJOR", "MINOR", "NIT"] } }),
  intakeTool("upsert_caveat", "Record a caveat. Changes require the current expectedRevision. Use the closure tool for evidence-backed closure.",
    ["label", "description", "status"], {
      status: { enum: ["open", "deferred"] },
      expectedRevision: { type: "string", pattern: "^[0-9a-f]{32}$" },
    }),
];
