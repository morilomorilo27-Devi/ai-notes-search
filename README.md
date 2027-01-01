# Study Notes Q&A

A small learning project for the Datalentech Junior AI Engineer roadmap.
Ask a question about the sample AI notes and inspect the most relevant
passages. By default the service runs offline and returns the sources for
you to read. You can optionally ask OpenAI to draft an answer from them.

## Run on Windows

Use Python 3.13 and PowerShell. The project uses only the standard library.
No installation step, account or API key is needed for local search.

In the first PowerShell window, start the server.

```powershell
Set-Location D:\ai-notes-search
python --version
python -B server.py
```

Keep that window open. In a second PowerShell window, try a question.

```powershell
$url = 'http://127.0.0.1:8000/ask'
$body = @{ query = 'What is recall?' } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri $url -ContentType 'application/json' -Body $body | ConvertTo-Json -Depth 5
```

The offline response looks like this.

```json
{
  "sources": [
    {
      "title": "Precision and recall",
      "excerpt": "Precision measures how many predicted positives are correct. Recall measures how many actual positives the classifier finds.",
      "score": 1
    }
  ],
  "answer": null
}
```

Use Ctrl+C in the first window to stop the server.

## Run the offline tests

```powershell
Set-Location D:\ai-notes-search
python -B -m unittest -v
```

The tests start their own temporary loopback server. They cover ranking,
ties, input errors, missing keys, no matches, a simulated OpenAI response
and a timeout. The generation tests replace the network call with a mock.
They need no internet connection and do not verify the live API.

## How a question travels through the code

1. **server.py** accepts POST /ask on 127.0.0.1 only. It checks the request
   before searching. The function ask() can also be tested without HTTP.
2. **search.py** reads **notes.json** once at startup. Each of the five
   notes is short enough to return its full text as the excerpt. Restart
   the server after editing the notes.
3. Search ignores case, splits on punctuation and spaces, and drops a small
   list of common English words. A set keeps each word only once. Each
   distinct query word found in the title or text adds one point.
   For example, "overfitting training training" gives Overfitting two
   points and Training and test sets one point. Repetition adds no points.
4. Search returns up to three positive scores, highest first. Ties keep
   the file order. This makes the ranking easy to check by hand.
5. **answers.py** runs only if generation was requested, a key is available
   and at least one note matched. It sends the question and matching titles
   and excerpts to OpenAI using urllib. The prompt asks the model to cite
   titles and acknowledge missing information. Sources stay visible so
   readers can check the answer.
6. **test_notes.py** uses unittest to check the pieces and the HTTP endpoint.

## Request rules and examples

Send a UTF-8 JSON object with Content-Type application/json and a
Content-Length. PowerShell sets the length automatically. The body limit
is 8192 bytes. The only fields are a required string named query (1 to 500
characters after trimming) and an optional boolean named generate (default false).

| POST body | HTTP status | Result |
| --- | --- | --- |
| `{"query":"volcano"}` | 200 | Empty sources, null answer and "No matching notes." |
| `{"query":"   "}` | 400 | Query validation error |
| `{"query":"recall","generate":"yes"}` | 400 | Boolean required |
| `{"query":"recall","generate":true}` without a key | 200 | Local results and a message explaining the missing key |

Malformed JSON returns 400, an oversized body returns 413, the wrong
content type returns 415 and an unknown POST path returns 404.
Queries containing only punctuation or ignored words have no matches.

## Optional generation later

Only enable this if you want to send the question and matching notes to
OpenAI. API usage may cost money. Keep sensitive material out of the notes
and questions. The model name is gpt-4o-mini in answers.py. Availability
depends on your account.

Stop the server first. If you already have a key, use this PowerShell
prompt in the project folder to supply it for the server process. It hides
the input and avoids typing the key into command history. Never put a key
in project files or request bodies.

```powershell
$secret = Read-Host 'OpenAI API key' -AsSecureString
try {
    $env:OPENAI_API_KEY = [System.Net.NetworkCredential]::new('', $secret).Password
    python -B server.py
} finally {
    Remove-Item Env:OPENAI_API_KEY -ErrorAction SilentlyContinue
    $secret.Dispose()
}
```

In the second window, explicitly request an answer.

```powershell
$url = 'http://127.0.0.1:8000/ask'
$body = @{ query = 'What is recall?'; generate = $true } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri $url -ContentType 'application/json' -Body $body | ConvertTo-Json -Depth 5
```

If generation times out or the provider returns an error, the service
still returns HTTP 200 with the local sources, a null answer and a message.
Leaving out generate keeps search offline even with a key set.

## Limits

- This is exact keyword matching. It uses no embeddings or semantic search.
  For example, "fit" misses "overfitting". Synonyms, spelling changes and
  different languages can also produce poor results. Try English questions
  with the English sample notes.
- Every search scans all notes. The score measures word overlap only.
  A matching passage may fail to answer the question.
- The prompt cannot guarantee accuracy. Check generated claims against
  the returned excerpts.
- This single-request-at-a-time teaching server has no authentication or
  rate limiting. Keep it local. Other programs on the computer could
  request generation while the server has a key.

## Assistance

OpenAI Codex assisted with writing the Python code, sample notes, tests
and README, and ran the offline tests. No live OpenAI request was made
during development.
