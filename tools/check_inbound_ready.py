"""Check production inbound configuration without dialing or displaying credentials."""
import os
import re
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv

SITE = "https://swarsetu-nine.vercel.app"
API = "https://api.bolna.ai"


def get(path, key):
    response = requests.get(path, headers={"Authorization": "Bearer " + key},
                            timeout=15, allow_redirects=False)
    response.raise_for_status()
    return response.json()


def main():
    load_dotenv(Path(__file__).resolve().parents[1] / ".env.voice.local")
    agent_id = os.environ["BOLNA_INBOUND_AGENT_ID"]
    agent = get(API + "/v2/agent/" + agent_id, os.environ["BOLNA_API_KEY"])
    task = agent["tasks"][0]
    tools = task["tools_config"]
    config = tools["llm_agent"]["llm_config"]
    prompts = [agent["agent_prompts"]["task_1"], *tools["multilingual_config"]["languages"].values()]
    models = get(SITE + "/bolna/v1/models", os.environ["BOLNA_BRIDGE_SECRET"])
    response = requests.post(SITE + "/api/voice/options", json={}, headers={"Origin": SITE},
                             timeout=15, allow_redirects=False)
    response.raise_for_status()
    options = response.json()
    number = agent.get("inbound_phone_number")
    assigned = isinstance(number, str) and bool(re.fullmatch(r"\+91[0-9]{10}", number))
    checks = {
        "Agent processed": agent.get("agent_status") == "processed",
        "Keypad enabled": task["task_config"].get("dtmf_enabled") is True,
        "Inbound prompt bindings": all(
            "SWAR_CALL={call_sid}" in p["system_prompt"] and
            "SWAR_FROM={from_number}" in p["system_prompt"] and
            "SWAR_REF=" not in p["system_prompt"] for p in prompts),
        "Authenticated custom model": config["provider"] == "custom" and
            config["model"] == "swarsetu-vercel" and
            any(item["id"] == config["model"] for item in models["data"]),
        "Indian number assigned to agent": assigned,
        "Website publishes assigned number": assigned and options.get("inbound") is True
            and options.get("aiNumber") == number,
    }
    for name, ok in checks.items():
        print("PASS" if ok else "BLOCKED", name)
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyError as exc:
        sys.exit("Missing configuration or response field: " + str(exc))
    except (requests.RequestException, ValueError):
        sys.exit("Provider or production check unavailable. Verify credentials and connectivity.")
