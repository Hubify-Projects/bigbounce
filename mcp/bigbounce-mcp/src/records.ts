// Keep the service-role credential out of inventory and telemetry reads.
export async function listRecords(table: "pods" | "tasks", args: Record<string,unknown>) {
  const base = process.env.SUPABASE_URL;
  const key = process.env.SUPABASE_ANON_KEY;
  if (!base || !key || key.startsWith("sb_secret_")) throw new Error("A public Supabase connection is required");
  const url = new URL("/rest/v1/" + table, base);
  if (url.protocol !== "https:" && !(url.protocol === "http:" && ["localhost","127.0.0.1","[::1]"].includes(url.hostname))) {
    throw new Error("Invalid inventory origin");
  }
  const filters = table === "pods" ? {statusFilter:"status"} : {status:"status",owner:"owner",paperSlug:"paper_slug"};
  const allowed = new Map(Object.entries(filters));
  for (const [name, value] of Object.entries(args)) {
    const column = allowed.get(name);
    if (!column || typeof value !== "string" || !/^[a-zA-Z0-9_-]{1,100}$/.test(value)) throw new Error("Invalid inventory filter");
    url.searchParams.set(column, "eq." + value);
  }
  url.searchParams.set("select", table === "pods" ?
    "id,podId:pod_id,name,status,gpu,hourlyCostUsd:hourly_cost_usd,startedAt:started_at,stoppedAt:stopped_at,totalCostUsd:total_cost_usd,purpose,lastSyncedAt:last_synced_at" :
    "id,paperSlug:paper_slug,title,description,priority,owner,status,blockedBy:blocked_by,createdAt:created_at,closedAt:closed_at,closureCommit:closure_commit");
  url.searchParams.set("order","id.asc");
  const rows: unknown[] = [];
  while (true) {
    url.searchParams.set("offset",String(rows.length));
    url.searchParams.set("limit","250");
    const res = await fetch(url, {headers:{apikey:key},redirect:"error",signal:AbortSignal.timeout(10000)});
    if (!res.ok) throw new Error("Inventory unavailable (" + res.status + ")");
    const chunk: unknown = await res.json();
    if (!Array.isArray(chunk)) throw new Error("Invalid inventory response");
    if (!chunk.length) return rows;
    rows.push(...chunk);
    if (rows.length > 10000) throw new Error("Narrow the inventory filters");
  }
}
