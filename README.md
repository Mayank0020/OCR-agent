# AI Screen Context Agent

An open-source, local-first assistant that understands what is happening on your screen over time.

The system continuously captures the visible screen, extracts text and context, stores searchable memory, understands what changed, and answers questions about what you were doing.

## What This Project Does

Your system continuously:

- captures the visible screen
- extracts text and UI understanding
- stores contextual memory
- understands what changed
- answers questions about what you were doing

## Core Features

### Phase 1 - MVP

1. **Live Screen Capture**

   Captures the screen every few seconds.

   Examples:

   - browser
   - VSCode
   - PDFs
   - terminal
   - Notion
   - YouTube subtitles

2. **OCR + Vision Understanding**

   Extracts:

   - visible text
   - headings
   - code
   - buttons
   - charts
   - tables

3. **Context Memory**

   Stores:

   - screenshots
   - OCR text
   - embeddings
   - timestamps
   - application names

4. **Semantic Search**

   Ask:

   - "What was I reading yesterday?"
   - "Where did I see that PPO example?"
   - "What terminal error did I get earlier?"

5. **AI Summarization**

   Examples:

   - summarize current screen
   - summarize current coding session
   - summarize meeting notes

### Phase 2 - Implemented Foundation

- **Scroll-aware memory**: detect scrolling, avoid duplicate screenshots, stitch content together, maintain continuity.
- **App awareness**: know Chrome, VSCode, Slack, terminal, PDFs, and more.
- **Voice interaction**: ask "What was I doing 20 minutes ago?"
- **Coding assistant mode**: if VSCode is detected, explain errors, summarize files, suggest fixes.
- **Meeting mode**: if Zoom/Meet is detected, transcribe, summarize, extract action items.
- **Autonomous workflow agent**: for example, "Open the PPO config I was editing yesterday."

## Architecture

```text
Screen Capture Engine
        |
        v
OCR + Vision Processing
        |
        v
Context Extraction Layer
  - app name
  - visible text
  - entities
  - timestamps
        |
        v
Embedding + Memory System
  - SQLite FTS
  - optional SentenceTransformers embeddings
        |
        v
LLM Reasoning Layer
  - optional Ollama/local LLM
  - extractive fallback summaries
        |
        v
Chat Interface / Agent
```

## Quick Start

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
```

Optional packages for stronger OCR and embeddings:

```powershell
pip install pytesseract sentence-transformers requests
```

Optional package for voice interaction:

```powershell
pip install SpeechRecognition PyAudio
```

You also need the Tesseract OCR executable installed if you want `pytesseract` OCR. Without it, the agent still captures screenshots and stores metadata, but OCR text will be empty until an OCR provider is available.

## Run It

Capture your screen every 5 seconds:

```powershell
screen-agent capture --interval 5
```

Capture one frame:

```powershell
screen-agent capture-once
```

Capture after a delay so you can switch to the window you want remembered:

```powershell
screen-agent capture-once --delay 3
```

Search memory:

```powershell
screen-agent search "PPO example"
```

Summarize recent context:

```powershell
screen-agent summarize --minutes 30
```

Show an app-aware timeline with continuity/change labels:

```powershell
screen-agent timeline --minutes 60
```

Ask the agent:

```powershell
screen-agent ask "What terminal error did I get earlier?"
```

Ask about the current screen. This captures a fresh screenshot before answering:

```powershell
screen-agent ask "What is happening on my screen?"
```

If you are running the command from a terminal, use a delay and switch to the target window:

```powershell
screen-agent ask "What is happening on my screen?" --delay 3
```

Coding assistant mode:

```powershell
screen-agent code
screen-agent code --question "explain the error on my screen"
```

Meeting mode:

```powershell
screen-agent meeting --minutes 90
```

Voice interaction:

```powershell
screen-agent voice
```

Autonomous workflow target finding:

```powershell
screen-agent workflow "Open the PPO config I was editing yesterday"
```

For safety, the workflow command reports the best matching target first instead of opening files automatically.

## Phase 2 Behavior

- Scroll-aware memory compares each new capture to the previous capture from the same app/window.
- Similar captures are marked as `scroll_or_minor_change`.
- Exact text duplicates are marked as `duplicate_text`.
- Each capture gets a continuity key and stitched text trail.
- App awareness classifies memories into modes such as `coding`, `reading`, `meeting`, `conversation`, `writing`, and `general`.
- Coding mode scans recent VSCode/terminal memory for visible files, errors, tracebacks, warnings, and recent code text.
- Meeting mode scans Zoom/Meet/Teams context for readable meeting text and possible action items.
- Voice mode listens for a spoken question when optional microphone dependencies are installed.

## Data Location

By default, data is stored in your user home folder:

```text
C:\Users\<you>\.screen_agent\
  memory.sqlite3
  screenshots/
```

Override it with:

```powershell
$env:SCREEN_AGENT_HOME = "D:\screen-agent-memory"
```

## Privacy Notes

This MVP is local-first. Screenshots and extracted text stay on your machine unless you explicitly configure a remote LLM or sync the data directory yourself.

Because this observes your screen, pause capture before viewing passwords, private messages, secrets, or sensitive documents.
