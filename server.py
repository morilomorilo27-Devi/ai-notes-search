"""Local JSON API for study-note lookup."""

import json
import os
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler, HTTPServer

from answers import generate_answer
from search import search

MAX_BODY = 8192


def ask(data):
    if not isinstance(data, dict) or data.keys() - {"query", "generate"}:
        return 400, {"error": "Send an object with query and optional generate."}
    query = data.get("query")
    if not isinstance(query, str) or not 1 <= len(query.strip()) <= 500:
        return 400, {"error": "Enter a non-empty query of at most 500 characters after trimming."}
    generate = data.get("generate", False)
    if not isinstance(generate, bool):
        return 400, {"error": "generate must be true or false."}

    query = query.strip()
    sources = search(query)
    result = {"sources": sources, "answer": None}
    if not sources:
        result["message"] = "No matching notes."
    elif generate:
        key = os.getenv("OPENAI_API_KEY", "").strip()
        if not key:
            result["message"] = "Generation requires OPENAI_API_KEY."
        else:
            try:
                result["answer"] = generate_answer(query, sources, key)
            except (OSError, HTTPException, ValueError, KeyError, IndexError, TypeError):
                # Keep local results and never return provider errors or credentials.
                result["message"] = "Answer generation failed. Showing local sources."
    return 200, result


class NotesHandler(BaseHTTPRequestHandler):
    def send_json(self, status, body):
        encoded = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def do_GET(self):
        self.send_json(405, {"error": "Use POST /ask."})

    def do_POST(self):
        if self.path != "/ask":
            return self.send_json(404, {"error": "Use POST /ask."})
        if self.headers.get_content_type() != "application/json":
            return self.send_json(415, {"error": "Use application/json."})
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            size = 0
        if size <= 0:
            return self.send_json(400, {"error": "Expected a JSON body with Content-Length."})
        if size > MAX_BODY:
            return self.send_json(413, {"error": "Body exceeds 8192 bytes."})
        try:
            data = json.loads(self.rfile.read(size).decode("utf-8"))
        except (ValueError, RecursionError):
            return self.send_json(400, {"error": "Invalid UTF-8 JSON."})
        status, body = ask(data)
        self.send_json(status, body)


if __name__ == "__main__":
    with HTTPServer(("127.0.0.1", 8000), NotesHandler) as server:
        print("Listening at http://127.0.0.1:8000/ask (Ctrl+C to stop)")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
