"""POST /jobs/{id}/chat: one Gemini answer → ops applied per clip → new versions saved and re-rendered."""

import json

import chat
import config
import edits
import main
from fakes import FakeLlm
from test_edits import setup  # noqa: F401 - the finished fixture job (4 clips, saved analysis)


def answer(reply: str, ops: list[dict]) -> str:
    return json.dumps({"why": "w", "reply": reply, "ops": ops})


def send(c, message="make it calmer", target="all", **kw):
    return c.post("/jobs/fixture/chat", json={"message": message, "target": target, **kw})


def use_llm(monkeypatch, answers: list) -> FakeLlm:
    llm = FakeLlm(answers)
    monkeypatch.setattr(main, "chat_llm", lambda: llm)
    return llm


def test_chat_applies_ops_saves_new_version_and_rerenders(setup, monkeypatch):
    use_llm(monkeypatch, [answer("Done: #2 is calmer and warmer.",
                                 [{"clip": "c2", "op": "set_style", "value": "calm"},
                                  {"clip": "c2", "op": "set_look", "value": "warm"}])])
    r = send(setup["client"], target="c2")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["reply"] == "Done: #2 is calmer and warmer."
    [res] = body["results"]
    assert res["clip_id"] == "c2" and res["previous_version"] == 0 and res["version"] == 1
    assert res["applied"] == ["style → calm", "look → warm"] and res["failed"] == []
    saved = json.loads((setup["out"] / "c2" / "project.json").read_text(encoding="utf-8"))
    assert saved["style"] == "calm" and saved["look"] == "warm" and saved["version"] == 1
    edits.wait_idle()
    assert ("c2", 1) in setup["fake"].rendered


def test_chat_all_expands_to_originals_only(setup, monkeypatch):
    c = setup["client"]
    assert c.post("/jobs/fixture/clips/c1/variant").status_code == 200
    edits.wait_idle()
    use_llm(monkeypatch, [answer("No flashes anywhere.", [{"clip": "all", "op": "toggle_effect", "key": "flash",
                                                           "value": "false"}])])
    body = send(c, "no flashes").json()
    assert sorted(r["clip_id"] for r in body["results"]) == ["c1", "c2", "c3", "c4"]
    for cid in ("c1", "c2", "c3", "c4"):
        p = json.loads((setup["out"] / cid / "project.json").read_text(encoding="utf-8"))
        assert p["effects_enabled"]["flash"] is False
    variant = json.loads((setup["out"] / "c1-v1" / "project.json").read_text(encoding="utf-8"))
    assert variant["effects_enabled"]["flash"] is True


def test_chat_op_outside_target_fails_alone(setup, monkeypatch):
    use_llm(monkeypatch, [answer("ok", [{"clip": "c3", "op": "set_look", "value": "cold"},
                                        {"clip": "c2", "op": "set_look", "value": "film"},
                                        {"clip": "c9", "op": "set_look", "value": "film"}])])
    body = send(setup["client"], target="c2").json()
    by = {r["clip_id"]: r for r in body["results"]}
    assert by["c2"]["applied"] == ["look → film"]
    assert by["c3"]["version"] is None and "not in this conversation's target" in by["c3"]["failed"][0]
    assert by["c9"]["version"] is None and by["c9"]["failed"]
    assert json.loads((setup["out"] / "c3" / "project.json").read_text(encoding="utf-8"))["look"] == "film"  # fixture


def test_chat_question_only_saves_nothing(setup, monkeypatch):
    use_llm(monkeypatch, [answer("Which clip do you mean: #1 or #2?", [])])
    body = send(setup["client"], "make this one shorter").json()
    assert body == {"reply": "Which clip do you mean: #1 or #2?", "results": []}
    assert not (setup["out"] / "c1" / "project.v1.json").exists()


