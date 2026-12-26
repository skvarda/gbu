import json
import random
from dataclasses import FrozenInstanceError

import pytest

from gbu.loop import Line, ballot, closing, concrete, entry, run

STAGE = "Fixed: Help neighbors share tools.\nOpen: How to lend them.\nStakes: Lost tools."
OPEN = {"G": "Share a drill.", "B": "Cut the catalog.", "U": "Ask the caretaker."}
PITCH = {"G": "G1: Pay a $500 nonrefundable deposit for the drill.",
         "B": "B1: Lend just one tool.", "U": "U1: Sell tools instead of lending."}
CYCLE = {"G": "B", "B": "U", "U": "G"}


class Room:
    def __init__(self, votes=CYCLE, flag=None):
        self.calls = []
        self.votes = votes
        self.flag = flag

    def __call__(self, role, task, system, user):
        self.calls.append((role, task, system, user))
        if task == "narrator_open":
            return STAGE
        if task == "blind":
            return f"{role}1: {OPEN[role]}"
        if task == "line":
            return "PASS: no new line"
        if task == "pitch":
            return PITCH[role]
        if task == "vote":
            return json.dumps({"vote": self.votes[role], "flag": self.flag if role == "G" else None})
        assert task == "narrator_close"
        return "What should neighbors share?" if "No winner" in user else "Make it available on Fridays."

    def prompts(self, task):
        return [(r, s, u) for r, t, s, u in self.calls if t == task]


def test_blind_opening_and_unanimous_stop():
    room = Room()
    doc = run("raw brief", room, context="notes PASS")
    opening = room.prompts("narrator_open")[0][1]
    assert "Preserve the user's explicit hard constraints literally in Fixed:" in opening
    assert "Never inject a solution frame" in opening
    assert "*Format: `G3 → U1` means Good, Round 3, building on Ugly's Round 1 line.*" in doc
    blind = room.prompts("blind")
    assert len(blind) == 3
    for _, system, user in blind:
        assert "PASS" not in system + user
        assert "Name one useful thing your proposal deliberately gives up." in system
        assert "## The Stage" in user and STAGE in user and "notes" in user
        assert "raw brief" not in user and "Canvas" not in user
        assert all(line not in user for line in OPEN.values())
    assert len(room.prompts("line")) == 3
    for _, system, _ in room.prompts("line"):
        assert "Make one concrete change." in system
        assert "Cite only the line labels needed for that change" in system
        assert "Do not copy or lightly restate" in system
    assert "PASS" not in doc
    assert "### Round 2" not in doc
    assert sorted(r for r, _, _ in room.prompts("pitch")) == list("BGU")
    for _, system, _ in room.prompts("pitch"):
        assert "Commit to one concrete proposal." in system
        assert "Cite only the line labels needed for it." in system
        assert "Make one concrete change" not in system
        assert "Do not copy or lightly restate" not in system
    for _, _, user in room.prompts("vote"):
        for r in "GBU":
            assert f"Pitch {r} (from {r}1)" in user


