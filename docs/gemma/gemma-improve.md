Gemma 4's multimodal architecture allows the **E2B** and **E4B** models to process audio directly without a separate transcription step. This enables a "single-pass" workflow where the model acts as both the ear and the brain simultaneously.

### 1. Enabling "Thinking Mode"

The "Thinking Mode" is a native reasoning capability that forces the model to generate a chain-of-thought process before providing its final answer.

* **The Trigger**: You activate this by including the `<|think|>` token at the very beginning of your **system prompt**.
* **The Output**: When active, the model outputs its reasoning inside `<|channel>thought\n...<channel|>` delimiters.
* **Function**: In an audio context, this allows the model to "mull over" the specific nuances or ambiguities in the speech before committing to a transcript or an analysis.

### 2. The Single-Turn Prompt Structure

To perform ASR and inference together, you combine the ASR instructions with your analytical requirements in a single message.

* **Modality Order**: For stability, always place the audio placeholder **before** your text instructions.
* **Example Prompt**:
```json
{
  "role": "user",
  "content": [
    {"type": "audio", "audio": "meeting_recording.wav"},
    {"type": "text", "text": "Transcribe this audio accurately. After the transcription, identify the primary speakers and list any action items they agreed upon."}
  ]
}

```


* **Transcript Processing**: The model converts the audio embeddings into text (ASR).
* **Inference Processing**: It then uses those same internal representations to perform the "insight" task (summarization/extraction).



### 3. Practical Constraints for E2B/E4B

* **Context Window**: Audio is heavy; every second of audio consumes roughly **25 tokens**. For longer recordings, ensure you are utilizing the full **128K context window** available on these edge models.
* **Audio Format**: The models are optimized for **16kHz monaural audio**. If you use stereo or high-bitrate files, downsampling them to a single channel can significantly reduce alignment errors.
* **Model Size**: Only the **E2B and E4B** variants natively support audio input. Larger variants like the 31B Dense model are restricted to text and image/video only.
