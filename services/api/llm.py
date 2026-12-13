"""Gemini client: JSON answers validated against a pydantic schema, one retry with the error, then LlmError.
Every prompt and raw response is written to the job's debug folder."""

import re
import string
import time
from pathlib import Path
from typing import Protocol, TypeVar

from pydantic import BaseModel, ValidationError

import config

T = TypeVar("T", bound=BaseModel)

RETRY_NOTE = (
    "\n\nYour previous answer did not match the required JSON schema ({error}). "
    "Answer again with valid JSON only, following the schema exactly."
)


class LlmError(RuntimeError):
    pass


class Llm(Protocol):
    def generate_json(self, *, tag: str, prompt: str, schema: type[T], files: list[Path] = [],
                      debug_dir: Path) -> T: ...


def load_prompt(name: str, **vars) -> str:
    """prompts/<name>.md with $variables filled in. JSON braces in the file are left alone."""
    text = (config.PROMPTS / f"{name}.md").read_text(encoding="utf-8")
    return string.Template(text).substitute(**{k: str(v) for k, v in vars.items()})


def _describe(e: ValidationError) -> str:
    """What was wrong, for the retry note: field path and message of the first few errors."""
    parts = [f"{'.'.join(str(x) for x in err['loc']) or 'answer'}: {err['msg']}" for err in e.errors()[:3]]
    return "; ".join(parts) or "invalid JSON"


def _strip_fences(raw: str) -> str:
    m = re.search(r"```(?:json)?\s*(.*?)```", raw, re.DOTALL)
    return m.group(1) if m else raw


class JsonLlm:
    """Retry + debug logic shared by the real client and the test fake. Subclasses implement _raw."""

    def _raw(self, prompt: str, schema: type[BaseModel], files: list[Path]) -> str:
        raise NotImplementedError

    def generate_json(self, *, tag: str, prompt: str, schema: type[T], files: list[Path] = [],
                      debug_dir: Path) -> T:
        debug_dir.mkdir(parents=True, exist_ok=True)
        (debug_dir / f"{tag}.prompt.md").write_text(prompt, encoding="utf-8")
        current = prompt
        error = ""
        for attempt in range(2):
            out = debug_dir / (f"{tag}.response.json" if attempt == 0 else f"{tag}.retry.response.json")
            try:
                raw = self._raw(current, schema, files)
            except Exception as e:  # service down, quota, timeout: same as a bad answer
                error = f"the call failed: {e}"
                out.write_text(error, encoding="utf-8")
            else:
                out.write_text(raw, encoding="utf-8")
                try:
                    return schema.model_validate_json(_strip_fences(raw))
                except ValidationError as e:
                    error = _describe(e)
            current = prompt + RETRY_NOTE.format(error=error)
        raise LlmError(f"{tag}: no valid answer after a retry ({error})")


class GeminiLlm(JsonLlm):
    def __init__(self, model: str | None = None, api_key: str | None = None):
        from google import genai

        self.model = model or config.GEMINI_MODEL
        self.client = genai.Client(api_key=api_key or config.GEMINI_API_KEY)
        self._uploaded: dict[Path, object] = {}

    def _upload(self, path: Path, timeout: float = 300.0):
        if path in self._uploaded:
            return self._uploaded[path]
        f = self.client.files.upload(file=str(path))
        deadline = time.monotonic() + timeout
        while str(getattr(f.state, "name", f.state)) == "PROCESSING":
            if time.monotonic() > deadline:
                raise LlmError(f"Gemini took too long to process {path.name}")
            time.sleep(2)
            f = self.client.files.get(name=f.name)
        if str(getattr(f.state, "name", f.state)) == "FAILED":
            raise LlmError(f"Gemini could not process {path.name}")
        self._uploaded[path] = f
        return f

    def _raw(self, prompt: str, schema: type[BaseModel], files: list[Path]) -> str:
        from google.genai import types

        contents = [self._upload(p) for p in files] + [prompt]
        resp = self.client.models.generate_content(
            model=self.model,
            contents=contents,
            config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=schema),
        )
        return resp.text or ""
