# Gemma 4 Direct-Audio Spike Plan

## Purpose

Test whether Gemma 4 E4B direct audio input can improve or simplify the current CTAE pipeline without weakening reliability.

This is an isolated spike. It must not replace the current working `WhisperX -> llama.cpp/Gemma text extraction` pipeline unless it matches or beats the current baseline on action precision, assignee accuracy, and deadline accuracy.

## Current Baseline

Current winning pipeline:

- ASR and diarization: WhisperX
- Insight/action extraction: Gemma 4 E4B Q4_K_M through llama.cpp
- JSON reliability: GBNF grammar-constrained generation
- Best prompt: role-strict
- Current measured result: 100% parse success, high action precision, improved assignee accuracy

The direct-audio experiment must be compared against this baseline, not judged in isolation.

## Non-Goals

Do not refactor the main pipeline during this spike.
Do not remove WhisperX.
Do not modify production routes or worker flow.
Do not expand the eval set during this spike unless needed to run the tiny test set.
Do not optimize UI around direct-audio until results justify it.

## Key Risk

Gemma 4 E2B/E4B supports native audio in the official model family, but runtime support is the uncertainty. The current stack uses llama.cpp/GGUF/grammar. Direct audio may require multimodal projector support, a different runtime path, or may not preserve grammar-constrained JSON generation.

The first question is not quality. The first question is: can the runtime accept audio reliably?

## Test Assets

Use 3-5 short WAV clips first:

- 10-30 second clean speech clip
- 10-30 second noisy clip
- 10-30 second two-speaker clip
- optional 30 second real capture-device clip
- optional one clip with dates and commitments

Audio format:

- 16 kHz
- mono
- WAV
- normalized consistently

For longer 2-10 minute tests, split into 30-second chunks only after the short-clip smoke test passes.

## Stage 0: Setup Check

Goal: confirm direct audio can be sent to the selected Gemma runtime.

Tasks:

- Identify exact runtime path: llama.cpp server, Transformers, or another runtime.
- Confirm whether audio input works with the current GGUF and whether an `mmproj` file is required.
- Confirm whether grammar-constrained generation still works with audio input.
- Record command, model file, projector file if used, runtime version, and failure logs.

Pass criteria:

- Runtime accepts a 10-30 second WAV without server error.
- Model returns any coherent transcription-like text.

Stop criteria:

- Runtime cannot accept audio after reasonable setup.
- Audio works only in a path that cannot run locally on target hardware.
- Audio path breaks grammar/JSON in a way that cannot be recovered with validation.

## Stage 1: ASR Smoke Test

Goal: test direct audio transcription only.

Prompt:

- Audio first.
- Text instruction second.
- Ask only for transcript.
- No JSON.
- No thinking mode.
- No action extraction.

Example instruction:

```text
Transcribe this speech segment accurately in its original language. Output only the transcript text. Preserve names, dates, times, amounts, and commitments exactly when possible.
```

Compare against:

- WhisperX transcript on the same clips
- manual reference transcript if available

Metrics:

- names preserved
- dates/times preserved
- commitments preserved
- obvious omissions
- hallucinated content
- latency

Pass criteria:

- Direct Gemma transcript is close enough to WhisperX on clean speech.
- No major hallucinations.
- Names/dates/commitments are not worse than WhisperX on the tiny set.

Stop criteria:

- Direct transcript drops names, dates, or commitments more often than WhisperX.
- Hallucinations appear in short clips.
- Latency is much worse without quality gain.

## Stage 2: Short-Clip Action Extraction

Goal: test audio-to-actions on short clips after ASR smoke test passes.

Prompt:

- Audio first.
- Text instruction second.
- Use the role-strict assignee rule.
- Ask for structured JSON only if runtime can constrain or validate it.
- Keep thinking mode off initially.

Action correctness requires:

- correct action existence
- correct assignee
- correct action intent
- correct deadline/date when present
- no unsafe hallucinated actions

Compare against:

- current `WhisperX -> Gemma role-strict` output on same clips

Metrics:

- parse success
- strict action precision
- candidate recall
- assignee accuracy
- deadline accuracy
- latency

Pass criteria:

- Strict action precision matches current pipeline.
- Assignee accuracy is not worse.
- Deadline accuracy is not worse.
- No hallucinated executable actions.

Stop criteria:

- JSON reliability drops below current grammar-constrained path.
- Action precision drops.
- Assignee or deadline extraction regresses.

## Stage 3: 30-Second Chunk Interleaving

Goal: test whether multi-chunk audio behaves coherently before trying 2-10 minute files.

Input:

- 2-4 chunks of 30 seconds each
- all audio blocks before text instruction

Prompt shape:

```json
[
  {"type": "audio", "audio": "chunk_01.wav"},
  {"type": "audio", "audio": "chunk_02.wav"},
  {"type": "text", "text": "Analyze the full sequence above..."}
]
```

Test for:

- chunk boundary loss
- duplicated actions
- speaker continuity
- date consistency
- action ownership across chunks

Pass criteria:

- No obvious boundary confusion.
- No duplicate actions caused by chunking.
- Assignees remain stable across chunks.

Stop criteria:

- Model treats chunks as separate unrelated clips.
- Model loses speaker continuity.
- Duplicates or misses actions around chunk boundaries.

## Stage 4: Thinking Mode A/B

Goal: test whether thinking mode improves action correctness enough to justify latency and parsing complexity.

Only run this after Stage 2 or 3 passes.

Variants:

- direct audio without thinking
- direct audio with thinking

Rules:

- Do not include thought content in downstream history.
- Parse only final answer.
- Record extra latency.

Metrics:

- action precision
- assignee accuracy
- deadline accuracy
- parse reliability
- latency

Pass criteria:

- Thinking mode improves a meaningful metric without hurting parse reliability or latency too much.

Stop criteria:

- Thinking output complicates JSON parsing.
- Latency increases without correctness gain.
- Output becomes less deterministic.

## Stage 5: Decision Gate

Direct-audio Gemma can move forward only if it meets one of these outcomes.

Outcome A: Replace ASR candidate

- Direct audio transcription matches or beats WhisperX on key fields.
- Latency is acceptable.
- Works reliably on target runtime.

Outcome B: Supplemental verifier

- Direct audio is not good enough to replace WhisperX, but catches useful action/assignee/deadline issues.
- Use it as a verifier or second-pass checker later.

Outcome C: Reject for now

- Runtime friction, weak ASR, poor JSON reliability, or worse action metrics.
- Keep current staged pipeline.

Default outcome should be C unless direct evidence supports A or B.

## Required Report

At the end of the spike, write a short report with:

- runtime used
- model path and projector path if any
- commands used
- clips tested
- transcription comparison
- action extraction comparison
- latency comparison
- pass/fail by stage
- recommendation: replace, supplement, or reject

## Success Standard

The direct-audio path must beat or match the current staged pipeline on the product-critical metrics:

- strict action precision
- assignee accuracy
- deadline accuracy
- JSON/parse reliability
- latency acceptable for local/on-prem usage

Elegance of a single-model workflow is not enough. Reliability wins.
