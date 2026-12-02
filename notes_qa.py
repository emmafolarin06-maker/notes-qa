import re
from collections import Counter
from pypdf import PdfReader
import numpy as np
import json
import urllib.request
import time
import urllib.error


class Chunker:
    def __init__(self, size=200, overlap=50):
        self.size = size
        self.overlap = overlap

    def _snap(self, text, pos):
        # move pos back until it sits on a space or newline
        while 0 < pos < len(text) and not text[pos].isspace():
            pos -= 1
        return pos

    def split(self, text):
        chunks = []
        step = self.size - self.overlap
        for start in range(0, len(text), step):
            begin = self._snap(text, start)
            end = self._snap(text, start + self.size)
            chunk = text[begin:end].strip()
            if chunk:
                chunks.append(chunk)
            if start + self.size >= len(text):
                break
        return chunks


STOPWORDS = {"the", "a", "an", "is", "are", "of", "to", "in",
             "and", "what", "how", "why", "does", "do", "it"}


class Retriever:
    def __init__(self, chunks):
        self.chunks = chunks

    def _words(self, text):
        words = set(re.findall(r"[a-z0-9]+", text.lower()))
        return words - STOPWORDS

    def search(self, question, top_k=3):
        q_words = self._words(question)
        scored = []
        for chunk in self.chunks:
            counts = Counter(re.findall(r"[a-z0-9]+", chunk.lower()))
            score = sum(counts[word] for word in q_words)
            scored.append((score, chunk))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [(s, c) for s, c in scored[:top_k] if s > 0]


class GeminiEmbedder:
    URL = ("https://generativelanguage.googleapis.com/v1beta/"
           "models/gemini-embedding-001:")

    def __init__(self, api_key):
        self.api_key = api_key

    def _post(self, method, body):
        req = urllib.request.Request(
            self.URL + method,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "x-goog-api-key": self.api_key,
                "Content-Type": "application/json",
            },
        )
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def embed(self, text):
        body = {
            "model": "models/gemini-embedding-001",
            "content": {"parts": [{"text": text}]},
        }
        data = self._post("embedContent", body)
        return np.array(data["embedding"]["values"])

    def embed_many(self, texts):
        vectors = []
        for i in range(0, len(texts), 50):
            group = texts[i:i + 50]
            body = {"requests": [
                {
                    "model": "models/gemini-embedding-001",
                    "content": {"parts": [{"text": t}]},
                }
                for t in group
            ]}
            data = self._post("batchEmbedContents", body)
            vectors += [np.array(e["values"]) for e in data["embeddings"]]
        return vectors


class VectorRetriever:
    def __init__(self, chunks, embedder):
        self.chunks = chunks
        self.embedder = embedder
        self.vectors = embedder.embed_many(chunks)

    def search(self, question, top_k=3):
        q = self.embedder.embed(question)
        scored = []
        for vec, chunk in zip(self.vectors, self.chunks):
            denom = np.linalg.norm(q) * np.linalg.norm(vec)
            score = float(np.dot(q, vec) / denom) if denom else 0.0
            scored.append((score, chunk))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [(round(s, 2), c) for s, c in scored[:top_k]]


MODELS = [
    "gemini-flash-lite-latest",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash",
    "gemini-flash-latest",
]

SYSTEM_PROMPT = (
    "Answer the question using only the notes provided. "
    "If the notes do not contain the answer, say you could not find it "
    "in the notes. Keep the answer short and clear."
)


class GeminiAnswerer:
    def __init__(self, api_key, models=MODELS):
        self.api_key = api_key
        self.models = models

    def answer(self, question, chunks):
        notes = "\n\n---\n\n".join(chunks)
        prompt = "Notes:\n\n" + notes + "\n\nQuestion: " + question
        body = json.dumps({
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        }).encode("utf-8")
        for model in self.models:
            url = ("https://generativelanguage.googleapis.com/v1beta/"
                   "models/" + model + ":generateContent")
            req = urllib.request.Request(
                url,
                data=body,
                headers={
                    "x-goog-api-key": self.api_key,
                    "Content-Type": "application/json",
                },
            )
            try:
                data = self._send(req)
            except urllib.error.HTTPError as e:
                print("Model", model, "failed with error", e.code)
                continue
            candidates = data.get("candidates")
            if not candidates:
                return "The model returned no answer."
            parts = candidates[0].get("content", {}).get("parts", [])
            print("(answered by " + model + ")")
            return "".join(p.get("text", "") for p in parts)
        return "All models failed. Try again in a few minutes."

    def _send(self, req):
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                if e.code in (429, 500, 503) and attempt < 3:
                    print("Busy, retrying...")
                    time.sleep(2 * (attempt + 1))
                else:
                    raise


class NotesQA:
    def __init__(self, text, embedder, answerer, size=500, overlap=100):
        self.chunks = Chunker(size, overlap).split(text)
        self.retriever = VectorRetriever(self.chunks, embedder)
        self.answerer = answerer

    def ask(self, question, top_k=3):
        return self.retriever.search(question, top_k)

    def answer(self, question, top_k=3):
        results = self.ask(question, top_k)
        chunks = [chunk for score, chunk in results]
        return self.answerer.answer(question, chunks)


def load_pdf(path):
    reader = PdfReader(path)
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n".join(pages)


text = load_pdf("/storage/emulated/0/Download/notes.pdf")
api_key = input("Paste your Gemini key: ").strip()
qa = NotesQA(text, GeminiEmbedder(api_key), GeminiAnswerer(api_key))
print("Chunks:", len(qa.chunks))
print("\n" * 30)  # pushes your key off the screen

while True:
    question = input("\nAsk a question (or type quit): ").strip()
    if question.lower() == "quit":
        break
    if not question:
        continue
    print("\nAnswer:")
    try:
        print(qa.answer(question))
    except Exception as e:
        print("Something went wrong:", e)text = load_pdf("/storage/emulated/0/Download/notes.pdf")
api_key = input("Paste your Gemini key: ").strip()
qa = NotesQA(text, GeminiEmbedder(api_key), GeminiAnswerer(api_key))
print("Chunks:", len(qa.chunks))
print("\n" * 30)  # pushes your key off the screen

while True:
    question = input("\nAsk a question (or type quit): ").strip()
    if question.lower() == "quit":
        break
    if not question:
        continue
    print("\nAnswer:")
    try:
        print(qa.answer(question))
    except Exception as e:
        print("Something went wrong:", e)
