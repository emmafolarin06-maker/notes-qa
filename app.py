import io
import os
import urllib.error
from flask import Flask, request, session, redirect
from flask import render_template_string, Response
from notes_qa import *

api_key = os.environ.get("GEMINI_API_KEY")
if not api_key:
    api_key = input("Paste your Gemini key: ").strip()
    print("\n" * 30)  # pushes your key off the screen

embedder = GeminiEmbedder(api_key)
answerer = GeminiAnswerer(api_key)

MAX_VISITORS = 15
MAX_CHARS = 120000
visitors = {}

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or os.urandom(24)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024
PASSWORD = os.environ.get("APP_PASSWORD", "")


@app.before_request
def check_password():
    if not PASSWORD:
        return None
    auth = request.authorization
    if not auth or auth.password != PASSWORD:
        return Response("Password needed", 401,
                        {"WWW-Authenticate": 'Basic realm="Ask your notes"'})
    return None


PAGE = """
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ask your notes</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&amp;family=Caveat:wght@600&amp;display=swap">
<style>
  :root {
    color-scheme: light dark;
    --paper: #fafbff;
    --rule: #d9e2f2;
    --ink: #1d2433;
    --muted: #586174;
    --margin: #d5486e;
    --mark: #ffe45c;
    --card: #ffffff;
    --unit: 32px;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --paper: #161a24;
      --rule: #232a3b;
      --ink: #e9edf6;
      --muted: #a2abbd;
      --margin: #e0708f;
      --mark: #e8c94a;
      --card: #1e2330;
    }
  }
  * { box-sizing: border-box; }
  html { background: var(--paper); }
  body {
    margin: 0;
    min-height: 100vh;
    color: var(--ink);
    font-family: "Atkinson Hyperlegible", system-ui, sans-serif;
    font-size: 17px;
    line-height: var(--unit);
    background-color: var(--paper);
    background-image:
      linear-gradient(to right, transparent 17px, var(--margin) 17px,
                      var(--margin) 19px, transparent 19px),
      repeating-linear-gradient(to bottom, transparent 0, transparent 31px,
                      var(--rule) 31px, var(--rule) 32px);
  }
  main { max-width: 620px; padding: var(--unit) 16px var(--unit) 36px; }
  h1 {
    margin: 0;
    font-family: "Caveat", "Segoe Print", cursive;
    font-weight: 600;
    font-size: 46px;
    line-height: 64px;
  }
  h2 { margin: 0; font-size: 17px; font-weight: 700; line-height: var(--unit); }
  p { margin: 0 0 var(--unit); }
  .lede, .file, .fine { color: var(--muted); }
  .fine { font-size: 15px; }
  input[type="file"], input[type="text"] {
    display: block;
    width: 100%;
    height: 48px;
    margin: 0 0 16px;
    padding: 0 12px;
    font: inherit;
    color: var(--ink);
    background: var(--card);
    border: 2px solid var(--ink);
    border-radius: 6px;
  }
  input[type="file"] { padding: 6px 8px; }
  input[type="file"]::file-selector-button {
    margin-right: 12px;
    padding: 8px 12px;
    font: inherit;
    font-weight: 700;
    color: var(--paper);
    background: var(--ink);
    border: 0;
    border-radius: 4px;
  }
  button {
    height: 48px;
    margin: 0 0 16px;
    padding: 0 24px;
    font: inherit;
    font-weight: 700;
    color: var(--paper);
    background: var(--ink);
    border: 0;
    border-radius: 6px;
    cursor: pointer;
  }
  button:disabled { opacity: 0.6; cursor: wait; }
  :focus-visible { outline: 3px solid var(--margin); outline-offset: 2px; }
  .q { margin: 0; font-weight: 700; }
  .msg, .answer {
    margin: 0 0 var(--unit);
    padding: 16px 16px;
    background: var(--card);
    border-left: 6px solid var(--mark);
    white-space: pre-wrap;
  }
  .msg { border-left-color: var(--margin); }
</style>
</head>
<body>
<main>
  <h1>Ask your notes</h1>
  <p class="lede">Upload a PDF of your notes, then ask questions. Answers come only from what is in your notes.</p>

  {% if message %}<p class="msg" role="status">{{ message }}</p>{% endif %}

  <h2>Your notes</h2>
  <form method="post" action="/upload" enctype="multipart/form-data" data-busy="Reading your notes&hellip;">
    <input type="file" name="pdf" accept="application/pdf" aria-label="Choose a PDF">
    <button type="submit">Upload notes</button>
  </form>
  {% if loaded %}<p class="file">Ready: {{ file }}</p>{% endif %}

  <h2>Your question</h2>
  {% if loaded %}
  <form method="post" action="/ask" data-busy="Looking through your notes&hellip;">
    <input type="text" name="question" value="{{ question }}" placeholder="What do my notes say about&hellip;" aria-label="Your question" autocomplete="off">
    <button type="submit">Ask</button>
  </form>
  {% else %}
  <p class="lede">Upload a PDF first, then ask your question here.</p>
  {% endif %}

  {% for turn in history %}
  <p class="q">{{ turn.q }}</p>
  <p class="answer">{{ turn.a }}</p>
  {% endfor %}

  <p class="fine">Your notes are sent to Google's Gemini service to find answers. Do not upload anything private.</p>
</main>
<script>
  document.querySelectorAll("form[data-busy]").forEach(function (form) {
    form.addEventListener("submit", function () {
      var button = form.querySelector("button");
      button.textContent = form.dataset.busy;
      setTimeout(function () { button.disabled = true; }, 0);
    });
  });
</script>
</body>
</html>
"""