def test_chat_llm_fails_twice_gives_friendly_reply(setup, monkeypatch):
    use_llm(monkeypatch, ["not json", "still not json"])
    r = send(setup["client"])
    assert r.status_code == 200
    assert r.json()["results"] == [] and "couldn't" in r.json()["reply"]
    debug = config.OUT / "fixture" / "debug"
    assert (debug / "chat-1.prompt.md").is_file() and (debug / "chat-1.response.json").is_file()


def test_chat_409_when_job_not_done_and_when_busy(setup, monkeypatch):
    use_llm(monkeypatch, [answer("ok", [])])
    setup["job"].status = "rendering"
    assert send(setup["client"]).status_code == 409
    setup["job"].status = "done"
    lock = chat.lock_for("fixture")
    lock.acquire()
    try:
        assert send(setup["client"]).status_code == 409
    finally:
        lock.release()
    assert send(setup["client"]).status_code == 200


def test_chat_bad_target_is_400(setup, monkeypatch):
    use_llm(monkeypatch, [])
    assert send(setup["client"], target="c42").status_code == 400
    assert setup["client"].post("/jobs/nope/chat", json={"message": "x"}).status_code == 404


def test_chat_variant_op_makes_a_new_clip(setup, monkeypatch):
    use_llm(monkeypatch, [answer("Making another version of #1.", [{"clip": "c1", "op": "make_variant"}])])
    body = send(setup["client"], target="c1").json()
    assert body["results"][0]["applied"] == ["new version → c1-v1"]
    assert "c1-v1" in setup["job"].clips


def test_chat_prompt_contains_clips_shots_moments_history_and_message(setup, monkeypatch):
    llm = use_llm(monkeypatch, [answer("ok", [])])
    send(setup["client"], "start on the last chorus", target="c2", at=3.25,
         history=[{"role": "user", "text": "hi"}, {"role": "ai", "text": "hello"}])
    prompt = llm.prompts[0]
    assert "start on the last chorus" in prompt
    assert "c2" in prompt and "proxies" not in prompt and "clip.mp4" in prompt
    assert "98.40s | chorus" in prompt and "Nu-mi da drumul" in prompt
    assert "0:03.2" in prompt
    assert "user: hi" in prompt and "ai: hello" in prompt
    assert "$" not in prompt.replace("$var", "")


def test_chat_reply_never_claims_a_change_that_failed(setup, monkeypatch):
    use_llm(monkeypatch, [answer("I've switched #1 to the neon look.", [{"clip": "c1", "op": "set_look", "value": "neon"}])])
    reply = send(setup["client"], target="c1").json()["reply"]
    assert "neon look" not in reply and "couldn't" in reply and "unknown look" in reply
    use_llm(monkeypatch, [answer("Done: warm look and neon captions.", [{"clip": "c1", "op": "set_look", "value": "warm"},
                                                                       {"clip": "c1", "op": "set_look", "value": "neon"}])])
    reply = send(setup["client"], target="c1").json()["reply"]
    assert reply.startswith("Done: warm look") and "couldn't be applied" in reply


def test_chat_missing_value_is_retried_with_the_error(setup, monkeypatch):
    bad = answer("No flashes.", [{"clip": "all", "op": "toggle_effect", "key": "flash"}])
    good = answer("No flashes.", [{"clip": "all", "op": "toggle_effect", "key": "flash", "value": "false"}])
    llm = use_llm(monkeypatch, [bad, good])
    body = send(setup["client"], "no flashes").json()
    assert "toggle_effect needs a value" in llm.prompts[1]
    assert all(r["applied"] == ["flash off"] for r in body["results"])


def test_a_clip_that_failed_to_build_does_not_block_the_chat(setup, monkeypatch):
    (setup["out"] / "c4" / "project.json").unlink()
    setup["job"].clips["c4"].status = "failed"
    use_llm(monkeypatch, [answer("No flashes.", [{"clip": "all", "op": "toggle_effect", "key": "flash", "value": "false"}])])
    r = send(setup["client"], "no flashes")
    assert r.status_code == 200, r.text
    assert sorted(x["clip_id"] for x in r.json()["results"]) == ["c1", "c2", "c3"]
    assert send(setup["client"], target="c4").status_code == 409
