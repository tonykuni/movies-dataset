VERITAS INTELLIGENCE ANALYTICS
牘｜Veritas ReportNova · VRN BigEngine 20261201 v0103

**Add-only union of two operator uploads (2026-11-30, 「並非二取一 而視功能只增不減補強」)**
- `VRN_Validated_20261130_v0101` (full loop pipeline, DB / Parquet round-trip, validated evidence)
- `VRN_BigEngine_20261130_v0102` (nine-grid extraction hub: MDL267 · ENG439 · ENG440)

v0102 already contains every v0101 code path: 0 v0101 files lost, the same definitions in every shared module, and v0101 config keys ⊂ v0102. So the union code is v0102 plus the Round-1 host fixes below. Both packages' evidence is kept on the host only (data boundary). `Delivery_Manifest.json` lists every file with its sha256.

## Run (host, Windows)

Unzip `VRN_BigEngine_20261201_v0103_source.zip` into its own folder (not over an existing VRN test folder). Run it from a Python environment that has PyMuPDF, pdfplumber, python-docx, pandas, pyarrow, duckdb and Tesseract (`via_core_312` was used):

```
python VRN_Integration\VRN_MDL262_SystemManager.py loop --samples <sample folder> --work <work folder>
```

Other verbs: `register` · `audit` · `status` · `monitor --work <folder>` · `extract --document <pdf> --mode auto|single|dual` · `verbs`.

## Fixes (found on the Windows host; the uploads were tested on Linux only)

| Fix | Module(s) | Cause | Effect |
|---|---|---|---|
| R1-1 incremental register | `VRN_ENG402_RuntimeRegistry.describe` | every `register` re-parsed, compiled and dumped all 46 modules | a module whose sha256 is unchanged reuses its prior AST rows. `describe` went from 108 s to 0.2 s and `manager_tests` from 337 s to 98 s, and the `test_existing_function_ids_survive_insertion` timeout (60 s limit) now passes |
| R1-2 LF-normalised source pins | `VRN_ENG401_SharedSSOT.text_hash` (new) · `VRN_MDL264_Control` · `VRN_MDL265_Recovery` · `VRN_MDL266_Regression` | pins are LF hashes, but a Windows checkout is CRLF, so all 21 pinned sources read as "版本不同" | the regression harness runs. Bundle-owned files are LF, so their hashes are unchanged |
| P1 filename-aware result cache (Codex on #817) | `VRN_MDL265_Recovery.recover_one` · `native_document` | cache reuse was keyed on bytes + runtime only, while the database engine derives ticker/date/FileID from the filename | a renamed copy now recomputes its document result (page OCR checkpoints are still reused); new `manager_tests/test_cache_identity.py` fails before the fix and passes after |
| P1 filename-aware inputs (Codex on #817, 2nd thread) | `VRN_MDL263_ProcessLoop.inputs` | inputs were merged on the SHA-256 of the bytes alone, so `2330_20261101.docx` and `2317_20261102.docx` with identical bytes became one job and the second ticker/date/FileID was never extracted | jobs are keyed on bytes **and** filename: same-name copies in other folders stay aliases; a different report filename is its own job. New `manager_tests/test_input_identity.py` (3 tests); `test_inputs_deduplicate_and_avoid_output` now expects 3 jobs. Register re-pinned (function ids unchanged), Module_Inventory row updated |

## Host verification (Windows 11 · via_core_312 · Python 3.12.12)

- `manager_tests` 46 passed · `recovery_tests` 11 passed (final code)
- Filename-aware inputs fix (2026-12-01, container only): `test_input_identity` 3/3 + `test_cache_identity` 1/1, three runs; the rest of `manager_tests` fails here the same way as before the fix because PyMuPDF is absent. **Host re-run of `manager_tests` / `recovery_tests` still needed.**
- regression harness over main's VRN tree: baseline 154 run, 1 FAIL (`test_small_publishers_on_both_sides_exclude_body`) → integrated 154 run, OK (3 skipped: data-dependent NODATA / DB)
- `register` PASS 54/54 · `audit` PASS · accelerator loaded at run time
- real `loop` over the operator's sample folder (97 PDF + 7 DOCX): see the `loop` row of `VRN_BigEngine_Matrix.html`. Until it finishes, that row is YELLOW

## Open items (not closed, listed)

- 11 `SWALLOW` sites (except blocks whose body is only pass/continue) from VCGC `read`. They are listed, not auto-fixed
- `VRN_ENG434_BorrowedSupport:53` uses `exec(compile(<verified AST>))`. It stays as is under ruling 12
- `rapidocr_onnxruntime` is absent from via_core_312. `cv2` is present, and ruling 13 keeps VRN's existing cv2
- The operator still has to walk the Windows U/I with the mouse
