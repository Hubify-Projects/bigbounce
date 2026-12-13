import {readFileSync} from "node:fs";
import assert from "node:assert/strict";
import test from "node:test";
const read = path => readFileSync(new URL("../src/"+path,import.meta.url),"utf8");
test("current PDF and kit revisions stay separate from the historical source tree",()=>{
  const page=read("app/publish/page.tsx");
  assert.match(page,/9e2734e9329b48cb8523b2963c099b71653bc20c\/research\/stewards_validation\/manuscript-replay/);
  assert.match(page,/ff9052fbdf77a00efde33e93df54cf2418512d20.*margin-pair.zip/);
  assert.match(page,/Figure 7 · Tidal signs.*cubic-margin.pdf#page=12/);
  assert.match(page,/Figure 8 · Phase loops.*cubic-margin.pdf#page=14/);
  assert.match(page,/axial-margin.pdf/);
  assert(page.indexOf("Historical source folders")>page.indexOf("Review proposals"));
  assert(page.indexOf("draftRoot +")>page.indexOf("Historical source folders"));
});
test("summary distinguishes intrinsic amplitude and label sensitivity from physical observations",()=>{
  const summary=read("data/lineup.ts").split("export const programSummary =")[1];
  for(const phrase of ["intrinsic amplitude of −35/16 before the bounce","where the calculation is reliable","very small sound speeds","curvaton can dilute","887,472","classifier labels","p = 0.238","0.98%","95% power"])assert(summary.includes(phrase), phrase);
  assert.doesNotMatch(summary,/1 to 2 percent|simplest bounce models are ruled out/);
});
