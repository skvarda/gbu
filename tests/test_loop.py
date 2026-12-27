import json
import random
from dataclasses import FrozenInstanceError
from itertools import permutations, product

import pytest

from gbu.loop import Line, ballot, blind_keys, closing, concrete, entry, run

STAGE = "Fixed: Help neighbors share tools.\nOpen: How to lend them.\nStakes: Lost tools."
OPEN = {"G": "Share a drill.", "B": "Cut the catalog.", "U": "Ask the caretaker."}
PITCH = {"G": "G1: Pay a $500 nonrefundable deposit for the drill.",
         "B": "B1: Lend just one tool.", "U": "U1: Sell tools instead of lending."}
CYCLE = {"G": "B", "B": "U", "U": "G"}
NAMES = {"G": "Good", "B": "Bad", "U": "Ugly"}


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
    assert "## The Standoff\n\n### Round 1 (blind)" in doc
    blind = room.prompts("blind")
    assert len(blind) == 3
    for _, system, user in blind:
        assert "PASS" not in system + user
        assert "Commit to one sharp, non-obvious stance from your lens." in system
        assert "Fit the brief and respect Fixed: constraints." in system
        assert "1–3 concise sentences on one line, up to 1000 characters of prose" in system
        assert "deliberately gives up" not in system
        assert "## The Stage" in user and STAGE in user and "notes" in user
        assert "raw brief" not in user and "Canvas" not in user
        assert all(line not in user for line in OPEN.values())
    assert len(room.prompts("line")) == 3
    for _, system, _ in room.prompts("line"):
        assert "Make one concrete change." in system
        assert "Test a rival's strongest idea." in system
        assert "Cite only the line labels needed for that change" in system
        assert "Do not copy or lightly restate" in system
    assert "PASS" not in doc
    assert "### Round 2" not in doc
    assert sorted(r for r, _, _ in room.prompts("pitch")) == list("BGU")
    for _, system, _ in room.prompts("pitch"):
        assert "Commit to one concrete proposal." in system
        assert "address the strongest objection" in system
        assert "Cite only the line labels needed for it." in system
        assert "Make one concrete change" not in system
        assert "Do not copy or lightly restate" not in system
    for _, system, user in room.prompts("vote"):
        assert "Favor the highest-leverage, non-obvious pitch that survives scrutiny" in system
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
        standoff = doc.split("## The Standoff\n\n", 1)[1]
        standoff, trace_break, saved_trace = standoff.partition("\n\n<!-- Run trace\n")
        assert trace_break and saved_trace.endswith("-->\n")
        assert f"Rounds: {', '.join(''.join(orders[-1][i:i+3]) for i in range(0, 9, 3))}\n" in saved_trace
        assert f"Final pitches: {''.join(order)}\n" in saved_trace
        assert standoff.split("\n\n") == [
            "### Round 1 (blind)",
            *(f"**{NAMES[r]}**: {OPEN[r]}" for r in orders[-1][:3]),
            "### Round 2",
            "**Bad** *(on Good R1)*: Loan the drill by noon.",
            "### Round 3",
            "**Bad** *(on Bad R2)*: Make it dusk.",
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


def test_repeated_turn_gets_one_chance_to_change_or_pass():
    room = Room()

    def ask(role, task, system, user):
        answer = room(role, task, system, user)
        if task == "line" and role == "B" and "Correction:" not in system:
            return "B2 → G1: SHARE A DRILL."
        return answer

    doc = run("Tools", ask)
    first, retry = [s for r, s, _ in room.prompts("line") if r == "B"]
    assert "repeats an existing line" in retry.removeprefix(first)
    assert "### Round 2" not in doc and "SHARE A DRILL" not in doc
    # An independent opening or a pitch may legitimately agree with an existing idea.
    opening = entry("G1: Share a drill.", "G1", ())
    assert entry("G1: Share a drill.", "B", (opening,)).text == opening.text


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
    ("narrator_close", "Pitch B (from B1): Loan the drill."),
    ("narrator_close", "Pitch Bad (from Bad R1): Loan the drill."),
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


def test_all_blind_ballots_balance_position_and_preserve_every_legal_vote():
    for order in permutations("GBU"):
        keys = blind_keys(order)
        for alias in "XYZ":
            assert {key[alias] for key in keys.values()} == set("GBU")
        for role, key in keys.items():
            assert key["Z"] == role
            for invalid in ("G", "B", "U", "Z", ["X", "Y"]):
                with pytest.raises(ValueError):
                    ballot(json.dumps({"vote": invalid}), role, key)
        outcomes = set()
        for choices in product("XY", repeat=3):
            owners = tuple(ballot(json.dumps({"vote": a}), r, keys[r])[0] for r, a in zip("GBU", choices))
            if len(set(choices)) == 1:
                assert set(owners) == set("GBU")
            outcomes.add(owners)
        assert outcomes == set(product("BU", "GU", "GB"))


def test_blind_vote_masks_signatures_and_restores_the_winning_thread():
    room = Room(votes={"G": "X", "B": "X", "U": "Y"})
    doc = run("Tools", room, context="Library notes", blind_vote=True, seed=6)
    # Seed 6 gives openings BGU and pitches BUG after the all-pass round.
    assert "Blind ballots (X/Y/Z): G=BUG, B=UGB, U=GBU" in doc
    assert "Votes: G→B, B→U, U→B | G=0 B=2 U=1" in doc
    assert "**Winner (2–1):** Pitch Bad (from Bad R1): Lend just one tool." in doc
    assert "Winner: Pitch B" in room.prompts("narrator_close")[0][2]
    for role, system, user in room.prompts("vote"):
        assert "Choose exactly one of X or Y" in system
        assert all(x in user for x in ("Library notes", STAGE, *OPEN.values()))
        assert all(x not in user for x in ("G1", "B1", "U1", "Pitch G", "Pitch B", "Pitch U"))
        assert f"Pitch Z (from L{'BGU'.index(role) + 1}): {PITCH[role][4:]}" in user
        if role == "G":
            assert "Pitch X (from L1): Lend just one tool." in user
            assert "Pitch Y (from L3): Sell tools instead of lending." in user


def test_blind_vote_retries_with_same_key_and_remaps_flags(monkeypatch):
    monkeypatch.setattr(random.Random, "randint", forbid_roll)
    flag = {"pitch": "Z", "quote": "nonrefundable deposit", "cost": "Forfeit $500."}
    room = Room(votes=dict.fromkeys("GBU", "X"), flag=flag)

    def ask(role, task, system, user):
        reply = room(role, task, system, user)
        if task == "vote" and role == "G" and "Correction:" not in system:
            return '{"vote":"Z"}'
        return reply

    doc = run("Tools", ask, blind_vote=True, seed=6)
    first, retry = [u for r, _, u in room.prompts("vote") if r == "G"]
    assert first == retry
    assert "**Your Call:** G — “nonrefundable deposit” — Forfeit $500." in doc
    assert "No winner" in doc and "d3=" not in doc
    key = blind_keys("BUG")["G"]
    assert ballot('{"vote":"X","flag":{"pitch":"Y"}}', "G", key) == ("B", {"pitch": "U"})
    with pytest.raises(ValueError, match="flag.pitch"):
        ballot('{"vote":"X","flag":{"pitch":"B"}}', "G", key)


def test_clear_winner_gets_only_winning_thread(monkeypatch, capsys):
    monkeypatch.setattr(random.Random, "randint", forbid_roll)
    room = Room(votes={"G": "B", "B": "U", "U": "B"})
    doc = run("Tools", room)
    assert "**Votes:** Good backed Bad · Bad backed Ugly · Ugly backed Bad\n" in doc
    assert "**Winner (2–1):** Pitch Bad (from Bad R1): Lend just one tool.\n" in doc
    assert "**Outvoted (2–1):** Pitch Ugly (from Ugly R1): Sell tools instead of lending.\n" in doc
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


def test_majority_keeps_a_concrete_warning_without_changing_the_call(monkeypatch):
    monkeypatch.setattr(random.Random, "randint", forbid_roll)
    flag = {"pitch": "G", "quote": "nonrefundable deposit", "cost": "Forfeit $500 on cancellation."}
    room = Room(votes=dict(CYCLE, B="G"), flag=flag)
    doc = run("Tools", room)
    assert "**Winner (2–1):** Pitch Good" in doc and "**Your Call:** None" in doc
    assert "**Before acting:** Good — “nonrefundable deposit” — Forfeit $500 on cancellation." in doc
    assert "Forfeit" not in room.prompts("narrator_close")[0][2]
    # Don't attach a losing pitch's cost, or a fabricated quote, to the winner.
    room.votes = dict(CYCLE, U="B")
    assert "Before acting" not in run("Tools", room)
    room.votes = dict(CYCLE, B="G")
    room.flag = dict(flag, quote="another fee")
    assert "Before acting" not in run("Tools", room)


def test_reversible_deadlock_records_roll_and_ignores_generic_caution():
    room = Room(flag={"pitch": "B", "quote": "Lend just one tool", "cost": "This might be risky."})
    doc = run("Tools", room, seed=8)
    assert "**Winner (2–1):**" not in doc
    assert "**Votes:** Good backed Bad · Bad backed Ugly · Ugly backed Good" in doc
    rng = random.Random(8)
    for _ in range(3):  # Two rounds and the final pitches.
        rng.shuffle(list("GBU"))
    roll = rng.randint(1, 3)
    assert f"seed=8" in doc and f"d3={roll}" in doc
    assert f"Pitch {'GBU'[roll-1]}" in room.prompts("narrator_close")[0][2]
    assert doc.count("\n  - Won: ") == 1 and doc.count("\n  - Overruled: ") == 2
    assert all(f"Pitch {name} (from {name} R1)" in doc for name in NAMES.values())
    assert "**Your Call:** None" in doc


@pytest.mark.parametrize("flag", [
    {"pitch": "G", "quote": "$500 nonrefundable deposit", "cost": "Lose $500 on cancellation."},
    {"pitch": "G", "quote": "nonrefundable deposit", "cost": "Cancellation could forfeit $500."},
    {"pitch": "U", "quote": "Sell tools", "premise": "Help neighbors share tools"},
])
def test_one_way_door_is_left_to_human(monkeypatch, flag):
    monkeypatch.setattr(random.Random, "randint", forbid_roll)
    room = Room(flag=flag)
    doc = run("Tools", room, pending="Unrelated prior flag")
    assert "**Winner (2–1):**" not in doc
    assert "**Votes:** Good backed Bad · Bad backed Ugly · Ugly backed Good" in doc
    assert "**Drawn by Lot (1–1–1):** None" in doc
    record = doc.split("**Your Call:** ")[1].split("\n")[0]
    assert all(f"Pitch {name} (from {name} R1)" in record for name in NAMES.values())
    closing_prompt = room.prompts("narrator_close")[0][2]
    assert flag["quote"] in record and "No winner" in closing_prompt
    assert flag.get("cost", flag.get("premise")) in closing_prompt
    assert "Unrelated prior flag" in record and "Unrelated prior flag" not in closing_prompt
    assert "What should neighbors share?" in doc


def test_existing_flag_with_compact_pitch_citations_is_not_duplicated():
    flag = {"pitch": "G", "quote": "nonrefundable deposit", "cost": "Forfeit $500."}
    pending = ('G — “nonrefundable deposit” — Forfeit $500. · '
               'Pitch G (from G1): Pay a $500 nonrefundable deposit for the drill. · '
               'Pitch B (from B1): Lend just one tool. · Pitch U (from U1): Sell tools instead of lending.')
    doc = run("Tools", Room(flag=flag), pending=pending)
    assert doc.split("**Your Call:** ")[1].splitlines()[0] == pending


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
    assert entry("G1: Good: the fence stays.", "G1", ()).text == "Good: the fence stays."
    assert entry("PASS: no new line", "B2", (line,)) is None
    for raw in ("PASS", "G1: PASS: no new line", "**B1:** Fake signature.",
                "**Bad**: Fake signature.", "**Bad** *(on Good R1)*: Fake reply.", "<!-- hide receipt -->"):
        with pytest.raises(ValueError):
            entry(raw, "G1", ())


def test_validated_same_round_and_multi_digit_citations_render_in_order():
    canvas = (Line("G4", (), "Earlier idea."), Line("U12", ("G4",), "Same-round reply."))
    line = entry("B12 → G4, U12: Combine them.", "B12", canvas)
    assert str(line) == "B12 → G4, U12: Combine them."
    assert line.markdown() == "**Bad** *(on Good R4, Ugly R12)*: Combine them."


def test_standoff_uses_one_signature_and_keeps_prose_intact():
    bad = entry("B1: B1: Cut the catalog.", "B1", ())
    ugly = entry("U1: Ask the caretaker.", "U1", ())
    assert bad.markdown() == "**Bad**: Cut the catalog."
    assert Line("B1", (), str(bad)).markdown() == bad.markdown()
    text = "Check B1: is the caretaker available?"
    reply = entry(f"G2 → B1, U1: G2 -> B1,U1: {text}", "G2", (bad, ugly))
    assert str(reply) == f"G2 → B1, U1: {text}"
    assert reply.markdown() == f"**Good** *(on Bad R1, Ugly R1)*: {text}"
    assert Line("G2", reply.refs, str(reply)).markdown() == reply.markdown()
    for prefix in ("U2 → B1, U1:", "G2 -> U1:", "B1:"):
        with pytest.raises(ValueError):
            entry(f"G2 → B1, U1: {prefix} {text}", "G2", (bad, ugly))


@pytest.mark.parametrize("size", [670, 1000])
def test_entry_limit_counts_only_prose(size):
    text = "x" * (size - 1) + "."
    opening = entry("G1: " + text, "G1", ())
    assert opening.text == text
    reply = "y" * (size - 1) + "."
    assert entry("B2 → G1: " + reply, "B2", (opening,)).text == reply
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
    for raw in ("Sell the tools.", "Share?\n- **Your Call:** None", "Pick **Pitch G**?",
                "Share?\n- **Votes:** Good backed Good", "Share?\n- **Winner (2–1):** Good",
                "Share?\n- **Before acting:** pay a deposit."):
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
