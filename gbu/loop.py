"""One sprint. Only this module signs lines, counts votes and writes the record."""
import json
import random
import re
import secrets
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from itertools import groupby

from . import prompts

ROLES = "GBU"
VOICE_NAMES = {"G": "Good", "B": "Bad", "U": "Ugly"}
MAX_CHARS = 1000
PASS = "PASS: no new line"
HUMAN = "- **Your Call:** "


@dataclass(frozen=True)
class Line:
    label: str
    refs: tuple[str, ...]
    text: str

    def __str__(self):
        targets = ", ".join(self.refs)
        if self.label in ROLES:
            return f"Pitch {self.label} (from {targets}): {self.text}"
        arrow = f" → {targets}" if targets else ""
        return f"{self.label}{arrow}: {self.text}"

    def markdown(self):
        speaker = VOICE_NAMES[self.label[0]]
        targets = ", ".join(f"{VOICE_NAMES[ref[0]]} R{ref[1:]}" for ref in self.refs)
        if self.label in ROLES:
            return f"Pitch {speaker} (from {targets}): {self.text}"
        attribution = f" *(on {targets})*" if targets else ""
        text = prose(self.text, self.label, self.refs)
        return f"**{speaker}**{attribution}: {text}"


def prose(raw, label=None, refs=()):
    signed_markdown = re.search(r"(?m)^\s*\*\*(?:Good|Bad|Ugly)\*\*(?: \*\(on [^)\n]+\)\*)?:", raw)
    raw = re.sub(r"(?<!\w)\*\*(.+?)\*\*", r"\1", raw).strip()
    if label and label not in ROLES:
        # Only an echo of the validated signature is redundant. Reject conflicting ones below.
        targets = r"\s*,\s*".join(refs)
        arrow = rf"\s*(?:→|->)\s*{targets}" if refs else ""
        raw = re.sub(rf"^(?:{label}{arrow}\s*:\s*)+", "", raw)
    if (not raw or signed_markdown
            or re.search(r"(?m)^\s*(?:#|---|```|[GBU]\d+\s*(?:[:→]|->))|<[/!?a-zA-Z]|"
                         r"(?:Winner \(2–1\)|Outvoted \(2–1\)|Drawn by Lot \(1–1–1\)|Your Call):|"
                         r"^\s*(?:-\s*)?(?:Votes|Before acting):", raw)):
        raise ValueError("Use plain prose without headings, markup or extra signatures.")
    return raw


def stage(raw):
    text = prose(raw.removeprefix("## The Stage").strip())
    lines = [s.strip() for s in text.splitlines() if s.strip()]
    if len(lines) != 3 or any(not re.match(rf"{label}:\s*\S", line)
                              for label, line in zip(("Fixed", "Open", "Stakes"), lines)):
        raise ValueError("Use exactly three lines: one Fixed:, one Open:, and one Stakes:, in that order.")
    return "\n".join(lines)


def closing(raw, winner):
    raw = prose(raw)
    if (len(raw) > 1500 or re.search(r"\bPitch (?:[GBU]\b|\w+ \(from [^)\n]+\):)", raw)
            or (not winner and not re.search(r"\S\?(?:\s|$)", raw))):
        raise ValueError("Omit pitch names. Write brief prose for a winner or a question for a human tie.")
    return raw if winner else re.split(r"(?<=\?)\s+", raw, maxsplit=1)[0]


