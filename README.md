# Notebook AI — Research Studio

A NotebookLM-inspired study and research application using Python, Streamlit and the official Google Gen AI SDK. It is an independent educational project, not affiliated with Google or NotebookLM.

## Features

- Import multiple searchable PDF, DOCX, TXT or Markdown documents; retain PDF page numbers and Word paragraph/table references.
- Import a public YouTube URL using Gemini video understanding, or paste captions as a fallback. Gemini video notes are **not** verified transcripts.
- Select sources, ask follow-up questions, inspect cited evidence, and search the evidence library.
- Create source overviews, study guides, FAQs, quizzes, flashcards, text mind maps, briefing documents and two-host podcast scripts.
- Download chat and study materials as Markdown with an evidence index.
- Discover models exposed to your API key; manually override the model; test actual generation from the sidebar.
- English, Urdu, Arabic, Hindi, Pashto, French and Spanish output options.

## Architecture

```text
PDF / DOCX / TXT / MD              Public YouTube link / pasted captions
          |                                        |
    Text extraction                       Gemini video notes / text
          +----------------------+-----------------+
                                 |
                   Session source library (Python)
                                 |
                Passage splitting + page/location IDs
                                 |
              Selected evidence + question / studio task
                                 |
                      Gemini Generate Content API
                                 |
           Answer / study artifact + inspectable citations
                                 |
                    Streamlit UI + Markdown exports
```

This version uses a bounded full-context approach, not vector database RAG. It sends all selected passages to the model rather than silently dropping evidence; the model is instructed to cite exact passage IDs. ID validation checks that a cited passage exists, not whether a claim is factually supported. Verify important answers yourself.

## Files

| File | Purpose |
|---|---|
| `app.py` | Streamlit interface, session state and user workflows |
| `core.py` | Python backend: ingestion, grounding, Gemini adapter |
| `requirements.txt` | Runtime dependencies |
| `README.md` | Installation, deployment and testing guide |
| `test_core.py` | Automated offline tests |
| `.gitignore` | Prevents local secrets and caches being committed |

## 1. Get a Gemini API key

1. Open https://aistudio.google.com/apikey and sign into your Google account.
2. Create or select a Google project, then create an API key.
3. Copy the key. Never paste it into GitHub, README, or Python code.
4. Model availability, pricing, quotas and regional restrictions depend on your Google project. Some requests may be billable. See https://ai.google.dev/gemini-api/docs/pricing.

## 2. Upload to GitHub (no terminal needed)

1. Extract the project ZIP. Keep `app.py`, `core.py`, `requirements.txt`, `README.md`, `test_core.py` and `.gitignore` together.
2. Sign into https://github.com and open https://github.com/new.
3. Repository name: `notebook-ai`. Choose Public for a simple class demo (or use a private repository if your Streamlit account permits it). Leave the initialization options unchecked.
4. Create repository. On its initial screen, click **uploading an existing file** (or Add file > Upload files).
5. Upload the actual extracted files, not the ZIP and not an extra parent folder. Include `.gitignore` if visible; no secret file should be uploaded.
6. Enter commit message `Initial Notebook AI project` and click **Commit changes**.
7. Confirm the root contains both `app.py` and `core.py`.

## 3. Deploy on Streamlit Community Cloud

1. Open https://share.streamlit.io and sign in. Connect your GitHub account if prompted.
2. Click **Create app** / deploy a public app from GitHub.
3. Choose your `notebook-ai` repository, branch `main` (or the actual default branch), and main file path `app.py`.
4. Open **Advanced settings** and choose Python 3.12.
5. Choose how users authenticate to Gemini:
   - **Recommended for a public student demo:** leave Secrets empty. Each user supplies their own API key in the app's password field.
   - **Optional for your own controlled app:** paste this TOML into Secrets:

     ```toml
     GEMINI_API_KEY = "PASTE_YOUR_REAL_KEY_HERE"
     ```

     If the app is public, visitors can spend your server-side API quota. Restrict access or omit the shared key.
