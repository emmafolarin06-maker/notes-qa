import re


class Chunker:
    def __init__(self, size=200, overlap=50):
        self.size = size
        self.overlap = overlap

    def split(self, text):
        chunks = []
        step = self.size - self.overlap
        for start in range(0, len(text), step):
            chunk = text[start:start + self.size]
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
            score = len(q_words & self._words(chunk))
            scored.append((score, chunk))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [(s, c) for s, c in scored[:top_k] if s > 0]


class NotesQA:
    def __init__(self, text, size=150, overlap=30):
        self.chunks = Chunker(size, overlap).split(text)
        self.retriever = Retriever(self.chunks)

    def ask(self, question, top_k=3):
        return self.retriever.search(question, top_k)


notes = ("Inheritance lets a class reuse the methods of another class. "
         "Encapsulation keeps data private inside an object. "
         "Polymorphism lets different classes share the same method name.")

qa = NotesQA(notes)
print(qa.ask("What does inheritance do?"))
print(qa.ask("How do subclasses get behavior from parents?"))
