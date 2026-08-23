#!/usr/bin/env python3
"""Pure unit tests for mission summary metadata."""
import importlib.util
import os
from pathlib import Path


MODULE_PATH = Path(__file__).with_name("af-status.py")
os.environ["AF_ENV_FILE"] = str(Path(__file__).with_name(".missing-test-env"))
SPEC = importlib.util.spec_from_file_location("af_status", MODULE_PATH)
af_status = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(af_status)


def test_clamp_lane():
    for lane in af_status.LANES:
        assert af_status.clamp_lane(lane) == lane
    assert af_status.clamp_lane("fundraise") == "fundraise"
    assert af_status.clamp_lane(" Infra ") == "infra"
    assert af_status.clamp_lane("sales") == ""
    assert af_status.clamp_lane(None) == ""


def test_clamp_keywords():
    raw = [" Café ", "CAFÉ", "Roadmap — Launch", "x" * 40, "", 7]
    raw.extend("term-%02d" % i for i in range(20))
    got = af_status.clamp_keywords(raw)
    assert got[:3] == ["cafe", "roadmap - launch", "x" * 32]
    assert len(got) == 15
    assert len(got) == len(set(got))
    assert all(value == value.lower() for value in got)
    assert all(value.isascii() and len(value) <= 32 for value in got)
    assert af_status.clamp_keywords("not a list") == []
    collision = af_status.clamp_keywords(["a" * 32 + "x", "a" * 32 + "y"])
    assert collision == ["a" * 32]


def test_parse_model_reply():
    raw = '''```json
    {"summary": "Acme fundraise maps Dana Lee outreach (investor-memo.md).",
     "needs": "Approve Dana outreach", "lane": "Fundraise",
     "keywords": ["Acme", "Dana Lee", "INVESTOR-MEMO.MD", "Fundraise", "Outreach"],
     "state": "waiting_for_human"}
    ```'''
    got = af_status.parse_model_reply(raw)
    assert got == {
        "summary": "Acme fundraise maps Dana Lee outreach (investor-memo.md)",
        "needs": "Approve Dana outreach",
        "lane": "fundraise",
        "keywords": ["acme", "dana lee", "investor-memo.md", "fundraise", "outreach"],
    }
    # a thin keyword list is accepted, not rejected: a good mission summary
    # must never lose to the deterministic fallback over a keyword count
    # (the caller pads the list from title/task words)
    short = raw.replace(', "Fundraise", "Outreach"', '')
    thin = af_status.parse_model_reply(short)
    assert thin is not None and thin["summary"].startswith("Acme fundraise")
    assert thin["keywords"] == ["acme", "dana lee", "investor-memo.md", "fundraise"]
    missing_lane = (
        '{"summary":"shipping cache fix (worker.py)","needs":"",'
        '"lane":"infra","keywords":["cache","worker.py","redis",'
        '"timeouts","deploy"]}')
    assert af_status.parse_model_reply(missing_lane)["keywords"][-1] == "infra"
    mission_rule = ("name the session MISSION - the deal, customer, launch, "
                    "investor, or system the whole session exists to advance - "
                    "then the latest concrete action on it. An artifact filename "
                    "is never the subject; it belongs in parens at most. A side "
                    "quest never displaces the mission. If the mission is a "
                    "portfolio (a contract slate, a launch calendar), name the "
                    "portfolio, then the current item.")
    assert mission_rule in af_status.INSTRUCTION
    assert len(af_status.clamp_summary("one two three four five six seven eight "
                                      "nine ten eleven twelve thirteen").split()) == 12


def test_fallback_keywords():
    facts = {
        "title": "Café Acme Launch",
        "task": "Ship README.md for Acme via Cloud-Run",
    }
    got = af_status.fallback_keywords(facts)
    assert got == ["cafe", "acme", "launch", "ship", "readme.md", "for",
                   "via", "cloud-run"]
    many = {"title": " ".join("word%d" % i for i in range(20)), "task": ""}
    assert len(af_status.fallback_keywords(many)) == 15


def test_old_cache_compatibility():
    old = {"summary": "legacy summary", "state": "done", "needs": ""}
    got = af_status.public(old)
    assert got["lane"] == ""
    assert got["keywords"] == []
    got["keywords"].append("mutated")
    assert af_status.DEFAULTS["keywords"] == []


def test_digest_mission_background():
    turns = [("human", "mission-%d " % i + "x" * 150) for i in range(16)]
    turns.extend([("agent", "latest move"), ("tool", "Edit(report.md)"),
                  ("human", "finish the investor memo"), ("agent", "memo finished")])
    facts = {
        "title": "Acme investor process", "queued": "", "last_error": "",
        "last_text": "memo finished", "turns": turns,
    }
    digest = af_status.build_digest(facts, "done")
    background = [line for line in digest.splitlines()
                  if line.startswith("BACKGROUND HUMAN: ")]
    assert len(background) == 8
    prefix = "BACKGROUND HUMAN: "
    assert all(len(line[len(prefix):]) <= 120
               for line in background)
    assert "mission-0" in digest and "mission-7" in digest
    assert "mission-8" not in digest and "mission-15" not in digest
    assert "LATEST EXCHANGE" in digest
    assert "finish the investor memo" in digest and "memo finished" in digest
    assert len(digest) <= af_status.MAX_DIGEST <= 4500


def main():
    tests = [
        test_clamp_lane,
        test_clamp_keywords,
        test_parse_model_reply,
        test_fallback_keywords,
        test_old_cache_compatibility,
        test_digest_mission_background,
    ]
    for test in tests:
        test()
    print("test_af_status_units: PASS")


if __name__ == "__main__":
    main()