6. Click Save and Deploy. Streamlit installs requirements automatically.
7. Open the deployed app. Expand **Gemini settings**, enter your key if needed, click **Discover / refresh models**, select a supported Flash or Flash-Lite model and click **Test API connection**. The default ID is just a starting suggestion; discovery is preferred.

Official deployment guide: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy

## 4. Test the deployed app

1. Create `sample.txt` containing: `Photosynthesis uses sunlight, carbon dioxide and water to produce glucose and oxygen.`
2. Upload it, click Add documents, and confirm the Evidence library displays this sentence.
3. Ask: `What are the products of photosynthesis?` Expected: glucose and oxygen, with a citation such as `[S1.1]`.
4. Ask: `What is the capital of France?` Expected: the sources do not provide the answer.
5. Generate a quiz or source overview in Study studio, inspect its citations, then download it.
6. Add a searchable PDF and a DOCX; confirm each appears and that page/paragraph locations are shown.
7. Add a public YouTube URL you are permitted to analyze. Click Analyze YouTube video. If unavailable, use YouTube's Show transcript feature and paste the transcript into the app. Gemini-generated notes are marked separately.
8. Unselect a source, then verify the chat and studio reset. This avoids mixing old answers/citations with a changed source selection.

Expected outputs are acceptance criteria, not claims that live model behavior has already been verified.

## Optional local development

Python 3.12 recommended. In a terminal at the project root:

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux instead:
# source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v test_core.py
python -m py_compile app.py core.py test_core.py
streamlit run app.py
```

Open the local URL printed by Streamlit. Enter your API key in the app or set the `GEMINI_API_KEY` environment variable. You can also create `.streamlit/secrets.toml` locally (ignored by Git).

## Test status at delivery

- **14/14 automated backend tests passed**, using real in-memory PDF and DOCX files, text files, URL parsing, duplicate/limit handling, source chunking, prompt composition, citation validation and mocked model discovery/generation/video API calls.
- Python syntax compilation passed for the frontend, backend and test file.
- Tests executed in Python 3.13.5 with pypdf 5.9.0 and python-docx 1.2.0.
- The delivery environment could not download Streamlit or google-genai because external package access was blocked. No live Gemini API key was available. Streamlit browser execution, live model responses and YouTube accessibility were **not** verified. Complete the deployment acceptance checks above before a project demo.

## Known limitations / troubleshooting

- **404 model not found:** discover models, choose a different returned model, and run Test API connection. Some listed models can still be inaccessible to a project.
- **429 quota:** check your Gemini rate limits and billing. Try a smaller notebook or a supported lower-cost model.
- **YouTube:** Gemini's public-video URL feature is model/access dependent and may fail for private, restricted, long or otherwise unavailable videos. The app generates secondary notes, not exact captions. Manual transcript fallback needs no separate transcript service.
- **Scanned PDF / image-only document:** OCR is not included; use searchable PDFs or extracted text. Images and diagrams in Word or PDF are not analyzed. Old `.doc` must be saved as `.docx`.
- **Limits:** up to 20 sources, 20 MB per file, 500 PDF pages per upload and 180,000 extracted characters per notebook. Context limits vary by model; large notebooks can still cause token limits. The app rejects oversized sources rather than silently truncating their text.
- **Storage:** sources, messages and resources are in Streamlit session state. Reloads/restarts can lose them. Export useful outputs. Changing selected sources clears existing chat and resources. There is no login, database, persistent notebook sharing, true audio generation or graphical mind-map renderer.
- **Privacy:** uploaded text and requests are sent to Google Gemini when generating results; use only material you have permission to process. Do not upload confidential documents to a public demonstration. AI citations are not independently verified.
- **Costs:** Streamlit hosting may be free within its limits; Gemini usage and quotas are separate. Review the pricing before using a shared server key.

References: https://googleapis.github.io/python-genai/ · https://ai.google.dev/gemini-api/docs/generate-content/video-understanding · https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management
