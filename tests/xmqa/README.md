qa3's XMASTREE QA scripts (media, storage, audio, endurance, split media, hard-disk install) from the XMASTREE QA pass.
They are MANUAL PROBES, not gates: no suite row runs them, and each writes its evidence under ~/Repos/xmastree-logs/qa3-captures/.
Run one from the repository root after `make xmastree xmascga xmastreedisk`, e.g. `python3 tests/xmqa/xmastreeqa_media.py` (host only) or `python3 tests/xmqa/xmastreeqa_split.py --set 720` (MartyPC: `make marty` first).