def get_visitor():
    sid = session.get("sid")
    if sid not in visitors:
        sid = os.urandom(8).hex()
        session["sid"] = sid
        visitors[sid] = {"qa": None, "file": "", "history": []}
        while len(visitors) > MAX_VISITORS:
            visitors.pop(next(iter(visitors)))
    return visitors[sid]


def friendly(e):
    print("Error:", repr(e))
    if isinstance(e, urllib.error.HTTPError) and e.code in (429, 503):
        return "The AI service is busy. Wait a minute and try again."
    return "Something went wrong. Please try again."


def show(message="", question=""):
    v = get_visitor()
    return render_template_string(
        PAGE,
        message=message,
        question=question,
        file=v["file"],
        loaded=v["qa"] is not None,
        history=list(reversed(v["history"])),
    )


@app.route("/")
def home():
    return show()


@app.route("/upload", methods=["POST"])
def upload():
    f = request.files.get("pdf")
    if not f or not f.filename:
        return show("Choose a PDF first.")
    try:
        text = load_pdf(io.BytesIO(f.read()))
    except Exception as e:
        print("Error:", repr(e))
        return show("We could not read that file. Make sure it is a PDF.")
    if not text.strip():
        return show("We could not find any text in this PDF. It may be a "
                    "scan or photos of pages. Try a PDF with selectable text.")
    if len(text) > MAX_CHARS:
        return show("This PDF is too long for the free version. "
                    "Try one under about 50 pages.")
    try:
        qa = NotesQA(text, embedder, answerer)
    except Exception as e:
        return show(friendly(e))
    v = get_visitor()
    v["qa"] = qa
    v["file"] = f.filename
    v["history"] = []
    return redirect("/")


@app.route("/ask", methods=["POST"])
def ask():
    v = get_visitor()
    question = request.form.get("question", "").strip()
    if v["qa"] is None:
        return show("Upload a PDF first.")
    if not question:
        return show("Type a question first.")
    try:
        answer = v["qa"].answer(question)
    except Exception as e:
        return show(friendly(e), question)
    answer = answer.replace("**", "")  # remove markdown bold markers
        if answer.strip(" .`*\n") == "NOT_FOUND":
        answer = "I could not find that in your notes."
    answer = answer.replace("NOT_FOUND", "I could not find that in your notes")
    v["history"].append({"q": question, "a": answer})
    v["history"] = v["history"][-10:]
    return redirect("/")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
