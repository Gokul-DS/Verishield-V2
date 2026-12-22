# VeriShield 2.5 | Scan quality and evidence review

Historical OCR measurements from the pre-team build. See RELEASE.md for current test scope. Keep the existing Phase 5 vault backed up. No account migration, network deployment or model retraining is included.

## Changes for reviewers

- Compressed English labels such as ValidUntil are recognized. Limited O/0 correction is restricted to two labels and triggers manual review. OCR text remains available in the evidence viewer.
- A low-focus or contrast warning calls for comparison with the source. A uniform image is rejected before model inference. Sharpening is deliberately disabled.
- An issue date before birth, after expiry or in the future triggers review. Expiry on or before birth remains a separate check. A typed name differing from the scan triggers review. The name check ignores case and repeated spaces. Name order, punctuation and spelling differences can cause benign warnings.
- In live mode, the displayed identity profile uses extracted values or supported machine-readable fields. Reviewer claims alone cannot fill in missing OCR evidence.
- Single-page, single-scan PDF limit. This does not validate the entire PDF or detect forgery.

## Development measurements

Two local CPU workers, Python 3.12 on Linux. 12 generated English text cards in 10 conditions each: clean, left and right quarter turns, upside down, blur, washed out, tiny print, dim, tilted and compressed JPEG. All 120 image hashes and ground truths match across the baseline and retained runs. Dates are compared with 22 December 2026 using a fixed benchmark rule, independent of the live clock.

| Run | Exact names | Exact births | Exact expiry | Unread expiry | Median OCR time |
| --- | ---: | ---: | ---: | ---: | ---: |
| Phase 5 | 120 | 118 | 116 | 4 | 466.5 ms |
| Rejected sharpening and single-thread experiment | 109 | 120 | 120 | 0 | 709 ms |
| Retained pipeline | 120 | 118 | 120 | 0 | 485 ms |

The retained run classified 60 expired and 60 unexpired dates correctly. The two missed birth dates were blur-1 and blur-4. Compare evaluation/baseline.json, candidate.json (rejected) and results.json. Timing includes OCR and parsing, not upload, full screening or PDF generation. Single-run timing varies with CPU load. No throughput improvement is claimed.

## Typography check

The first 24 font cases exposed 12 missed expiry dates due to monospaced labels. After label handling changed, the rerun included these 24 plus 24 previously unseen bold and italic cases. The 48 produced 48 exact expiry dates, 48 exact birth dates and 47 exact names. The bold reading of Ian Moss as Lan Moss is retained as a known failure. The new name warning needs a reviewer-entered comparison to flag it. See evaluation/font-before.json and fonts.json.

Across 168 distinct synthetic cases, expiry classification produced 84 true positives, 84 true negatives, zero false positives and zero false negatives. These are expiry comparisons only. A date can be classified correctly even when the screening must remain unrated. The development and typography cases reuse layouts and identities and informed tuning. They cannot establish real-world error rates, identity verification, biometric matching or fraud detection performance.

## Reproduction

Install requirements in a Python 3.12 environment. The synthetic evaluator additionally expects DejaVu Sans, Sans Mono, Serif, Sans Bold and Serif Italic font files discoverable by Pillow. Run from the extracted app folder.

    python -m pytest -q -W error
    python evaluate_scans.py new-results.json
    python evaluate_scans.py --holdout new-fonts.json

The --holdout flag selects the font dataset, some of which was subsequently used for tuning. Use new output names to preserve archived evidence. Tests replay recorded OCR text through the parser, compare paired inputs and check field regressions. The original 36-case benchmark.py is separate. Native Windows behavior, physical phones and representative production documents remain unverified.