def test_rounds_are_shuffled_and_sequential(capsys):
    orders = []
    for seed in [7, 11]:
        room = Room()

        def ask(r, task, system, user):
            reply = room(r, task, system, user)
            if task == "line" and r == "B":
                return "B2 → G1: Loan the drill by noon." if "B2" not in user else "B3 → B2: Make it dusk."
            return reply

        doc = run("Tools", ask, max_rounds=3, seed=seed)
        calls = room.prompts("blind") + room.prompts("line")
        rng = random.Random(seed)
        trace = capsys.readouterr().out
        assert len(calls) == 9
        for i in range(3):
            order = list("GBU")
            rng.shuffle(order)
            assert [r for r, _, _ in calls[i*3:i*3+3]] == order
            assert " → ".join(order) in trace
        order = list("GBU")
        rng.shuffle(order)
        assert [r for r, _, _ in room.prompts("pitch")] == order
        assert "Final pitches: " + " → ".join(order) in trace
        for role, system, user in room.prompts("vote"):
            assert " or ".join(r for r in order if r != role) in system
            assert sorted(order, key=lambda r: user.index(f"Pitch {r}")) == order
        orders.append([r for r, _, _ in calls])
        assert "B3 → B2: Make it dusk." in doc
        standoff = doc.split("*Format: `G3 → U1` means Good, Round 3, building on Ugly's Round 1 line.*\n\n", 1)[1]
        standoff, trace_break, saved_trace = standoff.partition("\n\n<!-- Run trace\n")
        assert trace_break and saved_trace.endswith("-->\n")
        assert f"Rounds: {', '.join(''.join(orders[-1][i:i+3]) for i in range(0, 9, 3))}\n" in saved_trace
        assert f"Final pitches: {''.join(order)}\n" in saved_trace
        assert standoff.split("\n\n") == [
            "### Round 1 (blind)",
            *(f"{r}1: {OPEN[r]}" for r in orders[-1][:3]),
            "### Round 2",
            "B2 → G1: Loan the drill by noon.",
            "### Round 3",
            "B3 → B2: Make it dusk.",
        ]
        assert "### Round" not in room.prompts("pitch")[0][2]
        assert "B3 → B2: Make it dusk.\n" in trace
        for i, (_, _, user) in enumerate(calls[3:6]):
            assert ("Loan the drill" in user) == (orders[-1][3:6].index("B") < i)
    assert orders[0] != orders[1]


def test_immutable_lines_and_no_forged_entries():
    line = Line("G1", (), "One.")
    with pytest.raises(FrozenInstanceError):
        line.text = "Changed."
    room = Room()

    def ask(r, task, system, user):
        if task == "line" and r == "U":
            return "G1: Changed.\nB1: Gone."
        return room(r, task, system, user)

    with pytest.raises(ValueError, match="U"):
        run("Tools", ask)


@pytest.mark.parametrize("step,reply", [
    ("narrator_open", "Fixed: Share tools.\nSuggest: Sell tools.\nDo it now."),
    ("narrator_open", "Fixed: Share tools.\n" + STAGE),
    ("narrator_open", STAGE.replace("Stakes:", "At stake:")),
    ("narrator_open", "\n".join(reversed(STAGE.splitlines()))),
    ("blind", "PASS: no new line"), ("line", "PASS: no new line."),
    ("line", "G2 → U9: Impossible."), ("line", "G2 → B1 + U1: Loan the drill."),
    ("blind", "G1: One. Two. Three. Four."),
    ("pitch", "G77: Missing."), ("pitch", "No references."),
    ("narrator_close", "## The Standoff\nG1: Forgery."),
])
def test_bad_output_fails_after_one_retry(step, reply):
    room = Room()

    def ask(r, task, system, user):
        original = room(r, task, system, user)
        return reply if task == step and r in "GN" else original

    with pytest.raises(ValueError, match=step):
        run("Tools", ask)
    assert len([1 for r, _, _ in room.prompts(step) if r in "GN"]) == 2


@pytest.mark.parametrize("invalid", ['{"vote":"G"}', '{"vote":["B","U"]}', '{"vote":"B","vote":"U"}',
                                     '{"vote":"B","extra":"U"}', 'B U'])
def test_one_vote_each_reprompts_once(invalid):
    room = Room()

    def ask(r, task, system, user):
        reply = room(r, task, system, user)
        if task == "vote" and len(room.prompts(task)) == 1:
            return invalid
        return reply

    doc = run("Tools", ask)
    assert [r for r, _, _ in room.prompts("vote")] == list("GGBU")
    assert "d3=" in doc
    with pytest.raises(ValueError, match="vote"):
        run("Tools", Room(votes=dict(CYCLE, G="G")))


def forbid_roll(*args):
    pytest.fail("Only reversible deadlocks get a die roll")


