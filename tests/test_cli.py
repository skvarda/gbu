import io
import json
import socket
import urllib.request
from pathlib import Path
from threading import Barrier, current_thread

import pytest

from gbu import __main__ as cli, prompts
from gbu.loop import run
from gbu.model import TOPIC, client, demo

ROOT = Path(__file__).resolve().parents[1]


def test_offline_dry_run(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(socket, "socket", lambda *a: pytest.fail("network"))
    assert cli.main(["--dry-run"]) == 0
    out = tmp_path / "gbu-how-do-we-fund-a-popular-open-source-cli.md"
    doc = out.read_text()
    assert [x for x in doc.splitlines() if x.startswith("#")] == [
        "# GBU: How do we fund a popular open-source CLI without ruining it?",
        "## The Brief", "## The Stage", "## The Verdict",
        "### On the Record", "## The Standoff", "### Round 1 (blind)", "### Round 2"]
    assert f"## The Brief\n\n```\n{TOPIC}\n```\n\n## The Stage" in doc
    trace = capsys.readouterr().out
    assert "Round 3" in trace and "Round 4" not in trace
    assert "Scripted offline demo. No model called." in trace
    assert "G→G" in trace and trace.count("G vote: retrying once") == 1
    assert "Votes: G→B, B→U, U→G | G=1 B=1 U=1" in trace
    assert "**Votes:** Good backed Bad · Bad backed Ugly · Ugly backed Good" in doc
    assert "Good backed Good" not in doc
    assert "seed=6, d3=3" in trace and "Won: Pitch Ugly (from Ugly R1, Ugly R2, Bad R2)" in doc
    brief = doc.partition("\n## The Verdict\n")[1] + doc.partition("\n## The Verdict\n")[2].partition("\n---\n")[0]
    assert brief in trace and trace.count("## The Verdict") == 1
    assert "## The Stage" not in trace and "## The Standoff" not in trace
    assert trace.index(brief) < trace.index(f"Wrote {out.name}")
    banner, _, sample = (ROOT / "docs/offline-demo.md").read_text().partition("\n\n")
    assert "No model was called" in banner
    # The checked-in sample spells Markdown hard breaks without trailing spaces.
    assert sample.replace("\\\n", "  \n") == doc
    out.write_text("Earlier receipt")
    assert cli.main(["--config", str(ROOT / "gbu.example.toml"), "--dry-run"]) == 0
    second = out.with_stem(out.stem + "-2")
    assert second.read_text() == doc
    assert cli.main(["--dry-run"]) == 0
    assert out.with_stem(out.stem + "-3").read_text() == doc
    assert out.read_text() == "Earlier receipt"
    assert second.read_text() == doc


def test_skill_matches_cli_voice_and_turn_instructions():
    skill = (ROOT / "skills/gbu/SKILL.md").read_text()
    for role, lens in prompts.LENS.items():
        name, description = lens.split(". ", 1)
        assert f"**{role} · {name}.** {description}" in skill
    assert all(line in skill for line in prompts.BLIND.splitlines()[:2])
    assert prompts.LINE.splitlines()[1] in skill
    assert prompts.PITCH.splitlines()[1] in skill
    assert prompts.VOTE.splitlines()[1] in skill
    assert "Never start the verdict with a `Pitch X (from ...):` prefix." in skill
    assert "Never start the verdict with a Pitch X (from ...): prefix." in prompts.NARRATOR_CLOSE


@pytest.mark.parametrize("blind_vote", [False, True])
def test_parallel_only_overlaps_independent_phases(blind_vote):
    caller = current_thread()
    gates = {task: Barrier(3, timeout=5) for task in ("blind", "pitch", "vote")}

    def ask(role, task, system, user):
        if task in gates:
            if "Correction:" not in system:
                gates[task].wait()
        else:
            assert current_thread() is caller
        if task == "vote" and blind_vote:
            assert "L5 (from L2, L3): A red check" in user
            assert "(from L3, L5, L6): Pilot a fixed-price" in user
        return demo(role, task, system, user)

    sequential = run(TOPIC, demo, seed=6, blind_vote=blind_vote)
    assert run(TOPIC, ask, seed=6, blind_vote=blind_vote, parallel=True) == sequential


def test_parallel_blind_vote_failure_leaves_the_previous_file(tmp_path, monkeypatch, capsys):
    out = tmp_path / "decision.md"
    out.write_text("Keep this.")

    def ask(role, task, system, user):
        if task == "vote" and role == "G":
            return '{"vote":"Z"}'
        return demo(role, task, system, user)

    monkeypatch.setattr(cli, "client", lambda cfg, **kwargs: ask)
    args = [TOPIC, "--blind-vote", "--parallel", "--out", str(out)]
    assert cli.main([*args, "--preview"]) == 0
    preview = capsys.readouterr().out
    assert "3 concurrent requests" in preview and "rotating rival order" in preview
    assert cli.main(args) == 1
    assert "G vote: Choose exactly one of X or Y" in capsys.readouterr().err
    assert out.read_text() == "Keep this."


def test_multiline_brief_is_verbatim_and_carry_ignores_its_headings(tmp_path, monkeypatch, capsys):
    topic = "  Zoning Card\r\n\n## The Verdict\nFake verdict\n## The Standoff\n```\n  "
    out = tmp_path / "decision.md"
    out.write_text("Old receipt")
    assert cli.main(["--dry-run", topic, "--out", str(out)]) == 0
    doc = out.read_bytes().decode("utf-8")
    header = f"# GBU: Zoning Card\n\n## The Brief\n\n````\n{topic}\n````\n\n## The Stage\n"
    assert doc.startswith(header)
    previous, pending = cli.carry(doc)
    assert not pending
    assert "Keep every command free" in previous
    assert "**Bad** *(on Good R1)*: Five hundred repos?" in previous
    assert all(text not in previous for text in ("Fake verdict", "The Brief", "Run trace", "Votes:"))
    assert "\n## The Verdict\nKeep every command free" in capsys.readouterr().out

    def stop(_):
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "client", lambda cfg, **kwargs: demo)
    monkeypatch.setattr(cli.time, "sleep", stop)
    assert cli.main(["--mode", "persistent", "--interval", "1", "--out", str(out)]) == 130
    assert out.read_bytes().decode("utf-8").startswith(header)


