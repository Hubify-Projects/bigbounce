// When review authority is transferred, older clients must fail at the
// database mutation boundary. Reading the historical review archive remains available.
export function requireConvexReviewWriter() {
  const authority = process.env.BIGBOUNCE_REVIEW_WRITE_AUTHORITY ?? "convex";
  if (authority !== "convex") {
    throw new Error("Convex does not own BigBounce review writes");
  }
}
