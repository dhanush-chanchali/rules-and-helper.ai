# KLH Rules AI

A web portal that answers students' questions about the KLH Y25 B.Tech. AI & DS academic regulations. Every answer is generated from passages retrieved from the official PDF, and shows the section and page it came from. If the document does not cover a question, the assistant says so.

Built for the GENesis AI 1.0 Hackathon, Problem 1.

## Run it

You need Python 3.11 or newer, Node.js 20.19 or newer, and [Ollama](https://ollama.com) running (or an API key, see below). About 8 GB of free disk space and 16 GB of memory are enough for the default model.

```sh
./setup.sh    # once: packages, portal build, local model (5 GB), document index
./start.sh    # then open http://localhost:8000
```

If your default `python3` is not suitable, choose another: `PYTHON=python3.14 ./setup.sh`.

After setup, the portal works without internet when it uses Ollama, except for voice input.

## When the rules change

On the Ask page, drop a new PDF on the upload box or click to choose one. It is indexed on the spot and selected in the **Answer from** dropdown. Answers and citations then come only from that document. The official PDF stays available and is the default.

- Limits: 50 MB, 300 pages and 20 uploads. Password-protected files are refused. Uploads are kept in `data/documents/`.
- Any text PDF works. Headings are recognised by size, weight and numbering, so an unusual layout can give less precise section names.
- Scanned pages and image tables are read with the text recognition built into macOS. On other systems those pages are listed as unread. Formulas with symbols such as μ and σ are often misread.
- The evaluation suite always tests the official PDF. Uploaded documents have only had spot checks.

## Academic help

A separate page for study material, such as notes or a chapter. Upload a PDF or Word file (`.docx`) to get:

- a detailed summary, part by part, with an overview, key points and practice questions. It is written once and saved;
- answers to questions about the file, typed or spoken, with their sources.

Study files are kept apart from the rules documents, so they never affect answers on the Ask page. Long files take longer, because every part is read by the model; progress is shown and the summary can be stopped. Bullets and sentences with a number that is not in the file are removed, but other mistakes are possible.

Word files are converted to PDF first. Headings, lists and tables are kept; pictures and equations are not, and page numbers can differ from Word's. Save as PDF to keep them. Old `.doc` files are not supported.

## Ask by voice

Click the microphone and speak. The words appear in the question box, and the question is sent after a 2-second pause. Click the microphone again to send at once, or press Esc to cancel.

Use Chrome or Safari, and allow microphone access. The browser does the speech recognition, which normally needs internet and sends the audio to the browser's maker (Google for Chrome, Apple for Safari). Typing still works offline. Browsers allow the microphone only on `localhost` and `https` addresses.

## Attendance calculator

Enter the classes attended and conducted for each component (lecture, practical, skilling). Each count is multiplied by the component's weight, the attended total is divided by the conducted total, and the overall percentage is rounded up. The page also shows how many classes in a row bring you to the minimum, or how many you can miss. The minimum, the condonation limit and the weights are read from the selected document and link to their source. Rounding up is not in the document, so the page always shows the exact figure too. The arithmetic does not use the language model.

## Put it online

With the portal running, open a second terminal:

```sh
brew install cloudflared   # once
./share.sh                 # prints a public https://....trycloudflare.com address
```

The computer must stay awake and online, because it runs the model. The address changes each time. There is no login: anyone with the address can ask questions, and upload or remove documents, so stop `share.sh` after the demo.

## Choose the language model

Settings live in `.env` (created from `.env.example`). Restart the server after a change.

| Provider | `LLM_PROVIDER` | Also set |
|---|---|---|
| Ollama, local (default) | `ollama` | `LLM_MODEL` |
| Gemini | `gemini` | `LLM_MODEL`, `LLM_API_KEY` |
| OpenAI, Groq, OpenRouter, LM Studio | `openai` | `LLM_MODEL`, `LLM_API_KEY`, `LLM_BASE_URL` |

The Ollama route is the one that has been tested. The other two share one OpenAI-compatible client, which has not been run against a live service. Run the evaluation after switching models.

## How it works

```
PDF -> layout-aware extraction -> section chunks -> ChromaDB + BM25
question -> split into parts -> hybrid search -> rerank -> add rest of section
         -> LLM with numbered passages -> citation and number checks -> answer
```

See [docs/RAG_TECHNICAL_NOTE.md](docs/RAG_TECHNICAL_NOTE.md) for the design and [docs/EVALUATION_REPORT.md](docs/EVALUATION_REPORT.md) for measured results.

```
backend/app/
  ingestion/    PDF extraction, Word conversion, chunking
  retrieval/    document library, ChromaDB index, hybrid search, reranking
  generation/   prompts, LLM providers, answer checks, the RAG flow, summaries
  evaluation/   test runner and report
  api/          REST endpoints
backend/tests/  unit tests
frontend/src/   React portal
data/source/    the official PDF and the transcription of its image tables
evaluation/     test cases and saved results
```

## Test

```sh
cd backend
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest                    # unit tests, no LLM needed
.venv/bin/python -m app.evaluation official   # the 10 official queries
.venv/bin/python -m app.evaluation all        # full suite, rewrites the report
```

The portal's Test results page runs the same evaluation.

## Develop

Run `./start.sh`, then in a second terminal `cd frontend && npm run dev`. API documentation is at http://localhost:8000/docs.

| Endpoint | Purpose |
|---|---|
| `POST /api/chat`, `POST /api/chat/stream` | Ask a question; the second streams the answer |
| `POST /api/ingest` | Re-index the official PDF if it changed (`?force=true` to always rebuild) |
| `GET /api/documents?kind=`, `POST /api/documents?name=&kind=`, `DELETE /api/documents/{id}` | List, upload (file as the request body) and remove documents; `kind` is `rules` or `study` |
| `GET /api/document/status`, `/sections`, `/pages/{n}`, `/pages/{n}/image`, `/file` | One document (`?doc=<id>`, official by default) |
| `GET /api/document/highlights` | The example rules shown on the Ask page |
| `GET /api/document/attendance` | Attendance limits found in the document, for the calculator |
| `GET /api/documents/{id}/summary`, `POST /api/documents/{id}/summary` | Read the saved summary; write one (streamed) |
| `GET /api/health` | Server and model status |
| `POST /api/evaluate`, `GET /api/evaluate/results` | Run the tests, read the results |

## Troubleshooting

- **"Ollama is not running"**: run `ollama serve` or open the Ollama app.
- **"Model ... is not installed"**: run the `ollama pull` command shown in the message.
- **First answer is slow**: Ollama loads the model on the first question and keeps it for an hour. Ask one question before a demo.
- **Port 8000 is in use**: `PORT=8080 ./start.sh`.
- **Startup fails while loading a retrieval model**: run `./setup.sh` once with internet access.
- **Replacing the official PDF file itself**: `data/source/image_tables.json` belongs to this exact PDF. With another file, its tables are used only where the same picture appears again; other image tables are read by text recognition.
