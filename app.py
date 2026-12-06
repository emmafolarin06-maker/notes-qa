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
</body>
</html>
"""


@app.route("/")
def home():
    return render_template_string(PAGE, message="")


@app.route("/upload", methods=["POST"])
def upload():
    f = request.files.get("pdf")
    if not f or not f.filename:
        return render_template_string(PAGE, message="Please choose a PDF first.")
    try:
        text = load_pdf(io.BytesIO(f.read()))
        if not text.strip():
            return render_template_string(
                PAGE, message="No text found. This PDF may be a scan.")
        state["qa"] = NotesQA(text, embedder, answerer)
    except Exception as e:
        return render_template_string(PAGE, message="Something went wrong: " + str(e))
    message = ("Loaded " + f.filename + ": " + str(len(text))
               + " characters, " + str(len(state["qa"].chunks)) + " chunks.")
    return render_template_string(PAGE, message=message)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
