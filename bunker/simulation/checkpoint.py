"""Portable JSON checkpoints. A resumed game writes a new event log."""
from copy import deepcopy
from dataclasses import asdict
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from bunker.simulation.kit_desk import KitSlip, MINUTES as KIT_MINUTES, RECEIPT as KIT_RECEIPT
from bunker.simulation.pump_round import PumpRound, PUMP, TRANSIT, POINTS, GRACE, WORK, signature, ORDERS as PUMP_ORDERS, crew_for as pump_crew
from bunker.simulation.petition import FORM as JOINT_FORM, Petition, inquiry_delivered
from bunker.simulation.night_reply import DIRECT, TERM_ANSWER
from bunker.simulation.ticket_watch import CONSIDERED, RECEIPT_PREFIX, TicketWatch, WINDOW as ACCOUNT_WINDOW
from bunker.simulation.desk_shift import DeskShift, HOME, LEAVE, STAY, HOLD as DESK_HOLD, GO, JOIN, WAIT
from bunker.simulation.revision import Revision, AMEND, ORDERS as REVISION_ORDERS, COPY
from bunker.simulation.night import DESK, roll_text
from bunker.simulation.personal_night import PersonalNight
from bunker.simulation.night import Night, next_preparation, ORIGINAL, REST, UNCONFIRMED
from bunker.simulation.term import ATTEND, Term, DURATIONS, crew_for, SIGN, REVIEW, HOLD
from bunker.simulation.world import ROSTER, DEFAULT_PROFILES, load_people, CORE, WORKER, SHIRLEY, ARCHIVIST, LOCATIONS, Resident
from bunker.simulation.handover import DELEGATES, Handover
from bunker.simulation.dispatch import DEPARTMENT, Dispatch
from bunker.simulation.council import PILOT, BALLOTS, Council, WITH_REPORT, INVITE_ONLY

VERSION = 1
WORLD_FLAGS = (
    "permitted",
    "awaiting_confirmation",
    "copied",
    "posted",
    "removed",
    "removal_pending",
    "followed_up",
    "copy_requested",
    "copy_delivered",
    "question_pending",
    "reconsider_after_reply",
)


from bunker.simulation.personal_plans import PersonalPlans
from bunker.simulation.receipt_copy import ReceiptFollowup, TRANSIT as RECEIPT_TRANSIT
from bunker.simulation.free_contact import FreeContact
from bunker.simulation.duty_site import SITES


def snapshot(game):
    world = game.world
    pump = asdict(game.pump)
    if pump["kit"] is None:
        del pump["kit"]
    if pump["department"] == "机械部":
        del pump["department"]
    if "kit" in pump and not pump["kit"]["readers"]:
        del pump["kit"]["readers"]
    if pump.get("kit", {}).get("material") == "器材":
        del pump["kit"]["material"]
    watch = asdict(game.ticket_watch)
    if not watch["clear_memory"]:
        del watch["clear_memory"]
    if not watch["home_work"]:
        del watch["home_work"]
    return {
        **({"personal_plans": deepcopy(asdict(game.plans))} if game.personal_plans else {}),
        **({"receipt_followup": asdict(game.receipt)} if game.receipt_followup else {}),
        "version": VERSION,
        "roster_size": len(world.people),
        "minutes": game.minutes,
        "turn": game.turn_number,
        "decision_seed": game.decision_seed,
        "free_contact": asdict(game.contact),
        "duty_site": game.pump.department,
        "world": {key: getattr(world, key) for key in WORLD_FLAGS},
        "people": {n: asdict(p) for n, p in world.people.items()},
        "seen": sorted(world.seen),
        "heard_from": world.heard_from.copy(),
        "pending_inquiry": list(game.pending_reader_inquiry) if game.pending_reader_inquiry else None,
        "reader_deferred_view": game.reader_deferred_view,
        "history": deepcopy(game.history),
        "report_status": world.report_status,
        "handover": asdict(game.handover),
        "dispatch": asdict(game.dispatch),
        "council": asdict(game.council),
        "petition": asdict(game.petition),
        "term": asdict(game.term),
        "night": asdict(game.night),
        **({"pump": pump} if game.pump.opened >= 0 else {}),
        **({"ticket_watch": watch} if game.ticket_watch.elapsed else {}),
        **({"desk_shift": asdict(game.desk_shift)} if game.desk_shift.phase else {}),
        **({"revision": asdict(game.revision)} if game.revision != Revision() else {}),
        "mayor_mail": deepcopy(game.mayor_mail),
        "reports": [list(r) for r in game.reports],
    }