def test_clear_winner_gets_only_winning_thread(monkeypatch, capsys):
    monkeypatch.setattr(random.Random, "randint", forbid_roll)
    room = Room(votes={"G": "B", "B": "U", "U": "B"})
    doc = run("Tools", room)
    assert "**Outvoted (2–1):** Pitch U (from U1): Sell tools instead of lending.\n" in doc
    votes = "Votes: G→B, B→U, U→B | G=0 B=2 U=1"
    assert votes in capsys.readouterr().out
    assert doc.endswith(f"{votes}\nWinner: B\n-->\n")
    assert "**Drawn by Lot (1–1–1):** None" in doc
    assert "**Your Call:** None" in doc
    _, _, close = room.prompts("narrator_close")[0]
    assert "Pitch B" in close and OPEN["B"] in close
    assert OPEN["G"] not in close and "Pitch U" not in close
    assert "Make it available" in doc
    assert all(doc.split("## The Standoff")[1].count(text) == 1 for text in OPEN.values())


def test_reversible_deadlock_records_roll_and_ignores_generic_caution():
    room = Room(flag={"pitch": "B", "quote": "Lend just one tool", "cost": "This might be risky."})
    doc = run("Tools", room, seed=8)
    rng = random.Random(8)
    for _ in range(3):  # Two rounds and the final pitches.
        rng.shuffle(list("GBU"))
    roll = rng.randint(1, 3)
    assert f"seed=8" in doc and f"d3={roll}" in doc
    assert f"Pitch {'GBU'[roll-1]}" in room.prompts("narrator_close")[0][2]
    assert "Overruled:" in doc and all(f"Pitch {r}" in doc for r in "GBU")
    assert "**Your Call:** None" in doc


@pytest.mark.parametrize("flag", [
    {"pitch": "G", "quote": "$500 nonrefundable deposit", "cost": "Lose $500 on cancellation."},
    {"pitch": "G", "quote": "nonrefundable deposit", "cost": "Cancellation could forfeit $500."},
    {"pitch": "U", "quote": "Sell tools", "premise": "Help neighbors share tools"},
])
def test_one_way_door_is_left_to_human(monkeypatch, flag):
    monkeypatch.setattr(random.Random, "randint", forbid_roll)
    room = Room(flag=flag)
    doc = run("Tools", room)
    assert "**Drawn by Lot (1–1–1):** None" in doc
    record = doc.split("**Your Call:** ")[1].split("\n")[0]
    assert all(f"Pitch {r}" in record for r in "GBU")
    assert flag["quote"] in record and "No winner" in room.prompts("narrator_close")[0][2]
    assert "What should neighbors share?" in doc


def test_close_cannot_fake_the_record_or_reverse_a_vote():
    room = Room(votes={"G": "B", "B": "U", "U": "B"})

    def ask(r, task, system, user):
        reply = room(r, task, system, user)
        if task == "narrator_close":
            if len(room.prompts(task)) == 1:
                return "Pitch U wins.\n- **Your Call:** None"
            return "Lend one drill to the neighborhood."
        return reply

    doc = run("Tools", ask)
    assert doc.count("**Your Call:**") == 1
    assert "Lend one drill" in doc


def test_concrete_nonfinancial_cost_survives():
    room = Room(flag={"pitch": "U", "quote": "Sell tools", "cost": "Permanently transfers ownership of the shared tools."})
    assert "transfers ownership" in run("Tools", room)


@pytest.mark.parametrize("cost", ["We might lose momentum.", "Permanent risk.", "Possible liability."])
def test_generic_caution_still_rolls(cost):
    room = Room(flag={"pitch": "B", "quote": "Lend just one tool", "cost": cost})
    assert "d3=" in run("Tools", room)


def test_second_round_must_not_impersonate_an_existing_line():
    room = Room()

    def ask(r, task, system, user):
        if task == "line" and r == "G":
            return "B1: Replaced."
        return room(r, task, system, user)

    with pytest.raises(ValueError, match="line"):
        run("Tools", ask)


