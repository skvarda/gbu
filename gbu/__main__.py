"""CLI, local read-only context and the optional interval timer."""
import argparse
import re
import sys
import time
import tomllib
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

from . import prompts
from .loop import HUMAN, run
from .model import PROVIDERS, TOPIC, client, demo, settings


def read_brief(path):
    if path is None:
        # Read bytes when available to preserve line endings, just as for a file.
        stream = getattr(sys.stdin, "buffer", sys.stdin)
        data = stream.read()
        text = data.decode("utf-8") if isinstance(data, bytes) else data
    else:
        text = path.read_bytes().decode("utf-8")
    if not text.strip():
        raise ValueError("The supplied brief is empty.")
    return text


def read_notes(folder, out, backups, brief=None):
    if not folder:
        return ""
    if not folder.is_dir():
        raise ValueError(f"No context directory: {folder}")
    excluded = {path.resolve() for path in (out, brief) if path is not None}
    notes = []
    for path in sorted(folder.rglob("*")):
        relative = path.relative_to(folder)
        if (path.suffix.lower() not in {".md", ".txt"} or path.match("gbu*.md")
                or path.is_symlink() or not path.is_file()
                or any(part.startswith(".") for part in relative.parts)
                or path.resolve() in excluded
                or (backups and backups.resolve() in path.resolve().parents)):
            continue
        notes.append(f"{relative}\n{path.read_text(encoding='utf-8')}")
    return "\n\n".join(notes)


def carry(previous):
    # The open record is part of the decision. Never feed an entire receipt back in.
    decision, *standoff = previous.rsplit("\n## The Standoff\n", 1)
    artifact = decision.rpartition("\n## The Verdict\n")[2].removesuffix("\n---\n")
    # Keep proposals and pending decisions, without priming the next run with prior ballots.
    artifact = re.sub(r"(?m)^- \*\*Votes:\*\* .*\n", "", artifact)
    body, _, flags = artifact.partition(HUMAN)
    pending = flags.partition("\n")[0].strip()
    # Retain every unresolved issue on disk even if years of flags would crowd out the brief.
    if len(pending) > 4000:
        artifact = body + HUMAN + "(earlier items omitted) … " + pending[-4000:]
    canvas = standoff[0].partition("\n<!-- Run trace\n")[0] if standoff else ""
    # Older receipts can include a format legend before their round headings.
    entries = [line for line in canvas.splitlines()
               if line.strip() and not line.startswith(("### ", "*Format:"))]
    tail = "\n".join(entries[-6:])
    previous = f"Previous decision (read-only):\n{artifact}\nPrior Standoff tail:\n{tail}"
    return previous, "" if pending == "None" else pending


def preview(config, args, limit, topic, context, previous):
    base, source, _, models = settings(config, model=args.model)
    # Custom URLs can contain credentials in the user info, path or query.
    try:
        url = urlsplit(base)
        port = f":{url.port}" if url.port is not None else ""
    except ValueError:
        raise ValueError("Invalid host or port in base_url") from None
    if not url.hostname:
        raise ValueError("base_url needs a hostname")
    host = f"[{url.hostname}]" if ":" in url.hostname else url.hostname
    print("Offline preview. No model called. No files written.")
    print(f"Destination ({source}): {url.scheme}://{host}{port}")
    print("Models: " + " · ".join(f"{name}={value or '(needs --model)'}" for name, value in models.items()))
    print(f"Up to {8 + 3 * limit} calls per sprint before retries ({limit} rounds max).")
    print("Ballots: " + ("blind, rotating rival order" if args.blind_vote else "named, shared order"))
    if args.parallel:
        print("Up to 3 concurrent requests for blind openings, pitches and votes. Replies stay sequential.")
    print("Writers see the Stage, shared notes and any prior verdict. Later prompts depend on the replies.")
    print("\n--- Opening Narrator · system ---")
    print(prompts.system("N", "narrator_open"))
    print("\n--- Opening Narrator · user ---")
    print(prompts.opening_message(topic, context, previous))