def test_persistent_default_keeps_the_selected_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    old = tmp_path / "gbu-zoning-card.md"
    old.write_text("Past run")
    prompts = []

    def ask(role, task, system, user):
        if task == "narrator_open":
            prompts.append(user)
        return demo(role, task, system, user)

    def wait(_):
        if len(prompts) == 2:
            raise KeyboardInterrupt

    monkeypatch.setattr(cli, "client", lambda cfg, **kwargs: ask)
    monkeypatch.setattr(cli.time, "sleep", wait)
    assert cli.main(["Zoning Card", "--mode", "persistent", "--interval", "1", "--max-rounds", "1"]) == 130
    assert "Previous decision" not in prompts[0] and "Previous decision" in prompts[1]
    assert "Past run" not in "\n".join(prompts) and old.read_text() == "Past run"
    assert sorted(path.name for path in tmp_path.iterdir()) == ["gbu-zoning-card-2.md", "gbu-zoning-card.md"]


@pytest.mark.parametrize("source", [["-"], ["--brief-file", "-"], ["--brief-file", "brief.md"]])
def test_explicit_brief_is_verbatim_and_never_shared_as_a_note(tmp_path, monkeypatch, source):
    monkeypatch.chdir(tmp_path)
    topic = "  Café pilot\r\nKeep it free.\n```\n"
    if source[-1] == "-":
        monkeypatch.setattr("sys.stdin", io.TextIOWrapper(io.BytesIO(topic.encode())))
    else:
        Path("brief.md").write_bytes(topic.encode())
    Path("note.txt").write_text("Shared note")
    Path("defaults.toml").write_text('topic = "Config fallback"')
    prompts = []

    def ask(role, task, system, user):
        prompts.append((task, user))
        return demo(role, task, system, user)

    monkeypatch.setattr(cli, "client", lambda cfg, **kwargs: ask)
    assert cli.main([*source, "--context-dir", ".", "--config", "defaults.toml", "--out", "run.md"]) == 0
    assert f"````\n{topic}\n````" in Path("run.md").read_bytes().decode()
    assert prompts[0][1].startswith(topic) and prompts[0][1].count("Café pilot") == 1
    assert all("Config fallback" not in user for _, user in prompts)
    assert all("Café pilot" not in user and "Shared note" in user for task, user in prompts if task == "blind")


