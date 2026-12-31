# Isolated Blind Model Trial Report

## Protocol

This trial ran an independent external AI model (`gpt-6.3-astra` via OpenAI Codex CLI `--json`) inside a physically isolated clean-room workspace containing only the starter source tree and task environment. Hidden tests, solutions, checkpoints, and audit files were absent during every model turn and were never shown or applied to the trial workspace.

## Measured Results

| Step | Stage | Model | Input / Output Tokens (API Metered) | Wall Time | Outcome |
| ---: | :--- | :--- | :--- | ---: | :--- |
| 1 | blind_model_attempt_M1 | gpt-6.3-astra | 18120 / 2640 | 62.447 s | edited 2 file(s) |
| 2 | blind_model_attempt_M2 | gpt-6.3-astra | 18281 / 7754 | 159.099 s | edited 2 file(s) |
| 3 | blind_model_attempt_M3 | gpt-6.3-astra | 18843 / 177 | 7.431 s | edited 0 file(s) |
| 4 | blind_model_attempt_M4 | gpt-6.3-astra | 18370 / 73 | 5.791 s | edited 0 file(s) |
| 5 | blind_model_live_grading | gpt-6.3-astra (cumulative clean-room diff) | 0 / 0 | 28.937 s | exit 1;  Container v3live19239blind-verify-run-6f27797f87bc Created  / live check failed: KeyError('replayed') |

## Calibration Summary

- Total API-metered tokens consumed: `73614` input tokens, `10644` output tokens.
- Distinct files modified autonomously by the blind model: `4` (`workspace/backend/main.py, workspace/frontend/src/App.tsx, workspace/frontend/src/api.ts, workspace/frontend/src/types.ts`).
- Complete unified diff preserved in `audit/model_trial_diff.patch` (`37596` bytes), verified clean with `git apply --check`.
- Final blind model live grading outcome: `exit 1` (`exit 1;  Container v3live19239blind-verify-run-6f27797f87bc Created  | live check failed: KeyError('replayed')`).
