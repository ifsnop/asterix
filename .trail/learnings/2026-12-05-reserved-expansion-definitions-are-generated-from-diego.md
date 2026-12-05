---
title: Reserved Expansion definitions are generated from the asterix-specs JSON with our own converter and never edited by hand
author: Diego
date: 2026-12-05
branch: feat/cat048-re-1-13
cost: { minutes: 1, tokens: 2478 }
id: l-f50277f3
scope: repo
status: active
src: agent
touches:
  - tests/run_tests.sh
---

## Decided
RE items are produced by a converter of our own that reads the current asterix-specs JSON format ("tag"/"contents", tag AsterixExpansion) and writes only the RE DataItem into a copy of an existing category XML. The JSON source is committed next to the converter and a test regenerates every listed definition and fails if the committed RE item differs, so a hand edit or a converter change that alters output is caught.
Header comment lines of the XML (Modified: ...) are outside the RE item and stay manual; the converter copies everything outside the RE item byte for byte, which is what makes the check idempotent.

## Tried and ruled out
Extending the upstream asterixjson2xml.py instead: it was written for the older asterix-specs JSON layout ("type", "catalogue", "spare" keys) and has no rendering of the --ref input, so adapting it meant rewriting it; a separate RE-only converter was smaller and left the upstream script untouched for future syncs.

## Watch out
- Unsupported constructs (Dependent rules, Explicit/Bds inside the expansion, RepetitiveFx, counters other than 1 byte, full AsterixBasic categories) stop the converter with an error on purpose: add support and check with real data before using it for them.
- The top-level expansion FSPEC has no FX (fspecByteSize bytes, 8 presence bits each); nested compounds do have FX.
- A failing "specs" check means: regenerate with --base, do not patch the XML.

In the code: asterix-specs-converter/asterixexpansion2xml.py, asterix-specs-converter/expansions/ (JSON + generated.txt manifest "JSON|XML"), tests/run_tests.sh section_specs; regenerate: python3 asterix-specs-converter/asterixexpansion2xml.py asterix-specs-converter/expansions/<json> --base install/config/<xml> -o install/config/<xml>
