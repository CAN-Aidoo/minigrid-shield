# Provenance note: rewritten commit hashes (Research Director, 2026-12-19)
MEASURED: main's history was rewritten during the unattended P3 sessions (a concurrent/stale session rebased main; the pre-rewrite
history is preserved on GitHub branches origin/stale-local-main-20261212 and origin/p3-concurrent-session-20261208T1729Z/1829Z).
The rewrite changed hashes only:
- G1 / protocol freeze: original 87f75e3 (recorded in gates.json as 0c26531 for the state commit) = 1069edc on current main.
  `git diff 87f75e3 1069edc` is empty (identical tree); author and committer dates identical (2026-12-08T09:45:21Z).
- G0: recorded 1021a72 = 671b020 on current main.
- PROTOCOL.md is byte-identical across 87f75e3, 0c26531 and 1069edc.
Both versions are on GitHub, so the public timestamp of the frozen protocol is verifiable from either hash. The paper cites 1069edc
(reachable from main) and this note gives the mapping. gates.json is human-only and is left unchanged; the author may add a note.
