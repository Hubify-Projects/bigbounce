"""Create portable IPAC table copies and preserve the originals' content digests."""
import hashlib
import json
from pathlib import Path
import sys

source = Path(sys.argv[1])
here = Path(__file__).resolve().parent
out = here / "official-download"
out.mkdir(exist_ok=True)
checksums = {}
for path in sorted(source.glob("tile-*.tbl")):
    data = path.read_bytes()
    safe = b"".join(line.rstrip() + b"\n" for line in data.splitlines()
                    if not line.startswith((b"\\tblFilePath", b"\\tblFileType", b"\\tbl_id")))
    (out / path.name).write_bytes(safe)
    checksums[path.name] = {
        "raw_sha256": hashlib.sha256(data).hexdigest(),
        "raw_bytes": len(data),
        "published_sha256": hashlib.sha256(safe).hexdigest(),
        "published_bytes": len(safe),
    }
(here / "spectrum-checksums.json").write_text(json.dumps(checksums, indent=2) + "\n")
