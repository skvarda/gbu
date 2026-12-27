"""OpenAI-compatible Chat Completions and a repeatable offline room."""
import json
import os
import re
import urllib.request

# Chat Completions root and the credential for that provider only.
PROVIDERS = {
    "ollama": ("http://localhost:11434/v1", None),
    "lmstudio": ("http://localhost:1234/v1", None),
    "vllm": ("http://localhost:8000/v1", None),
    "llamacpp": ("http://localhost:8080/v1", None),
    "openai": ("https://api.openai.com/v1", "OPENAI_API_KEY"),
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY"),
    "together": ("https://api.together.ai/v1", "TOGETHER_API_KEY"),
}

# role -> (configuration key, default temperature)
ROLES = {"N": ("narrator", 0.2), "G": ("good", 0.9), "B": ("bad", 0.55), "U": ("ugly", 0.75)}
TOPIC = "How do we fund a popular open-source CLI without ruining it?"


def settings(config, *, model=None):
    """Resolve the destination and role models without reading credentials."""
    provider = config.get("provider", "ollama")
    if provider not in PROVIDERS:
        raise ValueError("Unknown provider. Choose " + ", ".join(PROVIDERS))
    base, key_name = PROVIDERS[provider]
    source = provider
    if override := os.getenv("OPENAI_BASE_URL"):
        base, key_name, source = override, "OPENAI_API_KEY", "OPENAI_BASE_URL"
    elif config.get("base_url"):
        base, key_name, source = config["base_url"], "OPENAI_API_KEY", "TOML base_url"
    if not base.startswith(("http://", "https://")):
        raise ValueError("base_url must use HTTP or HTTPS")
    default = model or os.getenv("OPENAI_MODEL") or config.get("model")
    if not default and (source != provider or provider == "ollama"):
        default = "qwen2.5:7b"
    overrides = config.get("models", {})
    models = {name: overrides.get(name) or default for name, _ in ROLES.values()}
    return base, source, key_name, models


def client(config, *, model=None):
    base, source, key_name, models = settings(config, model=model)
    key = (os.getenv(key_name) if key_name else None) or config.get("api_key")
    if key_name and source in PROVIDERS and not key:
        raise ValueError(f"Set {key_name} for {source}")
    if not all(models.values()):
        raise ValueError(f"Choose a model served by {source} with --model")

    def ask(role, task, system, user):
        name, temperature = ROLES[role]
        body = {
            "model": models[name],
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        if not config.get("omit_temperature"):
            body["temperature"] = config.get("temperatures", {}).get(name, temperature)
        request = urllib.request.Request(base.rstrip("/") + "/chat/completions",
                                         json.dumps(body).encode(), {"Content-Type": "application/json"})
        if key:
            request.add_unredirected_header("Authorization", f"Bearer {key}")
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                text = json.load(response)["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError, ValueError):
            text = None
        if not isinstance(text, str):
            raise ValueError(f"{name} {task}: expected a Chat Completions text response")
        text = re.sub(r"<think>.*?</think>", "", text, flags=re.I | re.S).strip()
        if re.search(r"</?think>", text, re.I):
            raise ValueError(f"{name} {task}: incomplete <think> block")
        return text

    return ask


def demo(role, task, system, user):
    if task == "narrator_open":
        return ("Fixed: Thousands of teams use our open-source CLI. Every command stays free.\n"
                "Open: What would teams pay for?\n"
                "Stakes: Both maintainers work weekends. One is ready to quit.")
    if task == "blind":
        return {"G": "Show a team which of its 500 repos will break before we ship a release.",
                "B": "Scrap the Pro tier. Sell an hour with a maintainer.",
                "U": "If an upgrade breaks my build, I pin the old version and go to lunch."}[role]
    if task == "line":
        if f"{role}2:" not in system and f"{role}2 →" not in system:
            return "PASS: no new line"
        return {"G": "G2 → B1: Selling hours costs us more weekends. Sell nightly upgrade checks.",
                "B": "B2 → G1: Five hundred repos? Start with one team, one repo, one flat fee.",
                "U": "U2 → G1, U1: A red check gives me homework. Send me a PR that turns it green."}[role]
    if task == "pitch":
        if "G2 →" not in user.rpartition("## The Standoff\n")[2]:
            return {"G": "G1: Preview the next release across every repo.",
                    "B": "B1: Sell an hour with a maintainer.",
                    "U": "U1: Help teams get off pinned versions."}[role]
        return {"G": "G1, G2: Sell nightly checks across all 500 repos. Catch breakage before release without selling another weekend.",
                "B": "B1, B2: Offer a one-hour upgrade clinic for a flat fee. One maintainer and one repo are enough to start.",
                "U": "U1, U2, B2: Pilot a fixed-price upgrade PR for one repo. Give the team a green build so they can stop pinning the old version."}[role]
    if task == "vote":
        # Deliberately try a self-vote once to exercise the real correction path.
        masked = "Choose exactly one of X or Y" in system
        if role == "G" and "Correction:" not in system:
            print("G→G (attempted self-vote)")
            return '{"vote":"Z"}' if masked else '{"vote":"G"}'
        if masked:
            # Identical first-choice votes illustrate the balanced rotation.
            return '{"vote":"X"}'
        return json.dumps({"vote": {"G": "B", "B": "U", "U": "G"}[role]})
    if "Winner: Pitch U" in user and "U2" in user:
        return ("Keep every command free. Sell a green build. "
                "Pilot it with one team. For a flat fee, upgrade one repo and deliver "
                "a pull request that passes their CI.")
    return user.split("Winner: ")[1].splitlines()[0].split(": ", 1)[1]
