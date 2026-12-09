# Ask your notes

A small web app where you upload a PDF of your notes and ask questions about it. Answers come only from your notes. If the notes do not contain the answer, it says so.

![Ask your notes](screenshot.png)

Built from scratch in Python as a learning project, mostly on an Android phone.

## How it works

This is a RAG (retrieval-augmented generation) pipeline:

1. **Extract**: read the text from the PDF with `pypdf`.
2. **Chunk**: split the text into overlapping pieces that start and end on whole words.
3. **Embed**: turn each chunk into a vector with the Gemini embedding model.
4. **Retrieve**: embed the question and rank the chunks by cosine similarity (numpy).
5. **Generate**: send the best chunks and the question to a Gemini model, with an instruction to answer only from the notes.

## Example

**Question:** What is Anaconda?

**Answer:** Anaconda is a Python distribution and package/environment manager (conda), not an editor.

**Question:** What is the capital of France? (not in the notes)

**Answer:** I could not find that in your notes.

## Tech

Python, Flask, numpy, pypdf, the Gemini API (embeddings and text generation), gunicorn, Render and GitHub. The Gemini calls are plain HTTP requests made with `urllib`.

## Files

- `notes_qa.py`: the pipeline (Chunker, GeminiEmbedder, VectorRetriever, GeminiAnswerer, NotesQA)
- `app.py`: the Flask website and its page design
- `requirements.txt`: the libraries to install

## Running it

Set these environment variables, then start it with `gunicorn app:app`:

- `GEMINI_API_KEY`: your Gemini API key (required)
- `APP_PASSWORD`: a password that protects the site (recommended)
- `SECRET_KEY`: optional, keeps visitor sessions across restarts

Never commit your keys.

The live demo is password-protected to protect the free API quota. Ask me if you would like to try it.

## Limits

- Free hosting sleeps when idle. Uploaded notes are held in memory and are lost on restart.
- It works best on text PDFs under about 50 pages. Scanned PDFs have no text to read.
- Each visitor's notes are kept separate, for up to 15 visitors at a time.

## Next steps

- Show which part of the notes each answer came from
- Keep notes after the site restarts
- Support several PDFs at once

## What I learned

- Chunking choices change answer quality.
- Embeddings match meaning, where keyword search only matches words.
- A clear instruction keeps a model grounded in the source text.
- Anything the app must say exactly should come from code, not from the model.
- Free APIs need retries and fallbacks.
- Keys belong in environment variables, not in code.

## About

Built by Emma Folarin (https://github.com/emmafolarin06-maker) while learning AI and machine learning.