def save(out, document, backups):
    new_output = out is None
    if new_output:
        title = document.partition("\n")[0].removeprefix("# GBU: ")
        ascii_title = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
        slug = re.sub(r"[^a-z0-9]+", "-", ascii_title.lower()).strip("-")[:40].rstrip("-")
        stem = f"gbu-{slug or 'run'}"
        out = Path(f"{stem}.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    if not new_output and backups and out.exists():
        backups.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
        (backups / f"gbu-{stamp}.md").write_bytes(out.read_bytes())
    file = NamedTemporaryFile(dir=out.parent, delete=False, mode="w", encoding="utf-8", newline="\n")
    temp = Path(file.name)
    try:
        with file:
            file.write(document)
        if not new_output:
            temp.replace(out)
            return out
        # Publish the complete file atomically without replacing a concurrent save.
        suffix = 2
        while True:
            try:
                out.hardlink_to(temp)
                return out
            except FileExistsError:
                out = Path(f"{stem}-{suffix}.md")
                suffix += 1
    finally:
        temp.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="gbu", description="Good, Bad, and Ugly — a local three-way standoff")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("topic", nargs="?", help="brief, or - to read from stdin")
    source.add_argument("--brief-file", type=Path, metavar="PATH", help="UTF-8 brief, or - for stdin")
    parser.add_argument("--config", type=Path, help="TOML model and run defaults")
    parser.add_argument("--provider", choices=PROVIDERS, help="endpoint preset (default ollama)")
    parser.add_argument("--model", help="default model ID for roles without overrides")
    parser.add_argument("--no-temperature", action="store_true", help="omit temperature for reasoning models")
    parser.add_argument("--mode", choices=["sprint", "persistent"], default="sprint")
    parser.add_argument("--interval", type=int, metavar="SECONDS", help="pause between persistent runs")
    parser.add_argument("--context-dir", type=Path, help="folder of UTF-8 .md and .txt notes")
    parser.add_argument("--snapshot-dir", type=Path, help="back up the previous file before replacement")
    parser.add_argument("--max-rounds", type=int, help="hard stop, including the blind round (default 6)")
    parser.add_argument("--blind-vote", action="store_true", help="mask authors and rotate the two rivals on each ballot")
    parser.add_argument("--parallel", action="store_true", help="run independent openings, pitches and votes three at a time")
    parser.add_argument("--out", type=Path, help="output path (default: a new gbu-<title-slug>.md)")
    offline = parser.add_mutually_exclusive_group()
    offline.add_argument("--dry-run", action="store_true", help="run the scripted offline demo with a fixed seed")
    offline.add_argument("--preview", action="store_true", help="show destination, models and opening messages offline")
    args = parser.parse_args(argv)
    persistent = args.mode == "persistent"
    if persistent and not args.preview and (args.interval is None or args.interval <= 0):
        parser.error("persistent mode needs --interval SECONDS greater than zero")
    try:
        config = tomllib.loads(args.config.read_text(encoding="utf-8")) if args.config else {}
        for key in ("topic", "model", "api_key", "base_url", "provider"):
            if key in config and not isinstance(config[key], str):
                raise ValueError(f"{key} must be a string")
        for key in ("models", "temperatures"):
            if key in config and not isinstance(config[key], dict):
                raise ValueError(f"Use a [{key}] table for role overrides")
        out = args.out
        brief_path = args.brief_file
        if args.topic == "-" or brief_path == Path("-"):
            brief_path = None
            topic = read_brief(None)
        elif brief_path:
            if out and out.resolve() == brief_path.resolve():
                parser.error("--out must be different from --brief-file")
            topic = read_brief(brief_path)
        else:
            topic = args.topic or config.get("topic") or (TOPIC if args.dry_run else "")
        limit = args.max_rounds if args.max_rounds is not None else config.get("max_rounds", 6)
        if type(limit) is not int or limit < 1:
            parser.error("--max-rounds must be a positive integer")
        if args.provider:
            if args.provider != config.get("provider") and not config.get("base_url"):
                config.pop("api_key", None)
            config["provider"] = args.provider
        if args.no_temperature:
            config["omit_temperature"] = True
        if args.dry_run:
            ask = demo
            print("Scripted offline demo. No model called.")
            print(topic)
        elif not args.preview:
            ask = client(config, model=args.model)
        while True:
            context = read_notes(args.context_dir, out, args.snapshot_dir, brief_path)
            previous = pending = ""
            if persistent and out and out.exists():
                receipt = out.read_bytes().decode("utf-8")
                previous, pending = carry(receipt.replace("\r\n", "\n"))
                if not topic.strip():
                    saved_brief = re.match(r"# GBU: [^\n]*\n\n## The Brief\n\n(`{3,})\n(.*?)\n\1\n\n## The Stage\n",
                                           receipt, re.DOTALL)
                    if saved_brief:
                        topic = saved_brief[2]
            if not (topic.strip() or context or previous):
                parser.error("supply a topic, --brief-file, - for stdin, or readable context")
            if args.preview:
                preview(config, args, limit, topic, context, previous)
                return 0
            try:
                document = run(topic, ask, context=context, previous=previous, pending=pending,
                               max_rounds=limit, seed=6 if args.dry_run else None,
                               blind_vote=args.blind_vote, parallel=args.parallel)
            except (ValueError, OSError) as error:
                if not persistent:
                    raise
                print(f"gbu: {error}. Retrying at the next interval.", file=sys.stderr)
            else:
                out = save(out, document, args.snapshot_dir)
                section = document.rpartition("\n## The Verdict\n")
                brief = (section[1] + section[2].partition("\n---\n")[0]) if section[1] else ""
                if brief:
                    print(f"\n{brief}\n", flush=True)
                print(f"Wrote {out if args.dry_run else out.resolve()}", flush=True)
            if not persistent:
                return 0
            time.sleep(args.interval)
    except KeyboardInterrupt:
        return 130
    except (ValueError, OSError) as error:
        print(f"gbu: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
