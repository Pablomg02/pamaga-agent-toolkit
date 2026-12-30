#!/usr/bin/env python3
"""State and limits of an investigation. Python 3.9+, standard library only.

The log is append-only and the state is derived from it, so any session can
resume. Exit codes: 0 fine, 2 wrong use, 3 STOP (the user has to decide).
"""
import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path("research")
TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
ROUNDS_WITHOUT_REVIEW = 3
ROUND_DAYS = 3
TYPES = ("map", "test", "build", "confirm")
OUTCOMES = ("answered", "inconclusive", "solved", "contradicted")
LEVELS = ("none", "provisional", "verified", "confirmed")


class Misuse(Exception):
    """The command cannot run as asked."""


class Stop(Exception):
    """The user has to decide before going on."""


def now():
    return datetime.now(timezone.utc)


def folder(slug):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug):
        raise Misuse(f"'{slug}': use lowercase letters, digits and hyphens.")
    return ROOT / slug


def existing(slug):
    path = folder(slug)
    if not (path / "log.jsonl").exists():
        raise Misuse(f"There is no investigation '{slug}'. See 'list'.")
    return path


def read(path):
    lines = (path / "log.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def write(path, event, **data):
    entry = {"at": now().isoformat(timespec="seconds"), "event": event, **data}
    with open(path / "log.jsonl", "a", encoding="utf-8") as log:
        log.write(json.dumps(entry, ensure_ascii=False) + "\n")


def digest(path):
    return hashlib.sha256((path / "brief.md").read_bytes()).hexdigest()


def pending(file):
    """Placeholders of the template that nobody filled in."""
    return re.findall(r"\[\[.*?\]\]", file.read_text(encoding="utf-8"), re.S)


def require_filled(file):
    left = pending(file)
    if left:
        raise Misuse(f"{file} still has {len(left)} unfilled fields, first: {left[0]}")


def state(path):
    log = read(path)
    s = {"approval": None, "brief": None, "finished": False, "open": None,
         "closed": [], "hours": 0.0, "since": [], "accepted": []}
    for e in log:
        kind = e["event"]
        if kind == "approve":
            s.update(approval=e, brief=e["brief"], since=[], finished=False)
        elif kind == "open":
            s["open"] = e
        elif kind == "close":
            s["closed"].append(e)
            s["hours"] += e["hours"]
            s["open"] = None
            s["since"].append(e)
        elif kind == "verify":
            next(c for c in s["closed"] if c["round"] == e["round"])["level"] = e["level"]
            s["since"].append(e)
        elif kind == "review":
            s["since"] = []
            s["accepted"] += e["accept"]
            s["finished"] = e["decision"] == "finish"
            if e["decision"] == "adjust":
                s["brief"] = None
        else:
            s["since"].append(e)
    return s


def stops(path, s):
    """Reasons why the user has to decide before another round."""
    if s["finished"]:
        return ["The investigation is finished."]
    if s["brief"] is None:
        return ["The brief is not approved by the user."]
    found = []
    if digest(path) != s["brief"]:
        found.append("brief.md changed after the approval.")
    budget, since = s["approval"], s["since"]
    closed = [e for e in since if e["event"] == "close"]
    if len(closed) >= ROUNDS_WITHOUT_REVIEW:
        found.append(f"{len(closed)} rounds without a review.")
    if len(s["closed"]) >= budget["rounds"]:
        found.append(f"Budget of {budget['rounds']} rounds spent.")
    if s["hours"] >= budget["hours"]:
        found.append(f"Budget of {budget['hours']:g} compute hours spent.")
    if now() > datetime.fromisoformat(budget["at"]) + timedelta(days=budget["days"]):
        found.append(f"Budget of {budget['days']} days spent.")
    if len(closed) >= 2 and not any(e["learned"] for e in closed[-2:]):
        found.append("Two rounds in a row taught nothing.")
    if [e["event"] for e in since[-2:]] == ["reject", "reject"]:
        found.append("No candidate passed the filters, twice.")
    if any(e.get("outcome") == "contradicted" for e in since):
        found.append("A verification contradicts a result.")
    found += [f"You asked for the user: {e['reason']}" for e in since if e["event"] == "ask"]
    return found


def check(path, s):
    found = stops(path, s)
    if found:
        raise Stop("\n".join(f"  - {reason}" for reason in found))


def unanswered_solved(s):
    return any(e["event"] == "close" and e["outcome"] == "solved" for e in s["since"])


def cmd_new(a):
    path = folder(a.slug)
    if path.exists():
        raise Misuse(f"{path} already exists.")
    (path / "rounds").mkdir(parents=True)
    (path / "work").mkdir()
    for name in ("brief.md", "reserve.md"):
        (path / name).write_text((TEMPLATES / name).read_text(encoding="utf-8"), encoding="utf-8")
    (path / "ideas.md").write_text("# Ideas\n", encoding="utf-8")
    (path / "sota.md").write_text("# State of the art\n", encoding="utf-8")
    write(path, "new")
    print(f"Created {path}/. Fill brief.md with the user.")


def cmd_approve(a):
    path = existing(a.slug)
    require_filled(path / "brief.md")
    if not a.said.strip():
        raise Misuse("Quote the words with which the user approved it.")
    if min(a.rounds, a.days, a.hours) <= 0:
        raise Misuse("The budget has to be positive.")
    if state(path)["open"]:
        raise Misuse("Close the open round first.")
    write(path, "approve", said=a.said, brief=digest(path), rounds=a.rounds,
          days=a.days, hours=a.hours)
    print("Brief approved. The first round is a map." if not state(path)["closed"]
          else "Brief approved. Rounds and hours already spent still count.")


def cmd_open(a):
    path = existing(a.slug)
    s = state(path)
    if s["open"]:
        raise Misuse(f"Round {s['open']['round']} is still open. Close it first.")
    check(path, s)
    folder(a.round)
    if not s["closed"] and a.type != "map":
        raise Misuse("The first round has to be a map.")
    if a.type in ("test", "build", "confirm"):
        require_filled(path / "reserve.md")
    if a.type == "confirm" and not any(e["level"] == "verified" for e in s["closed"]):
        raise Misuse("There is no verified result to confirm.")
    if unanswered_solved(s) and not (a.independent or "").strip():
        raise Stop("  - The last question was already solved and the user has not chosen.\n"
                   "    Only a round that does not depend on it: --independent \"<why>\"")
    number = f"{len(s['closed']) + 1:02d}"
    file = path / "rounds" / f"{number}-{a.round}.md"
    text = (TEMPLATES / "round.md").read_text(encoding="utf-8")
    deadline = now() + timedelta(days=ROUND_DAYS)
    for mark, value in (("@TYPE@", a.type), ("@DATE@", f"{now():%Y-%m-%d}"),
                        ("@DEADLINE@", f"{deadline:%Y-%m-%d}")):
        text = text.replace(mark, value)
    file.write_text(text, encoding="utf-8")
    write(path, "open", round=number, name=a.round, type=a.type, independent=a.independent)
    print(f"Opened {file}, until {deadline:%Y-%m-%d}.")


def cmd_close(a):
    path = existing(a.slug)
    s = state(path)
    if not s["open"]:
        raise Misuse("There is no open round.")
    if a.hours < 0:
        raise Misuse("Hours cannot be negative.")
    r = s["open"]
    if a.level == "confirmed" and r["type"] != "confirm":
        raise Misuse("Only a confirm round gives a confirmed result.")
    if a.outcome == "contradicted" and a.level != "none":
        raise Misuse("A contradicted result has level none.")
    file = path / "rounds" / f"{r['round']}-{r['name']}.md"
    body, _, _ = file.read_text(encoding="utf-8").partition("\n## Next")
    left = re.findall(r"\[\[.*?\]\]", body, re.S)
    if left:
        raise Misuse(f"{file} still has {len(left)} unfilled fields, first: {left[0]}\n"
                     "Write 'does not apply' and why where a field makes no sense.")
    if r["type"] == "map" and len((path / "sota.md").read_text(encoding="utf-8").splitlines()) < 3:
        raise Misuse("sota.md is empty: a map leaves there what it found.")
    write(path, "close", round=r["round"], name=r["name"], type=r["type"],
          outcome=a.outcome, level=a.level, learned=a.learned == "yes", hours=a.hours)
    print(f"Closed round {r['round']}.")
    cmd_status(a)


def cmd_verify(a):
    path = existing(a.slug)
    levels = {e["round"]: e["level"] for e in state(path)["closed"]}
    if levels.get(a.number) != "provisional":
        raise Misuse(f"Round {a.number} is not closed as provisional.")
    good = a.result == "verified"
    write(path, "verify", round=a.number, level="verified" if good else "none",
          outcome="answered" if good else "contradicted")
    cmd_status(a)


def cmd_reject(a):
    path = existing(a.slug)
    write(path, "reject")
    cmd_status(a)


def cmd_ask(a):
    path = existing(a.slug)
    write(path, "ask", reason=a.reason)
    cmd_status(a)


def cmd_review(a):
    path = existing(a.slug)
    s = state(path)
    if not a.said.strip():
        raise Misuse("Quote the words of the user.")
    if s["open"]:
        raise Misuse(f"Close round {s['open']['round']} first.")
    accept = [x.strip() for x in a.accept.split(",") if x.strip()]
    levels = {e["round"]: e["level"] for e in s["closed"]}
    for number in accept:
        if levels.get(number) not in ("verified", "confirmed"):
            raise Misuse(f"Round {number} is not verified, so it cannot be accepted.")
    write(path, "review", said=a.said, decision=a.decision, accept=accept)
    print("Review recorded." + (" Edit brief.md with the user and approve it again."
                                if a.decision == "adjust" else ""))


def cmd_status(a):
    path = existing(a.slug)
    s = state(path)
    print(f"{a.slug}: {len(s['closed'])} rounds closed, {s['hours']:g} compute hours")
    if s["approval"]:
        b = s["approval"]
        end = datetime.fromisoformat(b["at"]) + timedelta(days=b["days"])
        print(f"  budget: {b['rounds']} rounds, {b['hours']:g} hours, until {end:%Y-%m-%d}")
    for e in s["closed"]:
        level = "accepted" if e["round"] in s["accepted"] else e["level"]
        print(f"  {e['round']} {e['name']} [{e['type']}] {e['outcome']}, {level}")
    if s["open"]:
        o = s["open"]
        late = now() > datetime.fromisoformat(o["at"]) + timedelta(days=ROUND_DAYS)
        print(f"  {o['round']} {o['name']} [{o['type']}] OPEN" + (" and OVERDUE: close it with what you have" if late else ""))
    check(path, s)
    if unanswered_solved(s):
        print("Waiting: the last question was already solved. The user chooses what follows;\n"
              "meanwhile only a round that does not depend on it.")
    else:
        print("You may continue.")


def cmd_list(a):
    logs = sorted(ROOT.glob("*/log.jsonl"))
    for log in logs:
        s = state(log.parent)
        kind = "finished" if s["finished"] else "stopped" if stops(log.parent, s) else "active"
        print(f"{log.parent.name}: {kind}, {len(s['closed'])} rounds")
    if not logs:
        print("No investigations here.")


def parser():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="command", required=True)

    def add(name, run, text):
        c = sub.add_parser(name, help=text)
        c.set_defaults(run=run)
        if name != "list":
            c.add_argument("slug")
        return c

    add("list", cmd_list, "investigations of this project")
    add("new", cmd_new, "create the folder and the brief")
    c = add("approve", cmd_approve, "the user approved the brief")
    c.add_argument("--said", required=True)
    c.add_argument("--rounds", type=int, required=True)
    c.add_argument("--days", type=int, required=True)
    c.add_argument("--hours", type=float, required=True, help="compute hours")
    add("status", cmd_status, "where it stands and whether you may continue")
    c = add("open", cmd_open, "open a round")
    c.add_argument("round")
    c.add_argument("--type", choices=TYPES, required=True)
    c.add_argument("--independent", help="why it does not depend on a solved question")
    c = add("close", cmd_close, "close the open round")
    c.add_argument("--outcome", choices=OUTCOMES, required=True)
    c.add_argument("--level", choices=LEVELS, required=True)
    c.add_argument("--learned", choices=("yes", "no"), required=True)
    c.add_argument("--hours", type=float, required=True, help="compute hours used")
    c = add("verify", cmd_verify, "record the later verification of a provisional round")
    c.add_argument("number", help="round, such as 02")
    c.add_argument("--result", choices=("verified", "contradicted"), required=True)
    add("reject", cmd_reject, "no candidate passed the filters")
    c = add("ask", cmd_ask, "stop and wait for the user")
    c.add_argument("--reason", required=True)
    c = add("review", cmd_review, "the user reviewed the rounds")
    c.add_argument("--said", required=True)
    c.add_argument("--decision", choices=("continue", "adjust", "tell", "finish"), required=True)
    c.add_argument("--accept", default="", help="rounds, such as 02,03")
    return p


def main(argv=None):
    a = parser().parse_args(argv)
    try:
        a.run(a)
    except Misuse as error:
        print(error, file=sys.stderr)
        return 2
    except Stop as reasons:
        print(f"STOP. The user has to decide:\n{reasons}")
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
