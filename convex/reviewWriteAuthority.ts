import { v } from "convex/values";
import { internalMutation, internalQuery, type QueryCtx, type MutationCtx } from "./_generated/server";

const initial = { state: "open" as const, epoch: 0 };
const fenceState = v.union(v.literal("open"), v.literal("fenced"));

function readFence(ctx: QueryCtx) {
  return ctx.db.query("reviewWriteFence").withIndex("by_name", (q) => q.eq("name", "reviews")).unique();
}

export async function requireConvexReviewWriter(ctx: MutationCtx) {
  const authority = process.env.BIGBOUNCE_REVIEW_WRITE_AUTHORITY ?? "convex";
  if (authority !== "convex" || (await readFence(ctx))?.state !== "open") {
    throw new Error("Convex does not own BigBounce review writes");
  }
}

export const read = internalQuery({
  args: {},
  handler: async (ctx) => {
    const fence = await readFence(ctx);
    return fence ? { state: fence.state, epoch: fence.epoch } : null;
  },
});

export const snapshot = internalQuery({
  args: { expectedEpoch: v.number() },
  handler: async (ctx, { expectedEpoch }) => {
    const fence = await readFence(ctx);
    if (!fence || fence.state !== "fenced" || fence.epoch !== expectedEpoch) {
      throw new Error("The requested BigBounce review fence is not closed");
    }
    const [reviews, waves, events, papers, versions] = await Promise.all([
      ctx.db.query("papers_externalReviews").collect(),
      ctx.db.query("readinessMetrics").collect(),
      ctx.db.query("rigorEvents").collect(),
      ctx.db.query("papers").collect(),
      // A slug-filtered export loses historical aliases and conflicts.
      ctx.db.query("paper_versions").collect(),
    ]);
    return {
      schema: "bigbounce/review-cutover/v1",
      fence: { state: fence.state, epoch: fence.epoch },
      versions,
      reviews,
      waves,
      events,
      caps: papers.map(({ _id, slug, readinessCap }) => ({ _id, slug, readinessCap })),
    };
  },
});

// Keep private review content separate from the publication snapshot.
export const workflowSnapshot = internalQuery({
  args: { expectedEpoch: v.number() },
  handler: async (ctx, { expectedEpoch }) => {
    const fence = await readFence(ctx);
    if (!fence || fence.state !== "fenced" || fence.epoch !== expectedEpoch) {
      throw new Error("The requested BigBounce review fence is not closed");
    }
    const [rounds, findings, caveats] = await Promise.all([
      ctx.db.query("r_rounds").collect(),
      ctx.db.query("findings").collect(),
      ctx.db.query("pathc_caveats").collect(),
    ]);
    return {
      schema: "bigbounce/review-workflow/v1",
      fence: { state: fence.state, epoch: fence.epoch },
      rounds, findings, caveats,
    };
  },
});

export const bootstrap = internalMutation({
  args: { startFenced: v.optional(v.literal(true)) },
  handler: async (ctx, { startFenced }) => {
    const owner = process.env.BIGBOUNCE_REVIEW_WRITE_AUTHORITY;
    if (startFenced ? owner !== "supabase" : owner !== "convex") {
      throw new Error("Explicit matching authority is required to initialize the review fence");
    }
    const existing = await readFence(ctx);
    if (existing) {
      if (startFenced && existing.state !== "fenced") {
        throw new Error("Use an epoch-checked transition to close the existing review fence");
      }
      return { state: existing.state, epoch: existing.epoch };
    }
    // A first cutover can stay closed even while the environment is changed.
    // Avoid reusing the ordinary epoch-1 close token after a missing-row restore.
    const first = startFenced ? { state: "fenced" as const, epoch: Date.now() } : initial;
    await ctx.db.insert("reviewWriteFence", { name: "reviews", ...first });
    return first;
  },
});

export async function transitionReviewWriteFence(
  ctx: MutationCtx,
  { expectedEpoch, state }: { expectedEpoch: number; state: "open" | "fenced" },
) {
  if (!Number.isSafeInteger(expectedEpoch) || expectedEpoch < 0 || expectedEpoch >= Number.MAX_SAFE_INTEGER) {
    throw new Error("Invalid BigBounce review fence epoch");
  }
  const current = await readFence(ctx);
  if (!current) {
    throw new Error("BigBounce review fence has not been initialized");
  }
  if (current.state === state && (current.epoch === expectedEpoch || current.epoch === expectedEpoch + 1)) {
    return { state, epoch: current.epoch };
  }
  if (current.epoch !== expectedEpoch) {
    throw new Error("Stale BigBounce review fence epoch");
  }
  const next = { state, epoch: expectedEpoch + 1 };
  await ctx.db.patch(current._id, next);
  return next;
}

export const transition = internalMutation({
  args: { expectedEpoch: v.number(), state: fenceState },
  handler: transitionReviewWriteFence,
});
