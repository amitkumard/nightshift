"""Real back ends. Both are forced to follow the job's JSON schema."""
import json, os, urllib.request

def _post(url, body, headers=None, timeout=60):
    req = urllib.request.Request(
        url, json.dumps(body).encode(),
        {"Content-Type": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)

def messages(job, text):
    """One prompt builder for logging, training and serving."""
    system = (job.prompt + " Reply with JSON matching this schema: "
              + json.dumps(job.schema, sort_keys=True))
    return [{"role": "system", "content": system},
            {"role": "user", "content": text}]

def teacher(job, text):
    """Any OpenAI-compatible endpoint: hosted, or your own vLLM server."""
    r = _post(os.environ["TEACHER_URL"] + "/chat/completions", {
        "model": os.environ["TEACHER_MODEL"], "temperature": 0,
        "messages": messages(job, text),
        "response_format": {"type": "json_schema", "json_schema": {
            "name": job.name, "strict": True, "schema": job.schema}},
    }, {"Authorization": "Bearer " + os.environ["TEACHER_KEY"]})
    return json.loads(r["choices"][0]["message"]["content"])

def student(job, text, version):
    """A local Ollama model named after its version, e.g. nightshift:v3."""
    r = _post("http://localhost:11434/api/chat", {
        "model": f"nightshift:{version}", "stream": False,
        "messages": messages(job, text), "format": job.schema,
        "options": {"temperature": 0}})
    return json.loads(r["message"]["content"])
