import re
from collections import Counter
from pypdf import PdfReader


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


class NotesQA:
    def __init__(self, text, size=150, overlap=30):
        self.chunks = Chunker(size, overlap).split(text)
        self.retriever = Retriever(self.chunks)

    def ask(self, question, top_k=3):
        return self.retriever.search(question, top_k)


def load_pdf(path):
    reader = PdfReader(path)
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n".join(pages)


text = load_pdf("/storage/emulated/0/Download/notes.pdf")
print("Characters:", len(text))

qa = NotesQA(text, size=500, overlap=100)
print("Chunks:", len(qa.chunks))

question = input("Ask a question: ")
results = qa.ask(question)

if not results:
    print("No match found.")
for score, chunk in results:
    print("Score:", score)
    print(chunk)
    print("-" * 30)
