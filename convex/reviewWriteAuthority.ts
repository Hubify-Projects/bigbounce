import { v } from "convex/values";
import { internalMutation, internalQuery, type QueryCtx, type MutationCtx } from "./_generated/server";

const open = { state: "open" as const, epoch: 0 };

function readFence(ctx: QueryCtx) {
  return ctx.db.query("reviewWriteFence").withIndex("by_name", (q) => q.eq("name", "reviews")).unique();
}

export async function requireConvexReviewWriter(ctx: MutationCtx) {
  const authority = process.env.BIGBOUNCE_REVIEW_WRITE_AUTHORITY ?? "convex";
  if (authority !== "convex" || (await readFence(ctx))?.state === "fenced") {
    throw new Error("Convex does not own BigBounce review writes");
  }
}

export const read = internalQuery({
  args: {},
  handler: async (ctx) => {
    const fence = await readFence(ctx);
    return fence ? { state: fence.state, epoch: fence.epoch } : open;
  },
});

export const transition = internalMutation({
  args: {
    expectedEpoch: v.number(),
    state: v.union(v.literal("open"), v.literal("fenced")),
  },
  handler: async (ctx, { expectedEpoch, state }) => {
    if (!Number.isSafeInteger(expectedEpoch) || expectedEpoch < 0 || expectedEpoch >= Number.MAX_SAFE_INTEGER) {
      throw new Error("Invalid BigBounce review fence epoch");
    }
    const existing = await readFence(ctx);
    const current = existing ?? open;
    if (current.state === state && (current.epoch === expectedEpoch || current.epoch === expectedEpoch + 1)) {
      return { state, epoch: current.epoch };
    }
    if (current.epoch !== expectedEpoch) {
      throw new Error("Stale BigBounce review fence epoch");
    }

    const next = { state, epoch: expectedEpoch + 1 };
    if (existing) {
      await ctx.db.patch(existing._id, next);
    } else {
      await ctx.db.insert("reviewWriteFence", { name: "reviews", ...next });
    }
    return next;
  },
});
