# Sentira

**A local, voice-enabled AI research prototype for conversational interaction, speech analysis and mental-health-related text classification.**

![Python](https://img.shields.io/badge/Python-Backend-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-API-009688?logo=fastapi&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-Deep%20Learning-EE4C2C?logo=pytorch&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-Local%20Inference-222222)
![Status](https://img.shields.io/badge/Status-Research%20Prototype-64748B)

## Overview

Sentira brings speech recognition, conversational AI, acoustic feature analysis and independently trained research models into a single local application. Its objective is to explore how speech and language technologies can support future mental-health research through a simple, interactive interface.

The project combines pretrained AI components with original model training and evaluation. It runs locally and does not require a cloud LLM API key.

## Features

- Hands-free English voice interaction with automatic listening and spoken replies.
- Context-aware conversation using Qwen through Ollama.
- Fine-tuned Whisper speech recognition and a selectable local English speaking voice.
- Animated particle orb that responds to microphone and assistant activity.
- Live acoustic measurements: pitch, loudness, speech rate, pause share and speaking duration.
- Live text-topic tracking and automatically loaded research classification percentages.
- Session reports, optional browser-local conversation history and data export.
- Emergency support panel, with support contacts for India.

## System architecture

```mermaid
flowchart TD
    A[Voice input] --> B[Fine-tuned Whisper Base]
    A --> C[Acoustic measurements]
    B --> D[Conversation text]
    T[Typed input] --> D
    D --> E[Qwen 2.5 1.5B via Ollama]
    E --> F[Local text-to-speech]
    F --> G[Spoken response]
    D --> H[Live topic tracking]
    C --> I[Session report]
    H --> I
    S[Controlled research text] --> J[Scratch-trained TextCNN]
    J --> K[Research classification report]
    R[Authorized research recordings] --> L[eGeMAPS feature extraction]
    L --> M[Logistic regression research model]
```

The application keeps live session measurements separate from experimental disorder-category scores. The acoustic research checkpoint is retained for controlled research and is not used to estimate a live speaker's health.

## Models and research contributions

| Component | Model / method | Role |
| --- | --- | --- |
| Speech recognition | Whisper Base + LoRA | Transcribes English speech |
| Conversation | Qwen 2.5 1.5B Instruct via Ollama | Generates contextual responses |
| Text classification | TextCNN trained from scratch | Classifies mental-health-related research text |
| Acoustic research | 88 eGeMAPS features + Logistic Regression | Explores depression-related patterns in interview recordings |
| Speech synthesis | Browser speech synthesis | Reads responses using an installed local English voice |

### Text classification

The TextCNN was trained on a balanced selection of posts from the Reddit Mental Illness-82 dataset using Kaggle. Its five output categories are Depression, Anxiety, PTSD, OCD and Other. Text preprocessing, learned embeddings, one-dimensional convolution, max pooling and a fully connected classifier allow it to recognize patterns in text. Softmax produces normalized category scores.

The labels represent discussion categories rather than verified patient diagnoses. In the current application, the CNN evaluates controlled research text; its percentages do not represent an individual's likelihood of having a disorder. Live topic tracking instead reports the proportion of user turns containing selected everyday topic words.

### Speech recognition and acoustic research

Whisper Base was adapted using FP32 LoRA on DAIC-WOZ interview speech. The acoustic research pipeline uses 88 eGeMAPS features with imputation, scaling and logistic regression. These are separate experiments: speech recognition measures transcription quality, while acoustic research explores statistical relationships in the interview corpus.

A Qwen LoRA experiment on AnnoMI was also conducted. Its adapter is not active in the current application; the conversational engine uses the original local instruction-tuned Qwen model.

## Recorded experimental results

| Experiment | Metric | Result |
| --- | --- | ---: |
| Whisper Base | Validation WER | 21.85% |
| Fine-tuned Whisper | Validation WER | 18.52% |
| Whisper Base | Held-out WER | 11.39% |
| Fine-tuned Whisper | Held-out WER | **7.10%** |
| Fine-tuned Whisper | Held-out CER | 4.31% |
| TextCNN | Test Macro F1 | **72.50%** |
| TextCNN | Balanced accuracy | **72.81%** |
| Acoustic model | Exploratory pooled ROC-AUC | 0.648 |

WER and CER are word and character error rates (lower is better). The held-out Whisper recordings are from the historical DAIC-WOZ development split, not an independent official test set. The acoustic ROC-AUC is exploratory; no independent final clinical evaluation has been established. These are recorded experiment results, not newly reproduced benchmarks.

See [experiment metrics](docs/metrics.json) and the [acoustic research model card](docs/audio-research.md) for additional details.

## Getting started

### Existing Windows installation

1. Ensure Ollama is running and `qwen2.5:1.5b` is installed.
2. Keep the existing `.venv` and authorized local model files intact.
3. Double-click `Sentira_Launch.bat`.
4. Open **http://127.0.0.1:8765/#live** in your browser.

The launcher checks the environment and model files without automatically downloading weights. Stop the server with `Ctrl+C` before restarting it.

### Fresh installation

Prerequisites: Git, Python, Ollama, a compatible PyTorch installation and a browser with microphone and local speech-synthesis support.

```powershell
git clone https://github.com/vickbhor/Sentira.git
cd Sentira
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-models.txt
ollama pull qwen2.5:1.5b
.\.venv\Scripts\python.exe scripts/download_base_models.py --model whisper
```

Install the appropriate CPU or CUDA build of PyTorch for the target machine as needed. The commands above obtain the public dependencies and base models only. Restore the authorized private research checkpoints and Whisper adapter separately, using the directory layout below. Start Ollama and run `Sentira_Launch.bat`.

### Local model files

```text
models/
├── whisper/
│   ├── base/       # Public Whisper Base weights
│   └── adapter/    # Trained LoRA adapter and processor files
├── text/
│   └── aura_topic_cnn.pt
└── research/
    └── phase3_full_egemaps_research_only.joblib
```

The trained weights, restricted datasets and personal recordings are not distributed through this source repository. Obtain authorized access before using or redistributing research artifacts. A fresh clone alone cannot reproduce every model-backed feature.

## Repository structure

```text
Sentira/
├── backend/           # FastAPI, inference, acoustic analysis and safety
├── frontend/          # HTML, CSS, JavaScript and particle animation
├── docs/              # Recorded metrics and research model card
├── scripts/           # Base-model downloads and smoke tests
├── tests/             # API and JavaScript tests
├── requirements.txt
├── requirements-models.txt
├── requirements-dev.txt
├── Sentira_Launch.bat  # Windows launcher
├── start_windows.bat
├── start.sh
└── README.md
```

## Testing

From the project directory with the local environment and required authorized weights:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/check_models.py
.\.venv\Scripts\python.exe scripts/check_research_models.py
```

The repository also includes JavaScript tests under `tests/` that can be run with Node.js. Smoke tests verify that models load and execute; they are not clinical validation. Microphone behavior, speech playback and inference latency should be checked on the target computer.

## Responsible use and limitations

Sentira is an academic research prototype, not a clinical diagnostic, screening or treatment system. Use supervisor-approved, non-personal research examples. The CNN's category percentages are not disease probabilities. Voice measurements alone cannot establish a psychological condition, and the audio and text model scores are not combined into a clinical risk score.

The application uses localhost, with optional browser-local history. Saved history is not encrypted by the application; do not enter or save private or clinical information. The emergency panel offers support contacts but cannot guarantee detection of emergencies or make calls automatically. Further validation and qualified oversight are necessary before any clinical use.

## Future work

- Evaluate the text classifier on independently annotated conversational examples.
- Investigate calibration, generalization and class-specific performance.
- Evaluate the acoustic model on independent, authorized recordings.
- Improve conversational latency, response quality and voice naturalness.
- Explore multimodal research using appropriately validated evaluation protocols.

---

**Sentira** — A student-built research project exploring conversational AI, speech technology and mental-health-related language patterns.
