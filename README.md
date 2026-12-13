# Sentira — direct local research configuration

## Start on the existing Windows installation

Stop the previous server with Ctrl+C. Extract the update into the existing Sentira directory and replace matching files. Keep `.venv` and `models` intact. Start `Sentira_Launch.bat` (or `start_windows.bat`) and open http://127.0.0.1:8765/#live. No mode or model selection is required. Use only for supervisor-approved non-personal research demonstrations; the checkbox confirms permission and approval. Start Live begins the local English greeting and microphone cycle. Typed messages send on Enter. Stop Live ends microphone capture.

## Active configuration

- Conversation: existing local Ollama `qwen2.5:1.5b`, instruction-tuned public model, no LoRA.
- Speech recognition: existing `models/whisper/base` Whisper Base with the original trained LoRA adapter in Transformers. This differs from the old v16 faster-whisper runtime but reuses the already downloaded weights and installed packages. The first turn loads Whisper into memory.
- Research: trained Text CNN checkpoint for fixed fictional dialogue category scores; historical 88 eGeMAPS + Logistic Regression artifact retained, not run on personal short recordings. Live pitch, loudness, pauses and speaking time remain actual acoustic measurements. The live dashboard and report show measured acoustics and explicitly mentioned conversation topics, not personal illness estimates. Research inference is available separately in Settings. The emergency button and automatic urgent-language flag show Indian support contacts and stop live listening; they do not place a call or guarantee detection.
- Whisper LoRA is active; Qwen LoRA is inactive and retained only as a research backup. See `docs/metrics.json` and `docs/audio-research.md` for historical experiment results.

The launcher checks Ollama and existing Whisper base and adapter files, uses localhost only, and never downloads a model or installs packages. If port 8765 is busy, stop the old Sentira process before restarting. If Ollama is unavailable, start the installed Ollama application and verify `ollama list`. The standard path for Whisper is `models/whisper/base`; the backend also supports `SENTIRA_MODELS` for custom paths. The package includes the existing private Whisper adapter and both research checkpoints, but not the public base weights. Keep these files local. For new installations, set up the existing Python environment with `requirements-models.txt`, install Ollama and obtain the public base models separately. `scripts/download_base_models.py --model whisper` is available if Whisper is genuinely absent. Existing installations do not need this step.

## Research boundaries

The prototype is not a psychiatrist or clinical decision system. Ordinary task-related conversation may use follow-up questions; ambiguous initial check-ins have a short scripted non-clinical response. Serious concerns retain safeguards. Research scores from the CNN are dataset classification scores rather than disease probabilities. Use neutral examples and do not enter private or clinical information. No public deployment. Local browser history remains opt-in. Speech synthesis requires an installed local English voice. Complete reply playback is turn-based, not streaming.

## Verification

Run `python -m pytest -q` with the existing development dependencies; local model smoke checks are available via `scripts/check_models.py`. Actual Windows microphone, model inference and response timing must be checked on the target PC. No training weights are modified by this update.

## Dashboard and conversation history

The brain-shaped activity indicator shows listening, processing and speaking states. About Sentira documents the direct Ollama pipeline and research limitations. Numbered decorative section labels are removed. Enable optional local history on Live, History or Settings to save completed non-personal examples. Current/last completed transcripts are available in memory until the page reloads. History stores at most 15 example sessions, supports individual deletion and clearing all saved history, and stores no raw audio. Browser storage is not encrypted by this app; do not save personal or clinical material. Settings lets you select and preview an installed local English voice; Automatic prefers recognizable female voice names, and falls back to an available local English voice. Actual voice quality depends on the OS and browser.

### Conversation wording review (wording-review-1)
The live panel and completed report now include limited, explicit first-person wording matches for everyday worry, low mood, tiredness, sleep difficulty and concentration difficulty. They are derived locally from user turns, not assistant replies, and include the matched phrase for context review. They are not a symptom classifier, diagnosis, severity measure or probability. The matcher is conservative and can miss or misunderstand paraphrases, context, negation and transcription errors. No supported match does not mean no concerns exist. The existing CNN remains a separate corpus-classification research artifact. The speech pipeline and checkpoints are unchanged. See `docs/wording-review-verification.md`.

### Condition names in the live panel
The panel and session report track explicit condition names in user example text, including negated and educational mentions. No personal condition or probability is inferred. The data export includes the same flags. Existing consent, emergency safeguards and research-only model evaluation are unchanged.

### Controlled research classification report
Open Research classification, select a fixed fictional example, and generate actual CNN text-category percentages. The highest-scoring category is shown alongside an exploratory dataset-pattern threshold and a review notice. Print and JSON export are separate from session reports. No live transcript is submitted to the classifier and no individual disease prediction is generated.

### Compact classification panel
The Live and Research classification pages use one fixed research text via the existing read-only research endpoint. Click Classify text; no example selector is needed. Percentages are not based on live personal conversations.