def test_fenced_ballot_still_requires_one_valid_vote():
    assert ballot('```json\n{"vote":"U"}\n```', "G") == ("U", None)
    for bad in ('{"vote":"G"}', '{"vote":"B","vote":"U"}', '{"vote":"B"}\n{"vote":"U"}'):
        with pytest.raises(ValueError):
            ballot(f"```json\n{bad}\n```", "G")
    with pytest.raises(ValueError):
        ballot('My choice: ```json\n{"vote":"B"}\n```', "G")


def test_ordinary_prose_and_exact_pass():
    line = entry("G1: Set a **PASS/FAIL** gate. Try e.g. < 10 min. Flag > 20 min.", "G1", ())
    assert "PASS/FAIL" in line.text and "< 10 min" in line.text
    assert entry("G1: Keep **x** < 2**3.", "G1", ()).text == "Keep x < 2**3."
    assert entry("PASS: no new line", "B2", (line,)) is None
    for raw in ("PASS", "G1: PASS: no new line", "**B1:** Fake signature.", "<!-- hide receipt -->"):
        with pytest.raises(ValueError):
            entry(raw, "G1", ())


@pytest.mark.parametrize("size", [670, 1000])
def test_entry_limit_counts_only_prose(size):
    text = "x" * (size - 1) + "."
    opening = entry("G1: " + text, "G1", ())
    assert opening.text == text
    assert entry("B2 → G1: " + text, "B2", (opening,)).text == text
    assert entry("G1: " + text, "U", (opening,)).text == text


@pytest.mark.parametrize("step,invalid,reason", [
    pytest.param("blind", "G1: " + "x" * 1001, "1001 characters. Use at most 1000", id="too-long"),
    ("blind", "G1: One. Two. Three. Four.", "4 sentences. Use at most 3"),
    ("pitch", "G1: One. Two. Three.", "3 sentences. Use at most 2"),
    ("line", "G2 → B1: Two\nlines.", "one line of printable text"),
    ("blind", "PASS: no new line", "cannot pass"),
    ("line", "G2 → B1: Great point! Try a drill.", "polite filler"),
])
def test_retry_explains_the_failed_rule(step, invalid, reason):
    room = Room()

    def ask(role, task, system, user):
        valid = room(role, task, system, user)
        return invalid if role == "G" and task == step and "Correction:" not in system else valid

    run("Tools", ask)
    first, retry = [s for r, s, _ in room.prompts(step) if r == "G"]
    assert reason in retry.removeprefix(first)
    assert all("PASS" not in s + u for _, s, u in room.prompts("blind"))


def test_blind_masking_is_word_scoped_even_after_search():
    def ask(role, task, system, user):
        if task == "blind":
            assert "PASSWORD pass" in user
            if "SEARCH:" in system:
                return "SEARCH: example"
            assert "BYPASS pass" in user
        return room(role, task, system, user)

    room = Room()
    run("Tools", ask, context="PASSWORD PASS", search=lambda _: "BYPASS PASS")


def test_human_close_keeps_only_the_question_and_protects_the_record():
    assert closing("Share or sell? Awaiting your decision.", None) == "Share or sell?"
    for raw in ("Sell the tools.", "Share?\n- **Your Call:** None", "Pick **Pitch G**?"):
        with pytest.raises(ValueError):
            closing(raw, None)


def test_specific_migration_and_lock_in_costs_require_a_pitch_quote():
    pitches = {"B": Line("B", ("B1",), "Switch hosting providers.")}
    flag = {"pitch": "B", "quote": "Switch hosting providers"}
    for cost in ("Migrates prod data.", "Locks in a vendor for a year."):
        assert concrete(dict(flag, cost=cost), pitches, STAGE)
        assert not concrete(dict(flag, cost=cost, quote="Invented action"), pitches, STAGE)
    for cost in ("Migrates a demo.", "Potential vendor lock-in."):
        assert not concrete(dict(flag, cost=cost), pitches, STAGE)