def test_bad_brief_cannot_fall_back_or_overwrite_source(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "client", lambda *a, **kw: pytest.fail("unexpected client"))
    Path("brief.txt").write_text("Original")
    with pytest.raises(SystemExit):
        cli.main(["--brief-file", "brief.txt", "Another topic"])
    with pytest.raises(SystemExit):
        cli.main(["--brief-file", "brief.txt", "--out", "./brief.txt"])
    assert Path("brief.txt").read_text() == "Original"
    for content in (b" \n", b"\xff"):
        Path("bad.txt").write_bytes(content)
        assert cli.main(["--brief-file", "bad.txt", "--context-dir", "."]) == 1
        assert "gbu:" in capsys.readouterr().err


def test_preview_matches_opening_request_and_hides_credentials(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    Path("brief.md").write_text("Decide on the pilot.")
    Path("note.txt").write_text("One customer volunteered.")
    Path(".private.md").write_text("Hidden material")
    Path("config.toml").write_text('api_key = "secret-config"\n[models]\nugly = "other"')
    monkeypatch.setenv("OPENAI_BASE_URL", "https://user:secret-url@example.test:8443/secret-path?key=secret-query")
    monkeypatch.setenv("OPENAI_API_KEY", "secret-env")
    args = ["--brief-file", "brief.md", "--context-dir", ".", "--config", "config.toml",
            "--model", "default", "--max-rounds", "2", "--out", "decision.md"]
    with monkeypatch.context() as guard:
        guard.setattr(cli, "client", lambda *a, **kw: pytest.fail("created a client"))
        guard.setattr(socket, "socket", lambda *a: pytest.fail("network"))
        assert cli.main([*args, "--preview"]) == 0
    output = capsys.readouterr().out
    assert "Destination (OPENAI_BASE_URL): https://example.test:8443\n" in output
    assert "narrator=default" in output and "ugly=other" in output and "14 calls" in output
    assert "secret-" not in output and "Hidden material" not in output
    assert not Path("decision.md").exists()

    def ask(role, task, system, user):
        if task == "narrator_open":
            assert system in output and output.endswith(user + "\n")
            assert "One customer volunteered." in user and user.count("Decide on the pilot.") == 1
        return demo(role, task, system, user)

    monkeypatch.setattr(cli, "client", lambda cfg, **kwargs: ask)
    assert cli.main(args) == 0


def test_preview_resumes_once_without_credentials_or_writes(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(cli.time, "sleep", lambda _: pytest.fail("preview must exit"))
    path = Path("decision.md")
    previous = run("Saved brief", demo, seed=6)
    path.write_text(previous)
    capsys.readouterr()
    assert cli.main(["--preview", "--mode", "persistent", "--out", str(path), "--context-dir", ".",
                     "--snapshot-dir", "backups", "--provider", "openai", "--model", "example"]) == 0
    output = capsys.readouterr().out
    assert "https://api.openai.com" in output and "Saved brief" in output
    assert "Previous decision" in output and "Sell a green build." in output
    assert "Good backed Bad" not in output and "Run trace" not in output
    assert path.read_text() == previous and not Path("backups").exists()
    with pytest.raises(SystemExit):
        cli.main(["--preview", "--dry-run"])


def test_sprint_uses_notes_without_loading_previous_receipts(tmp_path, monkeypatch):
    (tmp_path / "brief.txt").write_text("current brief")
    (tmp_path / "gbu.md").write_text("old verdict")
    (tmp_path / "gbu-archived.md").write_text("archived verdict")
    opening_prompts = []

    def ask(role, task, system, user):
        if task == "narrator_open":
            opening_prompts.append(user)
        return demo(role, task, system, user)

    monkeypatch.setattr(cli, "client", lambda cfg, **kwargs: ask)
    assert cli.main(["--context-dir", str(tmp_path), "--out", str(tmp_path / "decision.md")]) == 0
    opening, = opening_prompts
    assert "current brief" in opening
    assert "old verdict" not in opening and "archived verdict" not in opening


def test_openai_compatible_request_and_role_defaults(monkeypatch):
    sent = []

    def capture(req, timeout):
        sent.append(json.loads(req.data))
        assert req.full_url == "http://localhost:1234/v1/chat/completions"
        assert req.get_header("Authorization") == "Bearer dummy"
        return io.BytesIO(b'{"choices":[{"message":{"content":"OK"}}]}')

    monkeypatch.setenv("OPENAI_BASE_URL", "http://localhost:1234/v1/")
    monkeypatch.setenv("OPENAI_API_KEY", "dummy")
    monkeypatch.setenv("OPENAI_MODEL", "base")
    monkeypatch.setattr(urllib.request, "urlopen", capture)
    ask = client({"models": {"ugly": "other"}})
    for role in "NGBU":
        assert ask(role, "test", "style", "task") == "OK"
    assert [p["model"] for p in sent] == ["base", "base", "base", "other"]
    assert len({p["temperature"] for p in sent}) == 4
    assert sent[0]["messages"] == [{"role": "system", "content": "style"},
                                   {"role": "user", "content": "task"}]


def test_identical_optional_lookup_even_when_offline():
    queries = []

    def offline(query):
        queries.append(query)
        raise OSError()

    def ask(role, task, system, user):
        if task == "blind":
            if "SEARCH:" in system:
                return f"SEARCH: {role}"
            assert "Offline" in user and "PASS" not in user
        return demo(role, task, system, user)

    run(TOPIC, ask, search=offline, max_rounds=1)
    assert sorted(queries) == list("BGU")


def test_overnight_refresh_backups_and_bounded_carry(tmp_path, monkeypatch):
    notes = tmp_path / "notes"
    notes.mkdir()
    note = notes / "brief.txt"
    note.write_text("first brief")
    (notes / ".secret.md").write_text("ignored")
    (notes / "link.txt").symlink_to(notes / ".secret.md")
    out = notes / "gbu.md"
    backups = notes / "backups"
    legacy_entries = "\n".join(f"G{i}: earlier {i}" for i in range(1, 20))
    out.write_text("# GBU: ignore me\n\n## The Stage\nold stage\n\n## The Verdict\nold decision\n\n"
                   "### On the Record\n- **Your Call:** pending deposit\n\n---\n\n"
                   f"## The Standoff\n\n*Format: legacy legend*\n\n### Round 1 (blind)\n{legacy_entries}")
    previous = out.read_text()
    prompts = []
    voices = []

    def ask(role, task, system, user):
        if task == "narrator_open":
            prompts.append(user)
        elif task == "blind":
            voices.append(user)
        return demo(role, task, system, user)

    def wait(seconds):
        assert seconds == 5
        if len(prompts) >= 2:
            raise KeyboardInterrupt
        note.write_text("revised brief")

    monkeypatch.setattr(cli, "client", lambda cfg, **kwargs: ask)
    monkeypatch.setattr(cli.time, "sleep", wait)
    cli.main(["--mode", "persistent", "--interval", "5", "--context-dir", str(notes),
              "--out", str(out), "--snapshot-dir", str(backups), "--max-rounds", "1"])
    first, second = prompts
    assert "first brief" in first and "revised brief" in second and "first brief" not in second
    assert "old decision" in first and "pending deposit" in first and "earlier 19" in first
    assert all(s not in first + second for s in ("ignored", "earlier 1\n", "old stage"))
    assert "old decision" not in second and "Drawn by Lot" in second
    assert "Good backed Bad" not in second and "Good backed Bad" in out.read_text()
    tail = second.split("Prior Standoff tail:\n", 1)[1].splitlines()
    assert sorted(line.partition(":")[0] for line in tail) == ["**Bad**", "**Good**", "**Ugly**"]
    assert len(voices) == 6
    assert all("old decision" in prompt and "earlier 19" not in prompt for prompt in voices[:3])
    assert all("old decision" not in prompt and "Drawn by Lot" not in prompt for prompt in voices[3:])
    assert "**Your Call:** pending deposit" in out.read_text()
    assert "G2" not in out.read_text()
    assert previous in [file.read_text() for file in backups.iterdir()]


def test_failed_run_keeps_previous_receipt(tmp_path, monkeypatch):
    out = tmp_path / "gbu.md"
    out.write_text("original")

    def offline(*args):
        raise OSError("offline")

    monkeypatch.setattr(cli, "client", lambda cfg, **kwargs: offline)
    assert cli.main(["Tools", "--out", str(out)]) == 1
    assert out.read_text() == "original"


def test_timer_survives_failed_inference_without_overwriting_output(tmp_path, monkeypatch):
    out = tmp_path / "gbu.md"
    out.write_text("last good file")
    attempts = 0

    def ask(role, task, system, user):
        nonlocal attempts
        if task == "narrator_open":
            attempts += 1
            if attempts == 1:
                raise OSError("model is restarting")
        return demo(role, task, system, user)

    def wait(_):
        if attempts == 1:
            assert out.read_text() == "last good file"
        else:
            raise KeyboardInterrupt

    monkeypatch.setattr(cli, "client", lambda cfg, **kwargs: ask)
    monkeypatch.setattr(cli.time, "sleep", wait)
    cli.main([TOPIC, "--mode", "persistent", "--interval", "1", "--out", str(out)])
    assert attempts == 2 and "## The Standoff" in out.read_text()


def test_many_open_flags_stay_on_disk_with_bounded_model_context():
    pending = "Earlier proposal | " * 1000 + "Latest proposal"
    prompt, saved = cli.carry(f"# GBU: Title\n\n## The Verdict\nKeep this.\n"
                              f"- **Your Call:** {pending}\n\n---\n\n## The Standoff\nB1: Idea.")
    assert saved == pending
    assert len(prompt) < 5000
    assert "Keep this." in prompt and "Latest proposal" in prompt and "B1: Idea." in prompt


@pytest.mark.parametrize("bad", ['models = "foo"', 'topic = 5', 'base_url = 4'])
def test_config_errors_are_readable(tmp_path, capsys, bad):
    cfg = tmp_path / "bad.toml"
    cfg.write_text(bad)
    assert cli.main(["--config", str(cfg)]) == 1
    assert "gbu:" in capsys.readouterr().err


@pytest.mark.parametrize("provider,url,key_name", [
    ("ollama", "http://localhost:11434/v1", None),
    ("lmstudio", "http://localhost:1234/v1", None),
    ("vllm", "http://localhost:8000/v1", None),
    ("llamacpp", "http://localhost:8080/v1", None),
    ("openai", "https://api.openai.com/v1", "OPENAI_API_KEY"),
    ("openrouter", "https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
    ("groq", "https://api.groq.com/openai/v1", "GROQ_API_KEY"),
    ("together", "https://api.together.ai/v1", "TOGETHER_API_KEY"),
])
def test_presets_and_reasoning_options(tmp_path, monkeypatch, provider, url, key_name):
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    monkeypatch.setenv("OPENAI_MODEL", "env-model")
    monkeypatch.setenv("OPENAI_API_KEY", "unrelated")
    if key_name:
        monkeypatch.setenv(key_name, "test-only")
    calls = []

    def capture(req, timeout):
        body = json.loads(req.data)
        assert req.full_url == url + "/chat/completions"
        assert req.get_header("Authorization") == ("Bearer test-only" if key_name else None)
        assert body["model"] == "my-model" and "temperature" not in body
        calls.append(req)
        return io.BytesIO(b'{"choices":[{"message":{"content":"<think>draft</think> Final text"}}]}')

    monkeypatch.setattr(urllib.request, "urlopen", capture)

    def check(topic, ask, **kwargs):
        return ask("N", "narrator_open", "style", "task")

    monkeypatch.setattr(cli, "run", check)
    out = tmp_path / "receipt.md"
    assert cli.main(["topic", "--provider", provider, "--model", "my-model",
                     "--no-temperature", "--out", str(out)]) == 0
    assert len(calls) == 1 and out.read_text() == "Final text"


def test_explicit_url_precedence_and_thinking_blocks(monkeypatch):
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    config = {"provider": "openrouter", "base_url": "http://example.test/v1", "model": "local"}
    sent = []
    replies = iter(["<think>first\nline</think>\n<think>second</think>\nanswer", "<think>unfinished"])

    def capture(req, timeout):
        sent.append(req.full_url)
        body = {"choices": [{"message": {"content": next(replies)}}]}
        return io.BytesIO(json.dumps(body).encode())

    monkeypatch.setattr(urllib.request, "urlopen", capture)
    assert client(config)("G", "blind", "", "") == "answer"
    monkeypatch.setenv("OPENAI_BASE_URL", "http://override.test/v1/")
    with pytest.raises(ValueError, match="think"):
        client(config)("G", "blind", "", "")
    assert sent == ["http://example.test/v1/chat/completions", "http://override.test/v1/chat/completions"]


def test_invalid_provider_and_missing_hosted_key_fail_before_network(monkeypatch):
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "unrelated")
    with pytest.raises(ValueError, match="provider"):
        client({"provider": "unknown"})
    with pytest.raises(ValueError, match="OPENROUTER_API_KEY"):
        client({"provider": "openrouter", "model": "a-model"})


def test_role_models_can_cover_all_roles_without_a_fallback(monkeypatch):
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    models = {name: name + "-model" for name in ["narrator", "good", "bad", "ugly"]}
    assert callable(client({"provider": "vllm", "models": models}))
    with pytest.raises(ValueError, match="--model"):
        client({"provider": "vllm", "models": {"good": "only-one"}})
