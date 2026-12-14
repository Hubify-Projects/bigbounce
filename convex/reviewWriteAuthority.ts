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

export const bootstrap = internalMutation({
  args: {},
  handler: async (ctx) => {
    if (process.env.BIGBOUNCE_REVIEW_WRITE_AUTHORITY !== "convex") {
      throw new Error("Explicit Convex authority is required to initialize the review fence");
    }
    const existing = await readFence(ctx);
    if (existing) {
      return { state: existing.state, epoch: existing.epoch };
    }
    await ctx.db.insert("reviewWriteFence", { name: "reviews", ...initial });
    return initial;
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
