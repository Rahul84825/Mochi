# MOCHI — Autonomous AI Desktop Assistant & Reasoning Brain

**MOCHI** is a native, local-first voice assistant and autonomous desktop copilot engineered in Python 3.14 and PyQt6 for Windows 11 (with Ubuntu compatibility).

## Desktop companion on Windows

Run **Start Mochi.cmd** or `python mochi.py` for the Windows desktop companion.
It starts the microphone and a tray icon. Click the icon to recall Mochi or
right-click to type a command, pause listening, or quit. Say “Mochi, undergo”
to hide him and “Hey Mochi” to call him back. Hiding keeps the microphone on.
Drag Mochi above a desktop file, folder or message box to land there.

The native app uses Node.js (tested with v24) for the shared command router,
and Qt for the desktop overlay. It runs with no browser or preview server.
Speech recognition uses the cached faster-whisper-base model with tiny.en as
fallback. Set `MOCHI_WHISPER_MODEL=small` for the heavier model if available.
Audio stays local. To rebuild the bundled animations after changing cat.js,
run `python scripts/build_mochi_frames.py` with Chrome installed.

For the optional web preview run `python mochi.py --web` after quitting the tray
app. The preview uses http://127.0.0.1:8765/ and stops listening when closed.

Try “Hey Mochi”, “How's your day?”, “Tell me a programming joke”, “Another one”
or “Knock knock”. The companion uses the original SocialEngine and short-lived
conversation context. It does not execute arbitrary system commands. The full
assistant still starts with main.py.

Say "nap" to pause commands. With the microphone enabled, speech is still
transcribed locally to detect the wake name or phrases like "wake up" or
"rise and shine". Ordinary conversation, clicks and dragging leave Mochi asleep.
Use the Wake button or type the wake name if the mic is off.

### Windows commands in the companion

Prefix voice commands with "Mochi". Typed commands need no prefix. The local
`/assistant` endpoint reuses the original router, Windows executor, verified
drafts and active-window screen reader. Try "What apps are open?", "Read my
screen", "Read my desktop", "Battery status", "Switch to Antigravity", or
"Open ChatGPT in Chrome". Screen reading uses accessible text and local OCR.
The desktop popup shows up to three lines. Longer results open in the web view.
Use "Mochi, yes, send it" only after a verified draft. Terminal, power and
other unrestricted operations aren't exposed through this companion.

- "Suggest an anime wallpaper" or "Show me a rainy wallpaper" previews one
  of four bundled images. "Change my wallpaper" asks for a style. Say "another
  one" to cycle through the anime scenes, "apply it" to use the preview or
  "cancel" to dismiss it. Say "Mochi, restore my wallpaper" to go back.
  If Mochi restarts, wallpaper undo can recover the immediately preceding
  image when Windows history still matches a bundled wallpaper.
- "My desktop is a mess" previews a compact, alphabetical arrangement of
  folders, shortcuts and files. Say "apply layout" to reposition icons.
  This requires one display and Auto arrange icons off. File paths stay intact.
- Previews expire in 90 seconds. Cancel to leave things alone. "Mochi, undo
  layout" and "Mochi, undo wallpaper" restore the previous positions or image
  in the same server session. Keep the same icons and source image available.

For the optional natural voice, run `python scripts/setup_mochi_voice.py` once
on Windows x64 and restart Mochi. It uses local Piper voices. Amy is the lighter
default. Try "Mochi, change the voice to male" for Ryan, or "switch to a female
voice" to switch back. The settings menu remembers the selection. Text stays local. Set `MOCHI_VOICE=system` before
launch to use the Windows voice instead.

Say "Mochi, start study mode" to bring up ChatGPT in Chrome and Antigravity IDE.
Say "Mochi, open this project in Antigravity" with a folder selected in the
foreground Explorer window, or name a project such as "open Mochi in Antigravity".
Without an Explorer selection the current Explorer folder or last project is used.
"Mochi, start gaming mode" offers Valorant alone or with Discord. It leaves
the Windows power plan unchanged.

For optional offline conversation on Windows x64, run
`python scripts/setup_mochi_chat.py` once to download llama.cpp and the quantized
Qwen2.5 1.5B model (about 1.1 GB) into %LOCALAPPDATA%\Mochi\chat.
Try "Hey Mochi, suggest a ten-minute study break" followed by "Something outside?"
within 30 seconds. Short commands and common greetings use local rules.
The text model starts on demand, keeps up to three exchanges in memory and
unloads after three minutes of model inactivity. Its replies cannot run commands.

In desktop mode, release the pointer on a visible shortcut or folder with room
above it. Covered icons and the top row without headroom are skipped. Mochi tracks
the bottom taskbar as it slides in and out.

---

### Play a practice game

