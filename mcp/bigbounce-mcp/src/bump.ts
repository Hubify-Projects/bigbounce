export async function bumpPaperVersion(
  args: Record<string, unknown>,
  legacy: (args: Record<string, unknown>) => Promise<unknown>,
) {
  const provider = process.env.PAPER_VERSION_WRITE_SOURCE ?? "convex";
  if (provider === "convex") {
    if ("expectedParentId" in args)
      throw new Error("expectedParentId requires the staged Supabase writer");
    return legacy(args);
  }
  if (provider !== "supabase")
    throw new Error("Unknown paper version write source");
  if (!("expectedParentId" in args))
    throw new Error("SQL bump requires expectedParentId");
  const origin = process.env.SUPABASE_URL;
  const key = process.env.SUPABASE_SERVICE_ROLE_KEY;
  if (!origin || !key)
    throw new Error("Missing staged Supabase writer configuration");
  const url = new URL(origin);
  if (
    url.protocol !== "https:" &&
    !(
      url.protocol === "http:" &&
      ["127.0.0.1", "localhost", "[::1]"].includes(url.hostname)
    )
  )
    throw new Error("Invalid SQL writer origin");
  const response = await fetch(
    new URL("/rest/v1/rpc/bump_working_paper_version", url),
    {
      method: "POST",
      redirect: "error",
      headers: {
        apikey: key,
        Authorization: "Bearer " + key,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ request: args }),
    },
  );
  if (!response.ok) {
    const error = (await response.json().catch(() => null)) as {
      message?: string;
    } | null;
    throw new Error(
      "SQL bump rejected (" +
        response.status +
        "): " +
        (error?.message ?? "no database message"),
    );
  }
  const id: unknown = await response.json();
  if (typeof id !== "string" || !/^sql-paper-version:[1-9]\d*$/.test(id))
    throw new Error("Invalid SQL version handle");
  return id;
}