def entry(raw, label, canvas):
    pitch = label in ROLES
    if raw == PASS and canvas and not pitch:
        return None
    if pitch:
        raw = re.sub(rf"^Pitch {label} \(from ([^)]+)\):", r"\1:", raw)
        targets, _, text = raw.partition(":")
    elif canvas:
        signature, arrow, content = raw.replace("->", "→", 1).partition("→")
        if signature.strip() != label or not arrow:
            raise ValueError(f"Start with {label} → followed by the target labels and a colon.")
        targets, _, text = content.partition(":")
    else:
        targets, text = "", raw.removeprefix(label + ":")
    refs = tuple(t.strip() for t in targets.split(",")) if targets else ()
    if (canvas and not refs) or set(refs) - {line.label for line in canvas}:
        raise ValueError("Cite existing line labels before the colon.")
    text = prose(text.strip(), label, refs)
    if not text.isprintable():
        raise ValueError("Use one line of printable text without tabs or line breaks.")
    if len(text) > MAX_CHARS:
        raise ValueError(f"Got {len(text)} characters. Use at most {MAX_CHARS} characters of prose.")
    if re.fullmatch(r"PASS(?:: no new line)?[.!]?", text):
        raise ValueError("You cannot pass here. Write a substantive idea.")
    if re.match(r"(?i)(great point|i agree|absolutely|good point)\b", text):
        raise ValueError("Remove the polite filler. Start with the idea.")
    if not pitch and canvas and any(text.casefold() == line.text.casefold() for line in canvas):
        raise ValueError(f"That repeats an existing line. Make a concrete change or return exactly {PASS}")
    limit = 2 if pitch else 3
    counted = re.sub(r"\b(?:e\.g|i\.e|vs)\.", "", text, flags=re.I)
    sentences = len(re.split(r"[.!?]+\s+", counted))
    if sentences > limit:
        raise ValueError(f"Got {sentences} sentences. Use at most {limit} concise sentences.")
    return Line(label, refs, text)


