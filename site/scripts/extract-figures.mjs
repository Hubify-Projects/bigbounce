#!/usr/bin/env node
// Older operator commands now resolve exclusively through the SQL reader.
import { syncFigureIndex } from "./sync-figure-index.mjs";
await syncFigureIndex({ ...process.env, FIGURE_AUTHORITY: "supabase", FIGURE_INDEX_SOURCE: "supabase" });