def save(game, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as out:
            temporary = Path(out.name)
            json.dump(snapshot(game), out, ensure_ascii=False, indent=2)
            out.flush()
            os.fsync(out.fileno())
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def checked(value, condition):
    if not condition:
        raise ValueError("存档字段缺失或格式无效。")
    return value


def bounded(value, low=0, high=None):
    return type(value) is int and value >= low and (high is None or value <= high)


def restore(game, path):
    restore_data(game, json.loads(Path(path).read_text(encoding="utf-8")))


def valid_clear_memory(memory, notes, names, game, first_minute, now):
    seen = memory["minute"]
    if not bounded(seen, first_minute, now) or not isinstance(memory["pending"], list):
        return False
    def stamp(minute):
        return game.clock(minute - game.minutes)
    sightings = [i for i,note in enumerate(notes) if note.startswith("我在第 ") and
                 note.endswith("亲眼看过交接簿，当时所有单都已办结。")]
    if not sightings or notes[sightings[-1]] != TicketWatch.sighting_text(stamp(seen)):
        return False
    receipts = []
    for note in notes[sightings[-1] + 1:]:
        if note == CONSIDERED:
            receipts.clear()
        elif note.startswith(RECEIPT_PREFIX):
            receipts.append(note)
    expected = []
    for message in memory["pending"]:
        sender, text, minute = message["from"], message["text"], message["minute"]
        if (sender != "市长" and sender not in names) or not isinstance(text, str) or not bounded(minute, seen, now):
            return False
        expected.append(TicketWatch.receipt_text(stamp(minute), sender, text))
    return expected == receipts


def restore_data(game, saved):
    data = deepcopy(saved)
    if not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] != VERSION:
        raise ValueError("无法读取这个存档版本。")
    names = set(game.world.people)
    try:
        if "roster_size" in data:
            checked(data, data["roster_size"] == len(data["people"]))
        if ARCHIVIST not in data["people"] and ARCHIVIST not in data["history"]:
            data["people"][ARCHIVIST] = asdict(game.world.people[ARCHIVIST])
            data["history"][ARCHIVIST] = game.history[ARCHIVIST]
        if set(data["people"]) == set(data["history"]) == set(CORE) and data.get("roster_size", 4) == 4:
            newcomers = load_people(DEFAULT_PROFILES)
            for name in names - set(CORE):
                data["people"][name] = asdict(newcomers[name])
                data["history"][name] = deepcopy(game.history[name][:1])
        checked(data, bounded(data["minutes"]) and bounded(data["turn"]))
        seed = data.get("decision_seed")
        checked(seed, seed is None or type(seed) is int)
        flags = data["world"]
        for key in ("removed", "removal_pending"):
            flags.setdefault(key, False)
        checked(flags, set(flags) == set(WORLD_FLAGS) and all(type(v) is bool for v in flags.values()))
        checked(data["people"], set(data["people"]) == names)
        people = {n: Resident(**p) for n, p in data["people"].items()}
        for name, person in people.items():
            checked(
                person,
                bounded(person.energy, high=100)
                and bounded(person.concern, high=100)
                and isinstance(person.trust, dict)
                and all(bounded(v, high=100) for v in person.trust.values())
                and game.world.people[name].trust.keys() <= person.trust.keys()
                and isinstance(person.priority, str)
                and len(person.priority) <= 200
                and isinstance(person.location, str)
                and isinstance(person.observations, list)
                and all(isinstance(obs, str) for obs in person.observations),
            )
        seen, heard = set(data["seen"]), data["heard_from"]
        checked(heard, seen <= names and set(heard) <= names and set(heard.values()) <= names)
        inquiry = data["pending_inquiry"]
        deferred_view = data.get("reader_deferred_view")
        checked(
            deferred_view,
            deferred_view is None or (isinstance(deferred_view, str) and len(deferred_view) == 64),
        )
        status = data.get("report_status")
        checked(status, status in (None, "待批复", "待转告", "已转告", "已保密"))
        handover = Handover(**data.get("handover", {}))
        checked(
            handover,
            all(
                type(flag) is bool
                for flag in (handover.opened, handover.closed, handover.attached, handover.circulated)
            ),
        )
        for group in (handover.queue, handover.signed, handover.arrived):
            checked(
                group,
                isinstance(group, list) and set(group) <= set(DELEGATES) and len(group) == len(set(group)),
            )
        checked(
            handover,
            set(handover.arrived) <= set(handover.signed)
            and handover.relief in ("", *DELEGATES)
            and isinstance(handover.responses, dict)
            and set(handover.responses) <= set(DELEGATES)
            and all(v in ("签字", "要求补件", "暂缓签字") for v in handover.responses.values())
            and isinstance(handover.entries, list)
            and all(isinstance(x, str) for x in handover.entries),
        )
        dispatch = Dispatch(**data.get("dispatch", {}))
        for group in (dispatch.assigned, dispatch.attended):
            checked(
                group,
                isinstance(group, list)
                and len(group) <= 2
                and len(group) == len(set(group))
                and set(group) <= set(DEPARTMENT),
            )
        checked(
            dispatch,
            len(dispatch.assigned) in (0, 2)
            and set(dispatch.attended) <= set(dispatch.assigned)
            and (dispatch.shared_to is None or dispatch.shared_to in DEPARTMENT)
            and (dispatch.requested_from is None or dispatch.requested_from in dispatch.attended)
            and type(dispatch.closed) is bool
            and type(dispatch.opened) is bool,
        )
        council = Council(**data.get("council", {}))
        checked(
            council,
            council.order in ("", WITH_REPORT, INVITE_ONLY)
            and isinstance(council.votes, dict)
            and (not council.order or dispatch.closed)
            and (
                not council.votes
                or (
                    council.order
                    and set(council.votes) == set(DEPARTMENT)
                    and all(v in BALLOTS for v in council.votes.values())
                )
            ),
        )
        checked(
            council,
            council.petitioner in ("", *DEPARTMENT)
            and council.proposal in ("", "待提案", "待联署", "已撤回", "已结案")
            and bool(council.proposal) == bool(council.petitioner)
            and (not council.petitioner or council.votes.get(council.petitioner) == "要求协调")
            and isinstance(council.pilot_signers, list)
            and set(council.pilot_signers) <= set(DEPARTMENT)
            and len(council.pilot_signers) == len(set(council.pilot_signers))
            and (
                council.pilot_signers[:1] == [council.petitioner]
                if council.proposal in ("待联署", "已结案")
                else not council.pilot_signers
            ),
        )
        term = Term(**data.get("term", {}))
        if term.command:
            age = data["minutes"] - term.start
            checked(term, term.command in DURATIONS and bounded(term.start) and age >= 0
                    and council.proposal == "已结案" and SHIRLEY in council.pilot_signers
                    and len(council.pilot_signers) >= 2 and term.crew == crew_for(council)
                    and type(term.closed) is bool and term.closed == (age >= 4)
                    and set(term.choices) == (set(term.crew) if age >= 3 else set())
                    and all(v in (SIGN, REVIEW, HOLD) for v in term.choices.values())
                    and set(term.arrived) <= set(term.crew) and len(set(term.arrived)) == len(term.arrived)
                    and (term.closed or not term.arrived))
            checked(term, isinstance(term.requests, dict) and all(n in term.crew and other in term.crew and n != other for n, other in term.requests.items()))
            checked(term, all(term.sources.get(n) == [n] for n in council.pilot_signers))
            for n, chain in term.sources.items():
                checked(term, n in term.crew and isinstance(chain, list) and 1 <= len(chain) <= len(term.crew)
                        and chain[0] in council.pilot_signers and chain[-1] == n and set(chain) <= set(term.crew)
                        and len(set(chain)) == len(chain))
                if len(chain) > 1:
                    checked(term, term.sources.get(chain[-2]) == chain[:-1] and any(
                        msg.startswith(chain[-2] + "给我的私信：") and PILOT in msg for msg in people[n].observations))
        else:
            checked(term, term == Term())
        saved_night = data.get("night", {})
        version = saved_night.get("routine_version")
        checked(saved_night, version is None or type(version) is int and version == 2)
        personal = version == 2 or (isinstance(game.night, PersonalNight)
                                    and (not term.closed or "night" not in data
                                         or data["minutes"] < saved_night.get("prepare_at", -1)))
        night = (PersonalNight if personal else Night)(**saved_night)
        if term.closed and "night" not in data:
            night.prepare_at = next_preparation(data["minutes"])
        if term.closed:
            age = data["minutes"] - night.prepare_at
            checked(night, bounded(night.prepare_at, term.start + 5) and night.prepare_at % 1440 == 400
                    and type(night.done) is bool and night.done == (age >= 615)
                    and isinstance(night.waiting, dict) and isinstance(night.revisit, list)
                    and set(night.waiting) <= set(term.crew) and all(n in names and n != s for s, n in night.waiting.items())
                    and (not night.waiting or (0 < age < 614 if personal else age in (0, 255)))
                    and set(night.revisit) <= set(term.crew) and len(set(night.revisit)) == len(night.revisit)
                    and (not night.revisit or 0 <= age < 255)
                    and isinstance(night.attendance, dict)
                    and set(night.attendance) == (set(term.crew) if age >= 15 else set())
                    and all(v in (ATTEND, ORIGINAL, REST, UNCONFIRMED) for v in night.attendance.values())
                    and (not night.attendance or night.register_text() in people[ARCHIVIST].observations)
                    and isinstance(night.sources, dict))
            if personal:
                checked(night, isinstance(night.appointments, dict) and isinstance(night.contacted, dict)
                        and set(night.appointments) <= set(term.crew) and set(night.contacted) <= set(term.crew)
                        and not night.revisit
                        and (age >= 0 or not (night.appointments or night.contacted or night.sources or night.receipts))
                        and isinstance(night.receipts, dict)
                        and all(isinstance(pair, list) and len(pair) == 2 and n in night.contacted
                                and pair[0] in night.contacted[n] and pair[0] in names and isinstance(pair[1], str)
                                and f"{pair[0]}给我的私信：{pair[1]}" in people[n].observations
                                for n, pair in night.receipts.items())
                        and all(bounded(t, data["minutes"] + 1, night.prepare_at + 613) for t in night.appointments.values())
                        and all(isinstance(peers, list) and 1 <= len(peers) <= 2 and len(peers) == len(set(peers))
                                and set(peers) <= names | {"市长"} and n not in peers
                                for n, peers in night.contacted.items())
                        and all(night.contacted.get(n, [None])[-1] == to for n, to in night.waiting.items()))
                checked(night, isinstance(night.answers, dict) and set(night.answers) <= names
                        and (age >= 0 or not night.answers))
                for holder, entry in night.answers.items():
                    index, via, due = entry["mail"], entry["via"], entry["due"]
                    checked(night, bounded(index, high=len(data["mayor_mail"]) - 1)
                            and (due is None or (due == data["minutes"] + 1 and due < night.milestones()[-1])))
                    letter = data["mayor_mail"][index]
                    checked(night, letter["kind"] == "delivered" and letter["from"] == DIRECT
                            and DIRECT in night.contacted.get(letter["to"], ()) and TERM_ANSWER.fullmatch(letter["text"]))
                    if via == DIRECT:
                        checked(night, holder == letter["to"] and {"role":"user","content":letter["text"]} in data["history"][holder])
                    else:
                        checked(night, via in names and via != holder and any(
                            note.startswith(via + "给我的私信：") and f"「{letter['text']}」" in note and "市长" in note
                            for note in people[holder].observations))
            for n, chain in night.sources.items():
                checked(night, n in (names if personal else term.crew) and n not in term.sources and isinstance(chain, list)
                        and len(chain) >= 2 and chain[-1] == n and set(chain) <= names
                        and len(set(chain)) == len(chain)
                        and (term.sources.get(chain[-2]) or night.sources.get(chain[-2])) == chain[:-1]
                        and any(line.startswith(chain[-2] + "给我的私信：") and "原约定是试行一班" in line
                                for line in people[n].observations))
            if night.done:
                checked(night, any(m["from"] == ARCHIVIST and m["to"] == "市长" and m["kind"] == "world_report"
                                   and m["text"] == night.register_text() for m in data["mayor_mail"]))
        else:
            checked(night, night == type(night)())
        petition = Petition(**data.get("petition", {}))
        checked(petition, all(type(v) is bool for v in (petition.asked,petition.closed,petition.filed))
                and (petition.due is None or bounded(petition.due))
                and (not petition.filed or (petition.asked and petition.closed))
                and (not petition.closed or petition.due is not None and petition.due <= data["minutes"])
                and (not petition.pending or 0 < petition.due - data["minutes"] <= 2)
                and (petition.due is not None or not petition.asked)
                and (petition.due is None or council.votes.get(SHIRLEY) == "要求协调"))
        checked(petition, petition.asked == inquiry_delivered(people[SHIRLEY].observations,people[WORKER].observations))
        if inquiry is not None:
            checked(
                inquiry,
                isinstance(inquiry, list)
                and len(inquiry) == 2
                and isinstance(inquiry[0], str)
                and bounded(inquiry[1], data["minutes"] + 1),
            )
        history, mail, reports = data["history"], data["mayor_mail"], data["reports"]
        checked(history, set(history) == names)
        for thread in history.values():
            checked(
                thread,
                isinstance(thread, list)
                and thread
                and thread[0]["role"] == "system"
                and all(
                    m["role"] in {"assistant", "user", "system"} and isinstance(m["content"], str)
                    for m in thread
                ),
            )
        checked(
            mail,
            isinstance(mail, list)
            and all(
                isinstance(m["text"], str)
                and ((m["from"] == "市长" and m["to"] in names) or (m["from"] in names and m["to"] == "市长"))
                for m in mail
            ),
        )
        revision = Revision(**data.get("revision", {}))
        if revision != Revision():
            roll = night.milestones()[0] + 720
            now = data["minutes"]
            crew = set(term.crew)
            checked(revision, personal and bool(night.attendance) and DURATIONS[term.command] == 3
                    and (revision.decision in REVISION_ORDERS or revision.decision == "")
                    and (bounded(revision.issued, night.milestones()[0], min(now, roll-16))
                         if revision.decision else revision.issued == -1)
                    and revision.delivered == (term.crew if revision.decision == AMEND and now > revision.issued else [])
                    and isinstance(revision.waiting, dict) and set(revision.waiting) <= crew
                    and all(to in names and to != n for n,to in revision.waiting.items())
                    and isinstance(revision.appointments, dict) and set(revision.appointments) <= crew
                    and all(bounded(t, now+1, roll-1) for t in revision.appointments.values())
                    and (not (revision.waiting or revision.appointments) or roll-15 <= now < roll)
                    and isinstance(revision.attendance, dict)
                    and set(revision.attendance) == (crew if now >= roll else set())
                    and all(v in (ATTEND, ORIGINAL, REST, UNCONFIRMED) for v in revision.attendance.values()))
            checked(revision, all(
                {"role":"user","content":COPY} in history[n] for n in revision.delivered))
            if revision.attendance:
                text = roll_text("第三班",revision.attendance)
                checked(revision, text in people[ARCHIVIST].observations and any(
                    m["from"] == ARCHIVIST and m["kind"] == "world_report" and m["text"] == text for m in mail))
        desk = DeskShift(**data.get("desk_shift", {}))
        if desk != DeskShift():
            seats = {n for n,v in revision.attendance.items() if v == ATTEND}
            originals = {n for n,v in revision.attendance.items() if v == ORIGINAL}
            returned = originals | {n for n,v in desk.intents.items() if v in (LEAVE, GO)}
            checked(desk, revision.attendance and type(desk.phase) is int and 1 <= desk.phase <= 3
                    and data["minutes"] >= night.milestones()[0] + 720 + desk.phase
                    and set(desk.intents) <= seats and all(
                        v in ((LEAVE, STAY, DESK_HOLD) if night.attendance[n] == ATTEND else (GO, JOIN, WAIT))
                        for n,v in desk.intents.items())
                    and set(desk.claims) <= set(desk.posted())
                    and all(desk.intents.get(n) in (STAY, JOIN) for n in desk.claims.values())
                    and len(set(desk.claims.values())) == len(desk.claims)
                    and set(desk.routes) <= returned | {n for n,v in desk.intents.items() if v in (STAY, JOIN)}
                    and all(desk.routes.get(n) == HOME for n in returned)
                    and all(v == HOME or desk.claims.get(v) == n for n,v in desk.routes.items())
                    and all(desk.routes.get(n) == v for v,n in desk.claims.items())
                    and (desk.phase >= 2 or (not desk.claims and set(desk.routes) == returned))
                    and (desk.phase == 3 or not desk.working)
                    and all(n in desk.routes and desk.routes[n] == v for n,v in desk.working.items()))
        watch = TicketWatch(**data.get("ticket_watch", {}))
        if watch != TicketWatch():
            posted = set(desk.posted())
            holders = watch.owners(desk)
            started = watch.in_progress(desk)
            active = [n for o,n in holders.items() if o not in watch.finished]
            first_duty_minute = night.milestones()[0] + 720 + 3 + ACCOUNT_WINDOW + 1
            checked(watch, desk.phase == 3 and posted and
                    bounded(watch.elapsed, 1, data["minutes"] - night.milestones()[0] - 723)
                    and set(watch.claims) <= posted - set(desk.claims) and set(watch.claims.values()) <= set(term.crew)
                    and len(active) == len(set(active))
                    and all(o in holders and holders[o] == n for o,n in watch.started.items())
                    and all(o in started and started[o] == n for o,n in watch.finished.items())
                    and isinstance(watch.clear_memory, dict)
                    and all(n in term.crew and len(watch.finished) == len(posted)
                            and valid_clear_memory(mem, people[n].observations, names, game,
                                                   first_duty_minute, data["minutes"])
                            for n, mem in watch.clear_memory.items())
                    and isinstance(watch.home_work, dict)
                    and all(n in term.crew and people[n].location == ROSTER[n]["地点"]
                            and watch.elapsed > ACCOUNT_WINDOW and bounded(t, first_duty_minute, data["minutes"])
                            and watch.home_entry(n) in people[n].observations
                            for n,t in watch.home_work.items())
                    and isinstance(watch.reported, list) and set(watch.reported) <= set(term.crew)
                    and isinstance(watch.reminders, list) and all(
                        m["from"] in term.crew and m["to"] in term.crew and m["from"] != m["to"]
                        and ("minute" not in m or bounded(m["minute"], first_duty_minute, data["minutes"]))
                        and m["owner"] in posted and type(m["holder"]) is bool and isinstance(m["text"], str)
                        and f"我给{m['to']}发出私信：{m['text']}" in people[m["from"]].observations
                        and f"{m['from']}给我的私信：{m['text']}" in people[m["to"]].observations
                        for m in watch.reminders))
        pump_data = dict(data.get("pump", {}))
        department = data.get("duty_site", game.pump.department)
        spec = SITES[department]
        checked(pump_data, pump_data.get("department", department) == department)
        pump_data["department"] = department
        contact = FreeContact(**data["free_contact"]) if "free_contact" in data else FreeContact(enabled=game.contact.enabled)
        contact.validate(people, data["minutes"])
        plans = PersonalPlans(**data.get("personal_plans", {}))
        checked(plans, set(plans.pending) <= names and set(plans.reviewed) <= names
                and all(len(v) == 2 and all(type(i) is int and i >= 0 for i in v) for v in plans.reviewed.values())
                and all(n["recipient"] in names-{owner} and bounded(n["created"],0,data["minutes"])
                        and bounded(n["due"],n["created"]+1) and isinstance(n["text"],str)
                        and 0 < len(n["text"]) <= 240 for owner,n in plans.pending.items()))
        receipt = ReceiptFollowup(**data["receipt_followup"]) if "receipt_followup" in data else None
        if receipt:
            checked(receipt, type(receipt.copy) is bool and type(receipt.signed) is bool
                    and set(receipt.readers) <= set(receipt.offered) <= names
                    and len(set(receipt.readers)) == len(receipt.readers)
                    and len(set(receipt.offered)) == len(receipt.offered)
                    and (receipt.copy or not receipt.offered)
                    and set(receipt.heard) | set(receipt.heard.values()) <= names
                    and set(receipt.considered) <= names
                    and all(isinstance(phases, list) and len(set(phases)) == len(phases)
                            and set(phases) <= {"下班", "到台", "当班"} for phases in receipt.considered.values())
                    and set(receipt.travel) <= names and all(people[n].location == RECEIPT_TRANSIT
                            and bounded(t, data["minutes"]+1, data["minutes"]+3) for n,t in receipt.travel.items())
                    and (receipt.worker in names or receipt.worker == "")
                    and (not receipt.signed or receipt.worker))
        kit_data = pump_data.pop("kit", None)
        pump = PumpRound(**pump_data, kit=KitSlip(**kit_data) if kit_data is not None else None)
        if pump != PumpRound(department=department):
            now = data["minutes"]
            crew = set(pump_crew(people, spec))
            checked(pump, night.attendance and pump.opened == night.milestones()[0]+1 <= now
                    and set(pump.ready) == crew and all(bounded(t,pump.opened,now+3) for t in pump.ready.values())
                    and set(pump.travel) <= crew and all(people[n].location == spec.transit and bounded(t,now+1,now+3)
                                                         for n,t in pump.travel.items())
                    and set(pump.active).isdisjoint(pump.done) and set(pump.active) | set(pump.done) <= set(spec.points)
                    and all(n in crew and n not in pump.travel and people[n].location == spec.site
                            and bounded(t,max(pump.opened,now-WORK+1),now)
                            for n,t in pump.active.values())
                    and len({n for n,_ in pump.active.values()}) == len(pump.active)
                    and all(n in crew and bounded(t,pump.opened+WORK,min(now,pump.deadline+GRACE))
                            and signature(n, point, game.clock(t-game.minutes), spec) in people[n].observations
                            for point,(n,t) in pump.done.items())
                    and all(abs(end-other_end) >= WORK for p,(n,end) in pump.done.items()
                            for q,(m,other_end) in pump.done.items() if n == m and p != q)
                    and all(start >= end for n,start in pump.active.values() for m,end in pump.done.values() if n == m)
                    and all(n in crew and v["from"] in crew and n != v["from"] and set(v["done"]) <= set(pump.done)
                            and f"{v['from']}给我的私信：{v['text']}" in people[n].observations
                            for n,v in pump.notices.items())
                    and all(a["point"] in spec.points and a["worker"] in crew and bounded(a["start"],pump.opened,now)
                            and any(f"{a['worker']}已经接手{a['point']}，正在{spec.short}核对" in obs
                                    and "给我的私信：" in obs for obs in people[n].observations)
                            for n,notice in pump.notices.items() if (a := notice.get("assignment")) is not None)
                    and all(n in crew and set(targets) <= crew-{n} for n,targets in pump.helped.items())
                    and set(pump.requests) <= set(pump.concerns) <= crew
                    and (pump.ruling == "" or (pump.ruling in PUMP_ORDERS and pump.requests))
                    and type(pump.closed) is bool and pump.closed == (len(pump.done)==len(spec.points) or now>=pump.deadline+GRACE)
                    and not (pump.closed and pump.active))
            kit = pump.kit
            if kit is not None:
                checked(kit, isinstance(kit.readers, list) and set(kit.readers) <= set(people) and len(kit.readers) == len(set(kit.readers)))
                checked(kit, kit.material == spec.material and kit.posted == pump.opened+2 <= now and type(kit.signed) is bool
                        and ((kit.worker == "" and kit.start == -1 and not kit.signed)
                             or (kit.worker in crew and bounded(kit.start,kit.posted,min(now,kit.due-KIT_MINUTES))
                                 and kit.start_record(game) in people[kit.worker].observations
                                 and kit.signed == (now >= kit.start+KIT_MINUTES)
                                 and (kit.signature(game) in people[kit.worker].observations if kit.signed else
                                      people[kit.worker].location == DESK and kit.worker not in pump.travel
                                      and all(n != kit.worker for n,_ in pump.active.values())))))
        kit_mail = [(m["time"], m["text"]) for m in mail if m["from"] == ARCHIVIST and m["to"] == "市长"
                    and m["kind"] == "world_report" and m["text"].startswith(f"第二班{spec.material}交接回执。")]
        expected_kit_mail = []
        if pump.kit and data["minutes"] >= pump.kit.due:
            original_receipt = pump.kit.receipt(game)
            checked(pump.kit, original_receipt in people[ARCHIVIST].observations)
            expected_kit_mail.append((game.clock(pump.kit.due-game.minutes), original_receipt))
        checked(kit_mail, kit_mail == expected_kit_mail)
        if receipt and (receipt.offered or receipt.heard or receipt.considered or receipt.worker):
            checked(receipt, pump.kit and not pump.kit.signed and data["minutes"] > pump.kit.due)
            original = pump.kit.receipt(game)
            checked(receipt, all("我在交接台翻阅了副本："+original in people[n].observations for n in receipt.readers)
                    and all(any(m["sender"] == sender and m["recipient"] == n and m["text"] == original
                                for m in contact.letters) for n,sender in receipt.heard.items()))
            if receipt.worker:
                roll = night.milestones()[0] + 720
                checked(receipt, bounded(receipt.start, roll, min(data["minutes"], roll+720-KIT_MINUTES))
                        and receipt.signed == (data["minutes"] >= receipt.start+KIT_MINUTES)
                        and (receipt.signed or people[receipt.worker].location == DESK))
                if receipt.signed:
                    stamp = game.clock(receipt.start+KIT_MINUTES-game.minutes)
                    text = f"{stamp}，{receipt.worker}在{DESK}连续核对三分钟，补签第二班{pump.kit.material}交接单。"
                    checked(receipt, text in people[receipt.worker].observations and
                            any(m["time"] == stamp and m["text"] == text and m["from"] == ARCHIVIST
                                and m["to"] == "市长" for m in mail))
        copies = [m for m in mail if m.get("kind") == "revision_copy"]
        checked(revision, [m["to"] for m in copies] == revision.delivered and
                all(m["from"] == "市长" and m["text"] == COPY for m in copies))
        if petition.filed:
            checked(petition, any(m["from"] == WORKER and m["to"] == "市长" and m["text"] == JOINT_FORM for m in mail))
        checked(
            reports,
            isinstance(reports, list)
            and all(len(r) == 2 and r[0] in names and isinstance(r[1], str) for r in reports),
        )
    except (KeyError, TypeError, AttributeError, IndexError) as error:
        raise ValueError("存档字段缺失或格式无效。") from error

    for key, value in flags.items():
        setattr(game.world, key, value)
    game.world.people, game.world.seen, game.world.heard_from = people, seen, heard
    game.world.report_status = status
    game.handover = handover
    game.dispatch = dispatch
    game.council = council
    game.term = term
    game.night = night
    if receipt is not None:
        game.receipt_followup = True
        game.receipt = receipt
    game.plans = plans
    game.personal_plans = game.personal_plans or "personal_plans" in data
    game.contact = contact
    game.pump = pump
    game.revision = revision
    game.desk_shift = desk
    game.ticket_watch = watch
    game.petition = petition
    game.pending_reader_inquiry = tuple(inquiry) if inquiry else None
    game.reader_deferred_view = deferred_view
    game.minutes, game.turn_number = data["minutes"], data["turn"]
    game.decision_seed = seed
    game.history, game.mayor_mail, game.reports = history, mail, reports
    game.cached_menu = None
