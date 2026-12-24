# Historical review coverage

The December 16 read-only [Supabase audit](../tools/audit_review_links.sql)
found 777 reviews. Of 760 without round links, 18 carried a version.
Fourteen linked reviews matched their round's paper and version labels.
Matching labels alone cannot establish PDF identity. Three linked AF reviews
listed vAF.0.4 while their round named vAF.0.2/vAF.0.3.

The [R1 board record](../project-context/SSOT/paper-af/status.md#r1-int-board-closed-vaf03--vaf04-2026-09-19)
identifies two distinct inputs. The next revision incorporated the response.
Exclude these three entries from vAF.0.4 coverage. Keep the original records
and attribute each review separately after checking the original dispatch.

| Artifact | Git revision | SHA-256 of public/papers/anomaly_flagship_VERSION.pdf |
|---|---|---|
| Claude input vAF.0.2 | ebedd02a9f3726ef62bb8e0340d8e0ea6b769918 | b972d890cf5b907eec0a7bf614dac5ba5647502efe3ee907533e4b3f96dd4cba |
| Grok and Gemini input vAF.0.3 | f7e85cd3044d4912e18ea510308317b27c53f7d7 | d85487e97f6856040d12ef78b78ab57ce4d74fc6420d6664013cdc9651c17b41 |
| Revised vAF.0.4 | 227f2668a25b7629ab15d6084548adc9e1cd8bbb | 6a475b3cbc10856a2ccaf648cd0fef670d7d9101416a1eceaf4843b803f060e9 |

Reproduce each hash with `git show REVISION:public/papers/anomaly_flagship_VERSION.pdf | shasum -a 256`.
At 4c8c990ec1 both vAF.0.2 aliases under public and site/public resolve to
the vAF.0.3 digest. Use the historical objects above. This audit records
repository bytes and board history, without asserting live serving behavior.

## Hosted check on December 16

Migration 20261216083131 changed only reporting. Across 676 registered
paper/version pairs, the aggregate version match count went from 35 to 32.
An independent join found one mismatched pair before and zero after.
Anonymous vAF.0.4 results retained three records and zero matches.
vAF.0.8 stayed at zero. Both notes and round links remained inaccessible.
Review write authority remained Convex generation zero.