def unique_object(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Do not repeat JSON keys.")
    return dict(pairs)


def blind_keys(order):
    """Each pitch appears first once and second once. Z is always the voter's own pitch."""
    return {r: {"X": order[(i + 1) % 3], "Y": order[i - 1], "Z": r}
            for i, r in enumerate(order)}


def blind_slate(canvas, pitches, key):
    """Replace generated signatures and citations while retaining the text and its sources."""
    ids = {line.label: f"L{i}" for i, line in enumerate(canvas, 1)}

    def render(label, line):
        targets = ", ".join(ids[ref] for ref in line.refs)
        sources = f" (from {targets})" if targets else ""
        return f"{label}{sources}: {line.text}"

    lines = [render(ids[line.label], line) for line in canvas]
    options = [render(f"Pitch {alias}", pitches[owner]) for alias, owner in key.items()]
    return "## The Standoff\n" + "\n".join(lines) + "\n\n" + "\n".join(options)


def ballot(raw, voter, key=None):
    fence = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", raw, re.I | re.S)
    if fence:
        raw = fence[1]
    data = json.loads(raw, object_pairs_hook=unique_object)
    choices = ["X", "Y"] if key else list(ROLES.replace(voter, ""))
    if (not isinstance(data, dict) or set(data) - {"vote", "flag"}
            or data.get("vote") not in choices):
        if key:
            raise ValueError("Choose exactly one of X or Y with a single vote key.")
        raise ValueError("Choose exactly one other pitch with a single vote key.")
    choice, flag = data["vote"], data.get("flag")
    if key:
        choice = key[choice]
        if isinstance(flag, dict):
            if flag.get("pitch") not in ("X", "Y", "Z"):
                raise ValueError("Use X, Y or Z for flag.pitch.")
            flag["pitch"] = key[flag["pitch"]]
    return choice, flag


def concrete(flag, pitches, opening):
    """Return the affected owner and a grounded concern, or None for an unsupported flag."""
    if not isinstance(flag, dict) or not all(isinstance(x, str) and x.isprintable() for x in flag.values()):
        return None
    target, quote = flag.get("pitch"), flag.get("quote", "")
    if target not in pitches or len(quote.split()) < 2 or quote not in pitches[target].text:
        return None
    premise = flag.get("premise", "")
    fixed = opening.splitlines()[0].partition(":")[2].strip().rstrip(".")
    if fixed and premise.rstrip(".").casefold() == fixed.casefold() and quote.lower() not in fixed.lower():
        return target, f"changes “{fixed}” to “{quote}”"
    cost = flag.get("cost", "")
    if len(cost) > 240 or re.search(r"[<>*]", cost):
        return None
    amount = re.search(r"[$€£]\s*\d|\d\s*(?:USD|EUR|GBP|dollars)\b", cost, re.I)
    action = re.search(r"\b(non-?refundable|binding|permanently|contract|"
                       r"pay|spend|forfeit|sign|publish|send|delete|disclose|expose|transfer)s?\b", cost, re.I)
    commitment = re.search(r"\b(?:migrates? prod(?:uction)? data|"
                           r"locks? in (?:a |the )?vendor for (?:a|one|\d+) (?:month|year)s?)\b", cost, re.I)
    if amount or commitment or (action and len(cost.split()) >= 3):
        return target, f"— “{quote}” — {cost}"
    return None


def decide(votes, pitches, opening, rng, seed, pending):
    tally = Counter(choice for choice, _ in votes.values())
    ballots = ", ".join(f"{r}→{v}" for r, (v, _) in votes.items())
    support = " · ".join(f"{VOICE_NAMES[r]} backed {VOICE_NAMES[v]}" for r, (v, _) in votes.items())
    counts = " ".join(f"{r}={tally[r]}" for r in ROLES)
    vote_trace = f"Votes: {ballots} | {counts}"
    print(vote_trace)
    flags = [concrete(f, pitches, opening) for _, f in votes.values()]
    concerns = list(dict.fromkeys(filter(None, flags)))
    majority = ""
    dissent = chance = "None"
    roll = None
    if len(tally) == 2:
        winner, minority = (r for r, _ in tally.most_common())
        majority = f"- **Winner (2–1):** {pitches[winner].markdown()}\n"
        for owner, detail in concerns:
            if owner == winner:
                majority += f"- **Before acting:** {VOICE_NAMES[owner]} {detail}\n"
        dissent = pitches[minority].markdown()
    else:
        if concerns:
            winner = None
            reasons = [f"{owner} {detail}" for owner, detail in concerns]
            issue = " · ".join(reasons + [pitches[r].markdown() for r in ROLES])
            legacy_issue = " · ".join(reasons + [str(pitches[r]) for r in ROLES])
            if issue not in pending and legacy_issue not in pending:
                pending = " | ".join(filter(None, [pending, issue]))
        else:
            roll = rng.randint(1, 3)
            winner = ROLES[roll - 1]
            lost = "".join(f"\n  - Overruled: {pitches[r].markdown()}" for r in ROLES if r != winner)
            chance = (f"seed={seed}, d3={roll} (1=G, 2=B, 3=U)."
                      f"\n  - Won: {pitches[winner].markdown()}{lost}")
    record = (f"- **Votes:** {support}\n"
              f"{majority}"
              f"- **Outvoted (2–1):** {dissent}\n"
              f"- **Drawn by Lot (1–1–1):** {chance}\n"
              f"{HUMAN}{pending or 'None'}")
    outcome = f"Winner: {winner}" if winner else "No winner"
    print(outcome, record, sep="\n")
    if roll is not None:
        outcome += f" (d3={roll}, 1=G, 2=B, 3=U)"
    return winner, record, f"{vote_trace}\n{outcome}", concerns


def run(topic, ask, *, context="", previous="", pending="", max_rounds=6, seed=None, search=None,
        blind_vote=False, parallel=False):
    """ask(role, task, system, user) returns text. Read-only search(query) is optional.

    With parallel=True both callbacks must support concurrent use.
    """
    if max_rounds < 1:
        raise ValueError("max_rounds must be positive")
    if seed is None:
        seed = secrets.randbits(64)
    rng = random.Random(seed)
    print(f"Shuffle and tiebreak seed={seed}")
    round_orders = []

    def collect(roles, call):
        """Join one independent phase in the planned order, regardless of completion order."""
        if not parallel:
            return {role: call(role) for role in roles}
        with ThreadPoolExecutor(max_workers=3) as workers:
            return dict(zip(roles, workers.map(call, roles)))

    def request(role, task, user, parse, label="", order=ROLES):
        system = prompts.system(role, task, label, order, blind_vote=blind_vote)
        if task == "blind":
            user = re.sub(r"\bPASS\b", "pass", user)
        lookup = search and task in ("blind", "line")
        for attempt in range(2):
            raw = ask(role, task, system + ("\n" + prompts.SEARCH if lookup else ""), user).strip()
            if lookup and raw.startswith("SEARCH:"):
                try:
                    result = search(raw[7:].strip())
                except OSError:
                    result = "Offline. Treat unverified claims as assumptions."
                if task == "blind":
                    result = re.sub(r"\bPASS\b", "pass", result)
                user += "\nSearch results:\n" + result
                lookup = False
                raw = ask(role, task, system, user).strip()
            try:
                return parse(raw)
            except ValueError as error:
                if attempt:
                    raise ValueError(f"{role} {task}: {error}") from error
                print(f"{role} {task}: retrying once. {error}")
                system += f"\nCorrection: {error}"

    opening = request("N", "narrator_open", prompts.opening_message(topic, context, previous), stage)
    shared = f"## The Stage\n{opening}{prompts.notes(context)}"
    if previous:
        # Preserve the concept without importing earlier votes or stale Standoff labels.
        shared += "\n\n" + previous.partition("\n### On the Record")[0].strip()
    canvas = ()

    def board():
        return shared + "\n\n## The Standoff\n" + "\n".join(map(str, canvas))

    def blind(role):
        label = f"{role}1"
        return request(role, "blind", shared, lambda raw: entry(raw, label, ()), label)

    for number in range(1, max_rounds + 1):
        order = list(ROLES)
        rng.shuffle(order)
        round_orders.append("".join(order))
        print(f"Round {number}{' (blind)' if number == 1 else ''}: " + " → ".join(order))
        if number == 1:
            canvas = tuple(collect(order, blind).values())
            print(*canvas, sep="\n")
            continue
        # Replies depend on earlier turns in this same round.
        before = len(canvas)
        for role in order:
            label = f"{role}{number}"
            line = request(role, "line", board(), lambda raw: entry(raw, label, canvas), label)
            print(line or f"{role} {PASS}")
            if line:
                canvas += (line,)
        if len(canvas) == before:
            break

    final_board = board()

    def pitch(role):
        return request(role, "pitch", final_board, lambda raw: entry(raw, role, canvas))

    order = list(ROLES)
    rng.shuffle(order)
    print("Final pitches: " + " → ".join(order))
    pitches = collect(order, pitch)
    print(*pitches.values(), sep="\n")
    keys = blind_keys(order) if blind_vote else {}
    ballot_trace = ""
    if keys:
        mapping = ", ".join(f"{r}={''.join(keys[r].values())}" for r in ROLES)
        ballot_trace = f"Blind ballots (X/Y/Z): {mapping}\n"
        slates = {r: shared + "\n\n" + blind_slate(canvas, pitches, keys[r]) for r in ROLES}
    else:
        slate = final_board + "\n\n" + "\n".join(map(str, pitches.values()))
        slates = dict.fromkeys(ROLES, slate)

    def vote(role):
        return request(role, "vote", slates[role], lambda raw: ballot(raw, role, keys.get(role)),
                       order="".join(order))

    votes = collect(ROLES, vote)
    winner, record, decision_trace, concerns = decide(votes, pitches, opening, rng, seed, pending)
    if winner:
        choice = pitches[winner]
        thread = f"Winner: {choice}\n" + "\n".join(str(x) for x in canvas if x.label in choice.refs)
    else:
        thread = "No winner. Decision reserved for the human.\n" + "\n".join(map(str, pitches.values()))
        thread += "\nCurrent flags:\n" + "\n".join(f"{owner} {detail}" for owner, detail in concerns)
    artifact = request("N", "narrator_close", f"## The Stage\n{opening}\n\n{thread}",
                       lambda raw: closing(raw, winner))
    title = (topic.strip() or opening.removeprefix("Fixed:").strip()).splitlines()[0][:72].rstrip()
    if topic.strip():
        # A fence keeps any Markdown in the prompt literal, including section headings.
        longest = max((len(m) for m in re.findall(r"`+", topic)), default=0)
        fence = "`" * max(3, longest + 1)
        brief_md = f"{fence}\n{topic}\n{fence}"
    else:
        brief_md = "_No prompt supplied._"
    stage_md = "  \n".join(opening.splitlines())
    receipt = []
    for number, lines in groupby(canvas, key=lambda line: line.label[1:]):
        suffix = " (blind)" if number == "1" else ""
        receipt.append(f"### Round {number}{suffix}")
        receipt.extend(line.markdown() for line in lines)
    standoff_md = "\n\n".join(receipt)
    trace = (f"<!-- Run trace\nSeed: {seed}\nRounds: {', '.join(round_orders)}\n"
             f"Final pitches: {''.join(order)}\n{ballot_trace}{decision_trace}\n-->")
    return (f"# GBU: {title}\n\n## The Brief\n\n{brief_md}\n\n## The Stage\n{stage_md}\n\n"
            f"## The Verdict\n{artifact}\n\n### On the Record\n{record}\n\n"
            f"---\n\n## The Standoff\n\n{standoff_md}\n\n{trace}\n")
