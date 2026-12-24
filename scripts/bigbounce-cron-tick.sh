#!/bin/bash
# Do not auto-forward old installations. They lack the canonical lease policy.
echo "Retired review scheduler. Leave this job disabled. Use the coordinated tools/bigbounce_cron_tick.sh installation after verifying writer authority." >&2
exit 2
