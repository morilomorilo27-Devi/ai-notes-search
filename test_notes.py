import io
import json
import os
import unittest
from http.client import HTTPConnection
from http.server import HTTPServer
from threading import Thread
from unittest.mock import patch

from search import search
from server import NotesHandler, ask


class SearchTests(unittest.TestCase):
    def test_ranking_and_repeated_words(self):
        matches = search("What is OVERFITTING? Training training!")
        self.assertEqual([(s["title"], s["score"]) for s in matches], [
            ("Overfitting", 2), ("Training and test sets", 1)
        ])

    def test_ties_and_limit(self):
        matches = search("training precision keyword embeddings")
        self.assertEqual([s["title"] for s in matches], [
            "Training and test sets", "Overfitting", "Precision and recall"
        ])

    def test_whole_words_only(self):
        self.assertEqual(search("fit"), [])


class AnswerTests(unittest.TestCase):
    def setUp(self):
        # Never use a real key or contact the provider.
        self.enterContext(patch.dict(os.environ, {"OPENAI_API_KEY": "mock-only"}))
        self.open_url = self.enterContext(patch("answers.urlopen"))

    def test_invalid_input(self):
        for data in [None, [], {}, {"query": 42}, {"query": "  "},
                     {"query": "x" * 501}, {"query": "test", "generate": "true"},
                     {"query": "test", "extra": 1}]:
            with self.subTest(data=data):
                self.assertEqual(ask(data)[0], 400)
        self.open_url.assert_not_called()

    def test_offline_even_with_key(self):
        status, body = ask({"query": "precision"})
        self.assertEqual(status, 200)
        self.assertIn("predicted positives", body["sources"][0]["excerpt"])
        self.assertIsNone(body["answer"])
        self.open_url.assert_not_called()

    def test_no_matches(self):
        for query in ["volcano", "what is the", "???"]:
            status, body = ask({"query": query, "generate": True})
            self.assertEqual(status, 200)
            self.assertEqual(body["sources"], [])
            self.assertIsNone(body["answer"])
            self.assertIn("No matching", body["message"])
        self.open_url.assert_not_called()

    def test_missing_key(self):
        del os.environ["OPENAI_API_KEY"]
        _, body = ask({"query": "precision", "generate": True})
        self.assertTrue(body["sources"])
        self.assertIn("OPENAI_API_KEY", body["message"])
        self.open_url.assert_not_called()

    def test_mocked_generation(self):
        reply = {"choices": [{"message": {"content": "Example answer"}}]}
        self.open_url.return_value = io.BytesIO(json.dumps(reply).encode())
        _, body = ask({"query": "What is recall?", "generate": True})
        self.assertEqual(body["answer"], "Example answer")
        self.open_url.assert_called_once()
        request = self.open_url.call_args.args[0]
        self.assertEqual(request.get_header("Authorization"), "Bearer mock-only")
        messages = json.loads(request.data)["messages"]
        self.assertIn(body["sources"][0]["excerpt"], messages[0]["content"])
        self.assertNotIn("Overfitting", messages[0]["content"])
        self.assertEqual(messages[1]["content"], "What is recall?")

    def test_provider_failure_preserves_sources(self):
        self.open_url.side_effect = TimeoutError("private details")
        status, body = ask({"query": "recall", "generate": True})
        self.assertEqual(status, 200)
        self.assertTrue(body["sources"])
        self.assertIsNone(body["answer"])
        self.assertNotIn("private details", body["message"])


class HttpTests(unittest.TestCase):
    def test_local_api(self):
        # Port zero asks the OS for a free local port.
        with HTTPServer(("127.0.0.1", 0), NotesHandler) as server:
            thread = Thread(target=server.serve_forever)
            thread.start()
            try:
                cases = [
                    ("/ask", "application/json", b'{"query":"recall"}', 200),
                    ("/ask", "application/json", b'{"query":""}', 400),
                    ("/ask", "application/json", b"{", 400),
                    ("/ask", "application/json", b"x" * 8193, 413),
                    ("/ask", "text/plain", b"hello", 415),
                    ("/wrong", "application/json", b"{}", 404),
                ]
                for path, kind, data, expected in cases:
                    with self.subTest(status=expected):
                        client = HTTPConnection(*server.server_address, timeout=3)
                        try:
                            client.request("POST", path, data, {"Content-Type": kind})
                            response = client.getresponse()
                            self.assertEqual(response.status, expected)
                            body = json.load(response)
                            self.assertIn("sources" if expected == 200 else "error", body)
                        finally:
                            client.close()
            finally:
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    unittest.main()
