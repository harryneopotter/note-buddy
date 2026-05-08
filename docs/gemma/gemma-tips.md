For processing audio files between **2–10 minutes** with **Gemma 4 E4B**, the primary consideration is the balance between the native **30-second clip limit** and the model's **128K context window**. While the model excels at multimodal reasoning, you will need to structure your input to accommodate the technical boundaries of the audio encoder.

### Token Consumption and Capacity

At the native rate for Gemma 4, audio is processed at a cost of **25 tokens per second**.

* **2 Minutes:** ~3,000 audio tokens.
* **10 Minutes:** ~15,000 audio tokens.
* **Context Efficiency:** Since the E4B variant features a **128K context window**, even a 10-minute file consumes only about **11%** of the total available context, leaving ample room for long-form transcriptions and complex reasoning output.

### The 30-Second Clip Constraint

The native audio understanding capability of Gemma 4 (and E2B) is technically optimized for clips with a **maximum length of 30 seconds**. To process your 2–10 minute targets effectively, you must utilize a **chunking and interleaving** strategy:

* **Segmenting:** Break the audio into 30-second segments.
* **Interleaving:** Pass these segments as a sequence of audio blocks within a single user message.
* **Prompt Structure:** ```json
"content": [
{"type": "audio", "audio": "chunk_01.wav"},
{"type": "audio", "audio": "chunk_02.wav"},
...
{"type": "text", "text": "Analyze the full sequence of audio above..."}
]
```
This allows the model to "hear" the entire 10-minute span across its attention mechanism while staying within the encoder's 30-second training limit.


```



### Technical Optimization for E4B

To ensure stability during these long multimodal passes, maintain the following technical standards:

* **Formatting:** Continue using the **16kHz monaural** downsampled format.
* **Normalization:** Ensure 32-bit float format with samples normalized to the **[-1, 1] range** to avoid activation spikes that can trigger the repetition collapse mentioned earlier.
* **Thinking Mode:** For 10-minute files, activating the `<|think|>` mode is highly recommended. It allows the model to synthesize insights from multiple segments before generating the final JSON output, significantly improving the coherence of action-item extraction across chunk boundaries.

For your current scale (up to 10 minutes), this single-model approach is robust, provided you handle the 30-second segmenting via your `ingest.py` or `asr.py` pipeline stages.
