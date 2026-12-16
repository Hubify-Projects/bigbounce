"""Exercise the review boundary against a disposable loopback Convex backend."""
import json
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import convex_review_reader as reader

ROOT = Path(__file__).resolve().parents[1]
BACKEND = os.environ["CONVEX_FIXTURE_BACKEND"]
CLI = ROOT / "node_modules/.bin/convex"
MODE = "BIGBOUNCE_REVIEW_PUBLIC_METADATA"
WRITE_AUTHORITY = "BIGBOUNCE_REVIEW_WRITE_AUTHORITY"


def free_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def send(origin, path, args=None, key=None, method="query"):
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = "Convex " + key
    try:
        req = Request(origin + ("/api/function" if key else f"/api/{method}"), headers=headers,
                      data=json.dumps({"path": path, "args": args or {}, "format": "json"}).encode())
        with urlopen(req, timeout=8) as response:
            return json.load(response)
    except HTTPError as error:
        value = json.loads(error.read())
        return {"status": "error", "message": value.get("errorMessage")}



def test_import_archive(rows):
    captured = []
    expected = {"convex_id", "paper_slug", "source", "notes", "pdf_url", "source_created_at_ms"}

    class RestStub(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_GET(self):
            assert self.path in ("/", "/review_write_authority?select=singleton,backend,generation")
            payload = {"definitions": {"papers_external_reviews": {
                "properties": {key: {} for key in expected}
            }}}
            if self.path != "/":
                payload = [{"singleton": True, "backend": "convex", "generation": 0}]
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(payload).encode())

        def do_POST(self):
            assert self.path == "/papers_external_reviews?on_conflict=convex_id"
            captured.extend(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(201)
            self.end_headers()

    archive_name = f"fixture-review-{secrets.token_hex(5)}.json"
    target = Path.home() / "Code/.bigbounce-private" / archive_name
    with HTTPServer(("127.0.0.1", 0), RestStub) as http:
        thread = threading.Thread(target=http.serve_forever, daemon=True)
        thread.start()
        env = {**os.environ, "IMPORT_ONLY": "papers_external_reviews",
               "SUPABASE_REST_URL": f"http://127.0.0.1:{http.server_port}"}
        env.pop("BIGBOUNCE_REVIEW_ARCHIVE", None)
        env.pop("SUPABASE_SERVICE_ROLE_KEY", None)
        importer = ["node", str(ROOT / "site/scripts/supabase/import.mjs")]
        try:
            blocked = subprocess.run(importer, env=env, capture_output=True, timeout=20)
            assert blocked.returncode != 0 and not captured
            reader.archive(archive_name)
            assert target.stat().st_mode & 0o077 == 0
            env["BIGBOUNCE_REVIEW_ARCHIVE"] = archive_name
            subprocess.run(importer, env=env, check=True, timeout=20, capture_output=True)
            assert len(captured) == len(rows)
            for saved, original in zip(captured, rows, strict=True):
                assert saved["convex_id"] == original["_id"]
                assert saved["notes"] == original["notes"]
                assert saved["pdf_url"] == original["pdfUrl"]
                assert saved["source_created_at_ms"] == original["_creationTime"]
        finally:
            target.unlink(missing_ok=True)
            http.shutdown()
            thread.join(timeout=5)


def check_galaxy_selection(origin, key):
    # The same deployment also corrects the query initializer type.
    assert origin.startswith("http://127.0.0.1:")
    fixture = [dict(dr8_id=str(i), classification=label, p_cw=0.4, p_ccw=0.4,
                    p_ns=0.2, confidence=0.4)
               for i, label in enumerate(("CW", "CCW", "NOT_SPIRAL", "CW"))]
    assert send(origin, "galaxies:importBatch", {"batch": fixture}, key)["value"] == 4
    for args, expected in [({}, fixture), ({"limit": 2}, fixture[:2]),
                           ({"classification": "CW"}, fixture[::3]),
                           ({"classification": "CW", "limit": 1}, fixture[:1]),
                           ({"classification": "CCW"}, fixture[1:2]),
                           ({"classification": "unknown"}, [])]:
        rows = send(origin, "galaxies:list", args)["value"]
        assert [{k: v for k, v in row.items() if not k.startswith("_")} for row in rows] == expected
    print("Galaxy list: six selection and limit cases passed.")


def test_write_authority(origin, key, env, review_args, original):
    slug = review_args["paperSlug"]
    paper = {
        "slug": slug, "number": "P4", "title": "Fixture", "shortTitle": "Fixture",
        "targetJournal": "MNRAS", "status": "active-drive-to-100", "texPath": "fixture.tex",
        "sitePdfPath": "/fixture.pdf", "focusAreas": [], "readinessCap": 73,
    }
    wave = {
        "paperSlug": slug, "paperId": "P4", "waveLabel": "Fixture", "dateISO": "2026-12-05",
        "genuinelyNewCount": 2, "cleanWaveStreak": 3, "openComputeCount": 0, "openVenueCount": 0,
        "verdicts": [{"reviewer": "Grok", "channel": "EXT", "verdict": "accept"}],
    }
    event = {"label": "fixture", "dateISO": "2026-12-05", "description": "fixture", "source": "fixture"}
    assert send(origin, "readinessMetrics:recordRigorEvent", event, key)["status"] == "success"
    original_events = send(origin, "readinessMetrics:listRigorEvents")["value"]
    assert send(origin, "papers:upsert", paper, key)["status"] == "success"
    assert send(origin, "readinessMetrics:recordWave", wave, key)["status"] == "success"
    original_wave = send(origin, "readinessMetrics:listWaves")["value"]
    original_reviews = reader.call("externalReviews:operatorArchive", {})["rows"]

    def set_authority(authority):
        subprocess.run([CLI, "env", "set", WRITE_AUTHORITY, authority], env=env, cwd=ROOT,
                       check=True, timeout=30, capture_output=True)

    def assert_fenced(path, args):
        result = send(origin, path, args, key)
        message = result.get("message") or result.get("errorMessage") or ""
        assert result["status"] == "error" and "does not own BigBounce review writes" in message, path

    dispatch = {"paperSlug": slug, "paperVersionReviewed": "v1", "roundLabel": "local",
                "source": "direct", "vendors": ["fixture"], "promptText": "private test prompt"}
    rid = send(origin, "rRounds:create", dispatch, key)["value"]
    listed = send(origin, "rRounds:listForPaper", {"paperSlug": slug})["value"]
    single = send(origin, "rRounds:getByLabel", {"roundLabel": "local"})["value"]
    state = send(origin, "papers:getPaperState", {"slug": slug})["value"]
    assert listed == [single] and state["lastRRound"] == single and single["_id"] == rid
    assert single["vendors"] == ["fixture"] and "promptText" not in single
    assert "private test prompt" not in json.dumps(state)
    assert send(origin, "rRounds:getByLabel", {"roundLabel": "absent"})["value"] is None
    finding = {"roundId": rid, "paperSlug": slug, "reviewerName": "fixture", "findingId": "F1",
               "classification": "MAJOR", "location": "p1", "claim": "fixture", "proposedFix": "fix"}
    fid = send(origin, "findings:create", finding, key)["value"]
    caveat = {"paperSlug": slug, "label": "C1", "description": "fixture", "status": "open"}
    cid = send(origin, "pathcCaveats:upsert", caveat, key)["value"]
    workflow = [
        ("rRounds:create", dispatch),
        ("rRounds:markComplete", {"roundId": rid}),
        ("findings:create", finding),
        ("findings:truthAudit", {"findingId": fid, "verdict": "VERIFIED", "evidence": "p1"}),
        ("findings:close", {"findingId": fid, "closureStatus": "closed-by-real-action", "closureNote": "fixed"}),
        ("pathcCaveats:upsert", {**caveat, "description": "changed"}),
        ("pathcCaveats:close", {"paperSlug": slug, "label": "C1", "closureMethod": "real-computation"}),
    ]
    def check_workflow_closed():
        for path, args in workflow:
            assert_fenced(path, args)

    set_authority("supabase")
    check_workflow_closed()
    bootstrap = "reviewWriteAuthority:bootstrap"
    closed_start = {"startFenced": True}
    assert send(origin, bootstrap, closed_start, key)["status"] == "error"
    assert send(origin, "reviewWriteAuthority:read", key=key)["value"] == {"state": "open", "epoch": 0}
    for path, args in (
        ("externalReviews:add", review_args),
        ("externalReviews:upsertByLabelDate", review_args),
        ("externalReviews:remove", {"id": original["_id"]}),
        ("papers:upsert", {**paper, "readinessCap": 85}),
        ("papers:setReadinessCap", {"slug": slug, "cap": 85}),
        ("papers:setReadinessCap", {"slug": slug, "cap": None}),
        ("readinessMetrics:recordWave", {**wave, "cleanWaveStreak": 0}),
        ("readinessMetrics:recordRigorEvent", {**event, "description": "fenced"}),
    ):
        assert_fenced(path, args)
    assert reader.call("externalReviews:operatorArchive", {})["rows"] == original_reviews
    assert send(origin, "readinessMetrics:listWaves")["value"] == original_wave
    assert send(origin, "papers:getBySlug", {"slug": slug})["value"]["readinessCap"] == 73

    metadata = {**paper, "title": "Edited", "sitePdfPath": "/edited.pdf"}
    del metadata["readinessCap"]
    version = dict(paperSlug=slug, version="fixture", datestamp="2026-06-11", texCommit="fixture",
                   pdfMd5="fixture", pdfPages=1, pdfSizeBytes=100, changelog="fixture", sitePdfPath="/new.pdf")
    publication = (
        ("papers:upsert", metadata),
        ("papers:setStatus", {"slug": slug, "status": "in-revision"}),
        ("papers:setNovelty", {"slug": slug, "novelty": "N2"}),
        ("papers:setHoustonSignOff", {"slug": slug, "signOffDate": "2026-12-12"}),
        ("paperVersions:bump", version),
        ("paperVersions:patchUtcLeakedDates", {}),
    )

    def publication_state():
        return (send(origin, "papers:getBySlug", {"slug": slug})["value"],
                send(origin, "paperVersions:listForPaper", {"paperSlug": slug})["value"])

    def check_publication_closed():
        before = publication_state()
        for path, args in publication:
            assert_fenced(path, args)
        assert publication_state() == before

    check_publication_closed()
    after, versions = publication_state()
    assert after["title"] == paper["title"] and after["readinessCap"] == 73 and not versions
    assert send(origin, "readinessMetrics:listRigorEvents")["value"] == original_events

    set_authority("unknown-owner")
    assert_fenced("externalReviews:add", review_args)
    set_authority("convex")
    assert send(origin, "papers:setReadinessCap", {"slug": slug, "cap": 74}, key)["status"] == "success"
    assert send(origin, "readinessMetrics:recordWave", {**wave, "cleanWaveStreak": 4}, key)["status"] == "success"
    subprocess.run([CLI, "env", "remove", WRITE_AUTHORITY], env=env, cwd=ROOT,
                   check=True, timeout=30, capture_output=True)
    transition = "reviewWriteAuthority:transition"
    read_fence = "reviewWriteAuthority:read"
    read_snapshot = "reviewWriteAuthority:snapshot"
    initially_open = {"state": "open", "epoch": 0}
    closed = {"state": "fenced", "epoch": 1}
    fence_args = {"expectedEpoch": 0, "state": "fenced"}
    assert send(origin, read_fence)["status"] == "error"
    assert send(origin, transition, fence_args, method="mutation")["status"] == "error"
    assert send(origin, read_fence, key=key)["value"] == initially_open
    assert send(origin, read_snapshot, {"expectedEpoch": 0}, key)["status"] == "error"

    # Read review IDs inside the fence transaction to pin its serialization point.
    with ThreadPoolExecutor(max_workers=12) as workers:
        barrier = threading.Barrier(12)
        def add_review(i):
            barrier.wait(timeout=8)
            return send(origin, "externalReviews:add",
                        {**review_args, "reviewerLabel": f"Fixture race {i}"}, key)

        pending = [workers.submit(add_review, i) for i in range(11)]
        barrier.wait(timeout=8)
        captured = send(origin, "fixtureReviewFence:closeWithSnapshot", fence_args, key)["value"]
        assert captured["fence"] == closed
        fenced_ids = set(captured["reviewIds"])
        status = [future.result(timeout=10) for future in pending]
        commits = sum(response["status"] == "success" for response in status)
        print(f"Fence race: {commits} committed before the fence; {len(status)-commits} denied.")
        for response in status:
            if response["status"] == "error":
                assert "does not own BigBounce review writes" in str(response)
            else:
                assert response["value"] in fenced_ids
        assert {row["_id"] for row in reader.call("externalReviews:operatorArchive", {})["rows"]} == fenced_ids

    check_workflow_closed()
    archive = "reviewWriteAuthority:workflowSnapshot"
    assert send(origin, archive, {"expectedEpoch": 1})["status"] == "error"
    assert send(origin, archive, {"expectedEpoch": 0}, key)["status"] == "error"
    frozen = send(origin, archive, {"expectedEpoch": 1}, key)["value"]
    assert frozen["rounds"][0]["promptText"] == "private test prompt"
    assert frozen["fence"] == closed
    assert [r["_id"] for r in frozen["rounds"]] == [rid] and "completedAt" not in frozen["rounds"][0]
    assert [f["_id"] for f in frozen["findings"]] == [fid] and frozen["findings"][0]["closureStatus"] == "open"
    assert [c["_id"] for c in frozen["caveats"]] == [cid]
    assert frozen["caveats"][0]["description"] == "fixture" and frozen["caveats"][0]["status"] == "open"
    print("Seven workflow mutations fenced by both controls. Private epoch-bound snapshot verified.")
    assert send(origin, read_snapshot, {"expectedEpoch": 1})["status"] == "error"
    assert send(origin, read_snapshot, {"expectedEpoch": 0}, key)["status"] == "error"
    snapshot = send(origin, read_snapshot, {"expectedEpoch": 1}, key)["value"]
    assert reader.call(read_snapshot, {"expectedEpoch": 1}) == snapshot
    assert snapshot["schema"] == "bigbounce/review-cutover/v1" and snapshot["fence"] == closed
    assert {row["_id"] for row in snapshot["reviews"]} == fenced_ids
    assert snapshot["waves"] == send(origin, "readinessMetrics:listWaves")["value"]
    assert snapshot["events"] == original_events
    assert snapshot["caps"] == [{"_id": after["_id"], "readinessCap": 74, "slug": slug}]

    assert send(origin, transition, fence_args, key)["value"] == closed
    assert send(origin, transition, {"expectedEpoch": 0, "state": "open"}, key)["status"] == "error"
    assert send(origin, transition, {"expectedEpoch": 1.5, "state": "open"}, key)["status"] == "error"
    for path, args in (
        ("externalReviews:add", review_args),
        ("externalReviews:upsertByLabelDate", review_args),
        ("externalReviews:remove", {"id": original["_id"]}),
        ("papers:upsert", {**paper, "readinessCap": 85}),
        ("papers:setReadinessCap", {"slug": slug, "cap": 85}),
        ("papers:setReadinessCap", {"slug": slug, "cap": None}),
        ("readinessMetrics:recordWave", wave),
        ("readinessMetrics:recordRigorEvent", {**event, "description": "fenced"}),
    ):
        assert_fenced(path, args)
    check_publication_closed()
    assert_fenced("papers:upsert", {**metadata, "slug": "new-during-closed-epoch"})

    # Roll back only in this disposable backend, where Supabase never owned writes.
    restore = {"expectedEpoch": 1, "state": "open"}
    reopened = {"state": "open", "epoch": 2}
    assert send(origin, transition, restore, key)["value"] == reopened
    assert send(origin, read_snapshot, {"expectedEpoch": 2}, key)["status"] == "error"
    assert send(origin, "papers:upsert", {**metadata, "slug": "new-during-open-epoch"}, key)["status"] == "success"
    assert send(origin, transition, restore, key)["value"] == reopened
    assert send(origin, transition, fence_args, key)["status"] == "error"
    assert send(origin, "externalReviews:remove", {"id": original["_id"]}, key)["status"] == "success"
    for path, args in publication:
        assert send(origin, path, args, key)["status"] == "success", path
    updated, versions = publication_state()
    assert updated["sitePdfPath"] == "/new.pdf" and updated["title"] == "Edited"
    assert len(versions) == 1 and versions[0]["datestamp"] == "2026-06-10"
    # Restored versions may predate receipts. Never accept duplicate labels
    # on the same paper or let a delayed retry overwrite the current PDF.
    for retry in (version, {**version, "sitePdfPath": "/stale.pdf", "pdfMd5": "changed"}):
        result = send(origin, "paperVersions:bump", retry, key)
        assert result["status"] == "error" and "Version already recorded" in str(result), result["status"]
        assert publication_state() == (updated, versions)
    other = {**version, "paperSlug": "new-during-open-epoch"}
    with ThreadPoolExecutor(max_workers=4) as pool:
        attempts = list(pool.map(lambda _: send(origin, "paperVersions:bump", other, key), range(4)))
    assert sum(r["status"] == "success" for r in attempts) == 1
    assert sum("Version already recorded" in str(r) for r in attempts) == 3
    other_rows = send(origin, "paperVersions:listForPaper", {"paperSlug": other["paperSlug"]})["value"]
    assert len(other_rows) == 1
    other_id = other_rows[0]["_id"]
    print("Publication retry: duplicate and pointer drift denied, one of four concurrent bumps accepted.")
    corrected = {**event, "description": "after reopen"}
    assert send(origin, "readinessMetrics:recordRigorEvent", corrected, key)["status"] == "success"
    restored = send(origin, "readinessMetrics:listRigorEvents")["value"]
    assert len(restored) == 1 and restored[0]["_id"] == original_events[0]["_id"]
    assert restored[0]["description"] == corrected["description"]
    # Race version/PDF publication against a second close. The snapshot is
    # fixture-only, read in the transaction that serializes the transition.
    with ThreadPoolExecutor(max_workers=8) as workers:
        barrier = threading.Barrier(9)

        def publish(i):
            barrier.wait(timeout=8)
            return send(origin, "paperVersions:bump",
                        {**version, "version": f"race-{i}", "sitePdfPath": f"/race-{i}.pdf"}, key)

        pending = [workers.submit(publish, i) for i in range(8)]
        barrier.wait(timeout=8)
        captured = send(origin, "fixtureReviewFence:closeWithSnapshot",
                        {"expectedEpoch": 2, "state": "fenced"}, key)["value"]
        assert captured["fence"] == {"state": "fenced", "epoch": 3}
        accepted = {versions[0]["_id"], other_id}
        for future in pending:
            response = future.result(timeout=10)
            if response["status"] == "success":
                accepted.add(response["value"])
            else:
                assert "does not own BigBounce review writes" in str(response)
        assert accepted == set(captured["versionIds"])
        closed_history = send(origin, read_snapshot, {"expectedEpoch": 3}, key)["value"]["versions"]
        assert {v["_id"] for v in closed_history} == accepted
        current, history = publication_state()
        assert {v["_id"] for v in history} == accepted - {other_id}
        assert current["sitePdfPath"] == captured["pointers"][slug]
        assert current["sitePdfPath"] in {"/new.pdf"} | {
            f"/{v['version']}.pdf" for v in history if v["version"].startswith("race-")
        }
        print(f"Publication race: {len(accepted)-2} of 8 committed before close, history and pointer matched.")
    check_publication_closed()
    # A restore that omits the singleton must not quietly give Convex authority.
    assert send(origin, "fixtureReviewFence:omitForRestore", key=key)["status"] == "success"
    assert send(origin, read_fence, key=key)["value"] is None
    assert_fenced("externalReviews:add", review_args)
    assert_fenced("readinessMetrics:recordRigorEvent", event)
    check_publication_closed()
    assert send(origin, transition, restore, key)["status"] == "error"
    assert send(origin, "reviewWriteAuthority:bootstrap", key=key)["status"] == "error"
    assert send(origin, bootstrap, closed_start, key)["status"] == "error"
    set_authority("supabase")
    assert send(origin, bootstrap, closed_start, method="mutation")["status"] == "error"
    assert send(origin, bootstrap, key=key)["status"] == "error"
    with ThreadPoolExecutor(max_workers=3) as pool:
        starts = list(pool.map(lambda _: send(origin, bootstrap, closed_start, key)["value"], range(3)))
    first = starts[0]
    assert first["state"] == "fenced" and first["epoch"] > 3 and starts == [first] * 3
    assert send(origin, read_snapshot, {"expectedEpoch": first["epoch"]}, key)["value"]["fence"] == first
    set_authority("convex")
    assert send(origin, bootstrap, closed_start, key)["status"] == "error"
    assert send(origin, bootstrap, key=key)["value"] == first
    assert send(origin, transition, restore, key)["status"] == "error"
    assert_fenced("externalReviews:add", review_args)
    check_publication_closed()
    print("Closed initialization: three callers converged, stale reopen rejected, publication still denied.")
    print("Transaction fence: private controls, transaction-snapshot race, exact retry, stale epochs, reopen, and missing-row refusal passed.")
    print("Loopback Convex write fence: review, readiness, rigor, metadata and version writers denied, reads preserved, rollback restored writes.")


def run():
    with tempfile.TemporaryDirectory(prefix="review-fixture-", dir=ROOT) as folder:
        root = Path(folder)
        project = root / "project"
        shutil.copytree(ROOT / "convex", project / "convex")
        shutil.copy2(ROOT / "package.json", project)
        (project / "node_modules").symlink_to(ROOT / "node_modules", target_is_directory=True)
        (project / "convex/fixtureReviewFence.ts").write_text("""
import { v } from "convex/values";
import { internalMutation } from "./_generated/server";
import { transitionReviewWriteFence } from "./reviewWriteAuthority";

export const omitForRestore = internalMutation({
  args: {},
  handler: async (ctx) => {
    const fence = await ctx.db.query("reviewWriteFence").unique();
    if (!fence) throw new Error("Fixture fence was already absent");
    await ctx.db.delete(fence._id);
  },
});

export const closeWithSnapshot = internalMutation({
  args: { expectedEpoch: v.number(), state: v.literal("fenced") },
  handler: async (ctx, args) => {
    const fence = await transitionReviewWriteFence(ctx, args);
    const reviews = await ctx.db.query("papers_externalReviews").collect();
    const versions = await ctx.db.query("paper_versions").collect();
    const papers = await ctx.db.query("papers").collect();
    return {
      fence,
      reviewIds: reviews.map((review) => review._id),
      versionIds: versions.map((version) => version._id),
      pointers: Object.fromEntries(papers.map((paper) => [paper.slug, paper.sitePdfPath])),
    };
  },
});
""")
        server_port, proxy_port = free_port(), free_port()
        origin = f"http://127.0.0.1:{server_port}"
        instance = "bigbounce-review-fixture"
        local_secret = secrets.token_hex(32)
        instance_args = ["--instance-name", instance, "--instance-secret", local_secret]
        key = subprocess.check_output([BACKEND, "keygen", "admin-key", *instance_args],
                                      cwd=root, text=True).strip()
        env = {**os.environ, "CONVEX_SELF_HOSTED_URL": origin, "CONVEX_SELF_HOSTED_ADMIN_KEY": key}
        for name in ("CONVEX_DEPLOYMENT", "CONVEX_DEPLOY_KEY"):
            env.pop(name, None)
        with (root / "server.log").open("w") as log:
            server = subprocess.Popen([BACKEND, "--interface", "127.0.0.1", "--port", str(server_port),
                                       "--site-proxy-port", str(proxy_port), "--disable-beacon",
                                       *instance_args, str(root / "fixture.sqlite3")], cwd=root, stdout=log, stderr=log)
            try:
                for _ in range(100):
                    try:
                        with urlopen(origin + "/version", timeout=0.7):
                            break
                    except (URLError, OSError):
                        if server.poll() is not None:
                            raise RuntimeError("The loopback Convex fixture stopped before setup.")
                        time.sleep(.1)
                else:
                    raise RuntimeError("The loopback Convex fixture never became ready.")
                subprocess.run([CLI, "deploy", "--yes", "--codegen", "disable", "--typecheck", "disable"],
                               env=env, cwd=project, check=True, timeout=60, capture_output=True)
                check_galaxy_selection(origin, key)
                common = {"paperSlug": "paper-4p", "receivedAt": "December 5, 2026", "blockerCount": 0,
                          "majorCount": 0, "minorCount": 0, "notes": "fixture-only notes", "pdfUrl": "fixture-only URL"}
                paper = {"paperSlug": common["paperSlug"]}
                bootstrap = "reviewWriteAuthority:bootstrap"
                assert send(origin, "reviewWriteAuthority:read", key=key)["value"] is None
                assert send(origin, bootstrap, key=key)["status"] == "error"
                first_review = {**common, "source": "internal-stage3",
                                "reviewerLabel": "before bootstrap", "recommendation": "accept"}
                assert send(origin, "externalReviews:add", first_review, key)["status"] == "error"
                assert send(origin, bootstrap, method="mutation")["status"] == "error"
                subprocess.run([CLI, "env", "set", WRITE_AUTHORITY, "convex"], env=env, cwd=project,
                               check=True, timeout=30, capture_output=True)
                initialized = {"state": "open", "epoch": 0}
                assert send(origin, bootstrap, key=key)["value"] == initialized
                assert send(origin, bootstrap, key=key)["value"] == initialized
                for source, label, verdict in (("internal-stage3", "fixture Grok", "accept"),
                                                 ("colleague-private", "private ChatGPT", "reject")):
                    args = {**common, "source": source, "reviewerLabel": label, "recommendation": verdict}
                    assert send(origin, "externalReviews:add", args, key)["status"] == "success"
                legacy_response = send(origin, "externalReviews:list", paper)
                assert legacy_response["status"] == "success", legacy_response
                legacy = legacy_response["value"]
                assert len(legacy) == 2 and all("notes" in row for row in legacy)
                reader.ENDPOINT = origin + "/api/function"
                os.environ["BIGBOUNCE_REVIEW_OPERATOR_KEY"] = key
                exact_before = reader.call("externalReviews:operatorScoreRows", paper)
                assert [row["_creationTime"] for row in exact_before] == [row["_creationTime"] for row in legacy]
                assert send(origin, "externalReviews:operatorScoreRows", paper)["status"] == "error"
                assert send(origin, "externalReviews:operatorArchive")["status"] == "error"
                subprocess.run([CLI, "env", "set", MODE, "1"], env=env, cwd=ROOT,
                               check=True, timeout=30, capture_output=True)
                public = send(origin, "externalReviews:list", paper)["value"]
                assert len(public) == 1 and public[0]["source"] == "internal-stage3"
                assert not ({"notes", "pdfUrl", "_id", "_creationTime"} & public[0].keys())
                assert send(origin, "externalReviews:listAll")["value"] == {"paper-4p": public}
                assert reader.call("externalReviews:operatorScoreRows", paper) == exact_before
                archive = reader.call("externalReviews:operatorArchive", {})
                assert archive["schema"] == reader.SCHEMA and len(archive["rows"]) == 2
                assert all(row["notes"] == common["notes"] for row in archive["rows"])
                test_import_archive(archive["rows"])
                scorer = ROOT / "tools/score_verdict_rows.py"
                for rows in (legacy, exact_before):
                    cap = subprocess.check_output([sys.executable, scorer], input=json.dumps(rows), text=True)
                    assert cap.strip()=="67"
                subprocess.run([CLI, "env", "remove", MODE], env=env, cwd=ROOT,
                               check=True, timeout=30, capture_output=True)
                assert send(origin, "externalReviews:list", paper)["value"] == legacy
                print("Loopback Convex: protected calls deny anonymous access, public mode redacts, score and raw archive agree, rollback restores legacy reads.")
                original = next(row for row in legacy if row["source"] == "internal-stage3")
                test_write_authority(origin, key, env, {
                    **common, "source": "internal-stage3", "reviewerLabel": original["reviewerLabel"],
                    "recommendation": "reject",
                }, original)
            finally:
                server.terminate()
                server.wait(timeout=10)


if __name__ == "__main__":
    run()
