---
title: CAT048 Reserved Expansion is decoded from the Appendix A 1.13 JSON spec and is now the default CAT048 definition
author: Diego
date: 2026-12-05
branch: master
cost: { minutes: 16, tokens: 190543 }
id: l-8f25495a
scope: repo
status: active
src: agent
touches:
  - install/config/asterix.ini
  - install/test/test.sh
  - tests/cases.txt
  - asterix/test/test_parse.py
---

## Decided
The CAT048 v1.21 RE item is no longer opaque: it was converted from the asterix-specs JSON (Appendix A edition 1.13, 8 items MD5 M5N M4E RPC ERR RTC CPC GEN48) into a new definitions file, and asterix.ini loads that file instead of the plain 1.21 one. The old 1.21 file stays in install/config for anyone who wants RE opaque.
The Python package keeps one file per category (it loads every XML in its config dir), so its 1.21 copy was replaced by the new file, not added next to it.

## Watch out
- The top-level RE FSPEC is a fixed single byte with 8 presence bits and no FX (fspecByteSize=1); the nested compounds (MD5, M5N, RPC, RTC, CPC, GEN48) use normal FX-extended FSPECs (RTC needs 2 bytes). A part without an FX bit is treated as the last part by the parser, which is what makes the 8-bit top FSPEC work.
- Any test data with a made-up RE must now be valid under Appendix A: the Python test that used "03 7E 6D" (6 items announced, 1 byte of data) was changed to "03 20 04" (M4E, FOEFRI=2).
- cat048_ire.ast is raw input, so its expected outputs in install/test are compared with the timestamp masked (test_compare 4th argument "mask").
- Two JSON descriptions carry literal quotes; they were stripped from BitsName.

In the code: install/config/asterix_cat048_1_21_RE_1_13.xml (+ identical asterix/config copy), install/config/asterix.ini, install/test/test.sh "Test json/txt CAT048 RE", tests/cases.txt ast_048_re, asterix/test/test_parse.py test_ParseCAT048WithRE.
