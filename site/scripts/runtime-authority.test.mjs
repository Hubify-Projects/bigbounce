import {readFileSync,readdirSync} from "node:fs";
import {resolve,dirname} from "node:path";
import {fileURLToPath} from "node:url";
import {Script} from "node:vm";
import {test} from "node:test";
import assert from "node:assert/strict";
const repo=resolve(dirname(fileURLToPath(import.meta.url)),"../..");

test("archive pages, chat and gallery cannot contact the retired backend",()=>{
  const names=["api/chat.mjs","astro/chat-widget.js","site/scripts/sync-figure-index.mjs",
    ...readdirSync(repo).filter(x=>x.endsWith(".html"))];
  for(const dir of ["articles","review"]){
    for(const file of readdirSync(resolve(repo,dir)).filter(x=>x.endsWith(".html")))names.push(dir+"/"+file);
  }
  for(const name of names){
    const code=readFileSync(resolve(repo,name),"utf8");
    assert.doesNotMatch(code,/convex[.](cloud|site)|ConvexHttpClient|unpkg[.]com\/convex|logToConvex/i,name);
    if(!name.endsWith(".html"))continue;
    for(const [,props,body] of code.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)){
      if(!/json|src=|module/i.test(props))new Script(body,{filename:name});
    }
  }
});