Say "Mochi, play chess with me" or "play chess as black". Use a physical board
or a blank analysis board and move both sides yourself. Say "pawn to e4", "knight
to f3", "castle kingside" or "pawn to e8 promote to queen". Turn sound on to hear
the reply. "Repeat your move", "undo move" (one turn including the reply), "new
chess game" and "stop chess" work in the same tab. Reloading resets the game.
Mochi does not read or click another board. The opponent is unrated and uses a
two-ply search. Legal moves come from [chess.js 1.4.0](https://github.com/jhlywa/chess.js)
(BSD-2-Clause, see vendor/chess.LICENSE). Run `node --test tests/chess.test.mjs` to test.

## 1. ARCHITECTURE AT A GLANCE

MOCHI combines three distinct intelligence layers to maximize speed, reliability, and cognitive power:

```
┌────────────────────────────────────────────────────────────────────────┐
│                        MOCHI THREE-LAYER CORE                         │
├────────────────────┬──────────────────────────────────┬────────────────┤
│ Layer              │ Engine & Technology              │ Latency Profile│
├────────────────────┼──────────────────────────────────┼────────────────┤
│ Layer 1: Reflex    │ Native Windows APIs & Local OS   │ < 50ms         │
│ Layer 2: Context   │ Offline Conversational Engine    │ < 100ms        │
│ Layer 3: Cognition │ NVIDIA Nemotron 3.5 Bolt (Fast)  │ 700ms - 1800ms │
└────────────────────┴──────────────────────────────────┴────────────────┘
```

1. **Layer 1 — Deterministic Reflex Core:** Near-zero-latency local execution for launching apps, focusing windows, controlling audio/power, navigating web destinations via Chrome/Brave CDP, and capturing screenshots. Completely bypasses cloud LLMs.
2. **Layer 2 — Contextual Conversation & Memory:** Resolves anaphoric pronouns (`"it"`, `"its"`, `"re-explain"`, `"give another example"`), preserves active learning topics across intervening OS commands, and provides conversational etiquette.
3. **Layer 3 — Multimodal AI Reasoning Brain:** Connects to NVIDIA Nemotron for deep technical explanations, C++ algorithms, Data Structures (DSA), problem solving, and gaming strategy (Valorant, Clash Royale).

---

## 2. KEY CAPABILITIES

- **Universal Research & Live Knowledge Engine:** Autonomous multi-stage research engine (DuckDuckGo, RSS, deep page and document extraction, claim verification, conflict resolution, and numbered citations `[1]`, `[2]`). Supports India-first retail price tracking (₹ INR, Amazon India, Flipkart), technology releases, programming documentation, news, gaming patch notes, and comparisons.
- **Enterprise-Grade Research Security & Truthful Verification:** SSRF protection with forward DNS resolution verification (`_verify_dns_resolution`), safe 3-hop redirect inspection (`SafeRedirectHandler`), syndicated PR copy discounting, and transparent e-commerce bot protection classification (`SEARCH_RESULT_PRICE` vs `VERIFIED_PRODUCT_PAGE_PRICE`).
- **Sub-Second Cloud AI & Anti-Hallucination Pipeline:** Sub-second Time-to-First-Token (~744ms) via NVIDIA Nemotron Bolt/Lightning, multi-factor Whisper repetition and compression ratio filtering, and dynamic prompt stripping (85% smaller payload).
- **Universal Application Discovery:** Introspects installed Windows applications, steam games, UWP apps, and development environments.
- **Idempotent Turn Management & Sleep Lifecycle:** Single-response lifecycle with cooperative task cancellation, in-place streaming chat card updates, and zero late-response leakage during Sleep Mode.
- **Instant Explanation Resumption:** Structured multi-sentence progress tracking capable of instantly pausing and resuming technical explanations in 0.5ms without redundant remote LLM calls.
- **Intelligent Desktop Perception (UIA):** Discovers and distinguishes document editors (Notepad), code editors (Antigravity IDE, VS Code), and prompt boxes (ChatGPT, Gemini).
- **Ask-Before-Send Security Gate:** Enforces cryptographic draft binding (SHA-256) and explicit confirmation before sending any external message or web submission.
- **Robust Audio Hot-Swapping:** Continuously monitors Windows audio endpoints, seamlessly transitioning wake-word listening between headphones (e.g. Noise Buds N1 Pro) and Realtek laptop microphones without dropping state.
- **Categorized Command Palette (`Ctrl+K`):** Searchable launcher providing immediate access to all registered capabilities, diagnostic tools, and system hubs.

---

## 3. QUICK START

### Prerequisites
- **OS:** Windows 11 (AMD64) recommended, Ubuntu 22.04+ compatible.
- **Python:** Python 3.10 to 3.14.
- **Hardware:** Microphone and audio output device.

### Installation
```bash
# Clone the repository
git clone --branch codex/desktop-command-targets https://github.com/Rahul84825/Mochi.git
cd Mochi

# Create the project environment (Windows PowerShell)
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
```

### Configuration
Configure your environment in `.env` or open the in-app AI settings panel (`Ctrl+Shift+A`):
```env
# Cloud AI Provider (NVIDIA Nemotron)
NVIDIA_API_KEY=nvapi-your-key-here
NVIDIA_MODEL=nvidia/nemotron-3.5-bolt-e4b

# Speech & Voice Settings
JARVIS_WAKEWORD_ENGINE=mochi
TTS_PROVIDER=edge
```

### Launching MOCHI
```bash
# Launch GUI Desktop Dashboard
python main.py

# Launch Headless Voice Core (Console Mode)
python main.py --headless
```

### Voice Controls & AI Mode

Say “Hey Mochi, what can you do?” to hear the local feature catalogue. “Jarvis” remains a wake alias. Existing JARVIS_ environment variable names remain valid.

### Optional Ubuntu reasoning host

Keep the HUD, wake word, microphone, transcription and application control on Windows. A second computer can serve the existing Ollama provider. Start by testing a single short query and compare the time to an answer with the Windows setup.

1. On Ubuntu, install [Ollama for Linux](https://docs.ollama.com/linux). Run `ollama run llama3.2` and confirm a local prompt works. This is the default Ollama model in Mochi. Record the CPU, RAM and GPU with `lscpu`, `free -h` and, if installed, `nvidia-smi`.
2. With SSH access to Ubuntu, run `ssh -N -L 127.0.0.1:11435:127.0.0.1:11434 user@ubuntu-host` in Windows PowerShell, substituting your login and hostname. Keep this terminal open. The model service can stay on Ubuntu loopback.
3. In another PowerShell window in the Mochi checkout, run the following for a single session.

```powershell
Invoke-RestMethod http://127.0.0.1:11435/api/tags
$env:OLLAMA_HOST = "http://127.0.0.1:11435"
$env:JARVIS_AI_PROVIDER = "ollama"
python main.py
```

Check that the response lists the model before launching Mochi. Disable cloud providers in AI settings if you want to prevent cloud fallback. The model receives the prompts and context sent to the provider. Close the session to return to your usual environment.

### Additional voice commands

- **Activate AI Mode:** Say `"switch to AI mode"`, `"enable AI mode"`, or `"ask Nemotron"` (header displays `✦ AI MODE`). Technical queries route to Nemotron; local commands still execute locally.
- **Deactivate AI Mode:** Say `"exit AI mode"`, `"disable AI mode"`, or `"return to normal mode"` (header displays `● NORMAL MODE`).
- **Natural Affirmative Commands:** Speak naturally: `"Yes, open Chrome"`, `"Sure, open Notepad"`, `"Please check my battery"`.
- **Negations & Cancellations:** Say `"No, cancel that"` or `"Actually don't open Chrome"` to safely abort commands.
- **Educational Follow-ups:** Ask `"explain binary search"`, execute any intervening command like `"open Notepad"`, then say `"give another example"` or `"in C++"` — MOCHI preserves the educational topic seamlessly.

---

## 4. KEYBOARD SHORTCUTS

| Shortcut | Description |
| :--- | :--- |
| `Ctrl+K` | Open Categorized Command Palette & Capability Hub |
| `Ctrl+Shift+A` | Open AI Provider Settings & Model Selector |
| `Ctrl+Shift+R` | Open Universal Research & Live Knowledge Hub |
| `Ctrl+Shift+C` | Open Project Architecture & Codebase Explorer |
| `Ctrl+Shift+L` | Open Virtual Testing Room & Simulation Lab |
| `Ctrl+Shift+S` | Open Visual Screen Intelligence Panel |
| `Ctrl+Shift+P` | Open Accent & Pronunciation Settings |
| `Ctrl+Shift+M` | Open Spotify Control Suite |
| `Space` | Immediate Manual Voice Trigger (Bypasses wake word) |
| `Escape` | Close active dialogs or cancel pending operations |

---

## 5. DOCUMENTATION DIRECTORY

- [Windows feature verification](docs/windows-feature-verification.md) lists each registered command and the evidence collected.
- [Architecture](docs/architecture.md) describes the desktop app.
- [Voice baseline](MOCHI_VOICE_BASELINE_AUDIT.md) documents earlier voice checks.

- **[BACKLOG.md](BACKLOG.md):** Active engineering backlog and future implementation roadmap.
- **[CHANGELOG.md](CHANGELOG.md):** Version history, bugfixes, and release candidate milestones.

---

## 6. LICENSE & GOVERNANCE

Engineered for local-first autonomy, user privacy, and system security on Windows 11.

