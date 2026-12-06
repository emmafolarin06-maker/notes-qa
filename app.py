import io
import os
from flask import Flask, request, render_template_string, Response
from notes_qa import *

api_key = os.environ.get("GEMINI_API_KEY")
if not api_key:
    api_key = input("Paste your Gemini key: ").strip()
    print("\n" * 30)  # pushes your key off the screen

embedder = GeminiEmbedder(api_key)
answerer = GeminiAnswerer(api_key)
state = {"qa": None}

app = Flask(__name__)
PASSWORD = os.environ.get("APP_PASSWORD", "")


@app.before_request
def check_password():
    if not PASSWORD:
        return None
    auth = request.authorization
    if not auth or auth.password != PASSWORD:
        return Response("Password needed", 401,
                        {"WWW-Authenticate": 'Basic realm="Notes Q&A"'})
    return None


PAGE = """
<!doctype html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Notes Q&amp;A</title>
</head>
<body style="font-family: sans-serif; max-width: 600px;
             margin: 20px auto; padding: 0 12px;">
<h2>Notes Q&amp;A</h2>
<form method="post" action="/upload" enctype="multipart/form-data">
  <p>Upload a PDF of your notes:</p>
  <input type="file" name="pdf" accept="application/pdf">
  <p><button type="submit">Upload</button></p>
</form>
{% if message %}<p><b>{{ message }}</b></p>{% endif %}
{% if loaded %}
<hr>
<form method="post" action="/ask">
  <p>Ask a question about your notes:</p>
  <input type="text" name="question" value="{{ question }}"
         style="width: 100%; padding: 8px; box-sizing: border-box;">
  <p><button type="submit">Ask</button></p>
</form>
{% endif %}
{% if answer %}
<h3>Answer</h3>
<p style="white-space: pre-wrap;">{{ answer }}</p>
{% endif %}
</body>
</html>
"""


def show(message="", question="", answer=""):
    return render_template_string(
        PAGE,
        message=message,
        question=question,
        answer=answer,
        loaded=state["qa"] is not None,
    )


@app.route("/")
def home():
    return show()


@app.route("/upload", methods=["POST"])
def upload():
    f = request.files.get("pdf")
    if not f or not f.filename:
        return show("Please choose a PDF first.")
    try:
        text = load_pdf(io.BytesIO(f.read()))
        if not text.strip():
            return show("No text found. This PDF may be a scan.")
        state["qa"] = NotesQA(text, embedder, answerer)
    except Exception as e:
        return show("Something went wrong: " + str(e))
    return show("Loaded " + f.filename + ": " + str(len(text))
                + " characters, " + str(len(state["qa"].chunks)) + " chunks.")


@app.route("/ask", methods=["POST"])
def ask():
    question = request.form.get("question", "").strip()
    if state["qa"] is None:
        return show("Upload a PDF first.")
    if not question:
        return show("Please type a question.")
    try:
        answer = state["qa"].answer(question)
    except Exception as e:
        return show("Something went wrong: " + str(e), question)
    return show("", question, answer)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
