
Here is how to combine audio input, the Pāṇinian (*kāraka*) structural logic, and GBNF grammar for your pipeline.

### 1. The Pāṇinian System Prompt

To implement the Pāṇini Project’s approach, you must redefine your "Action Extraction" instruction as a relational mapping task. This forces the model to move from prose to causal structure.

**System Instruction:**

> "Extract action items from the provided audio. For each action, you must identify the following **Kārakas**:
> * **Kartā (Agent):** Who is performing the action?
> * **Karma (Object):** What is the specific goal or data being modified?
> * **Karaṇa (Instrument):** What tool or platform is required? (e.g., Slack, Jira, Email)
> * **Sampradāna (Purpose):** Why is this being done?
> * **Adhikaraṇa (Locus):** Where or when does this occur? (e.g., File path, deadline)
> * **Apādāna (Source):** What is the origin or cause of this task?"
> 
> 

### 2. The GBNF Grammar (`actions.gbnf`)

To ensure the output is 100% valid JSON and follows this structure, use a grammar file. This prevents the model from adding "here is the list" or other conversational filler.

```gbnf
root   ::= "[\n" (action (",\n" action)*)? "\n]"
action ::= "  {\n"
           "    \"kartā\": " string ",\n"
           "    \"karma\": " string ",\n"
           "    \"karaṇa\": " string ",\n"
           "    \"sampradāna\": " string ",\n"
           "    \"adhikaraṇa\": " string ",\n"
           "    \"apādāna\": " string "\n"
           "  }"
string ::= "\"" [^\"]* "\""

```

### 3. The Implementation (Audio-First Interleaving)

Since you are targeting **10-minute files**, you must chunk them into **30-second segments** (16kHz mono) and interleave them in the prompt. Place the audio before your text instructions for maximum stability.

**The CLI Command (CPU Optimized):**
Use `-t 6` to stay on the Performance-cores of your 12600 and `-c 32768` to handle the large context of a 10-minute file.

```bash
./llama-server \
  -m gemma-4-e4b-it-Q4_K_M.gguf \
  --mmproj gemma-4-E4B-it.mmproj-q8_0.gguf \
  -t 6 -c 32768 \
  --grammar-file actions.gbnf

```

**The Multi-Chunk Prompt Logic:**
In your `src/pipeline/insights.py` (from your roadmap), your request payload should look like this:

```json
{
  "messages": [
    {
      "role": "user",
      "content": [
        {"type": "audio", "audio": "chunk_01.wav"},
        {"type": "audio", "audio": "chunk_02.wav"},
        {"type": "text", "text": "Apply the Pāṇinian Kāraka roles to extract actions from the audio sequence above."}
      ]
    }
  ]
}

```

### Why this works for your Prototype:

1. **Deterministic Validation:** Your **`validate.py`** stage can now simply check for the presence of the `kartā` and `karma` keys. If they are empty, the action is automatically flagged for review.
2. **Participant Resolution:** The `kartā` field directly feeds into your **`participants.py`** module. Instead of the model "guessing" who said what, the *kāraka* constraint forces it to explicitly attribute the action to a speaker ID.
3. **Accuracy:** By using the `q8_0` projector and GBNF, you eliminate the "repetition collapse" and "hallucinated prosing" that often plague small multimodal models on CPU.
