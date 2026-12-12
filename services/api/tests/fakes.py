"""Test doubles. FakeLlm runs the real retry + debug logic of llm.JsonLlm on queued raw answers."""

from pathlib import Path

from llm import JsonLlm


class FakeLlm(JsonLlm):
    def __init__(self, answers: list):
        self.answers = list(answers)
        self.prompts: list[str] = []
        self.files: list[list[Path]] = []

    def _raw(self, prompt: str, schema, files: list[Path]) -> str:
        self.prompts.append(prompt)
        self.files.append(files)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer
