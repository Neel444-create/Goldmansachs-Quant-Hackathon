import sys
from itertools import combinations


def _read_input():
    data = sys.stdin.read().split()
    p = [0]

    def take(n=1):
        vals = data[p[0]:p[0] + n]
        p[0] += n
        return vals

    N, D, H = int(take()[0]), int(take()[0]), int(take()[0])

    users = []
    for _ in range(N):
        name = take()[0]
        budget = int(take()[0])
        energy = int(take()[0])
        k = int(take()[0])
        tags = set(take(k))
        users.append({"name": name, "budget": budget, "energy": energy, "tags": tags, "active": True})

    A = int(take()[0])
    activities = {}
    for _ in range(A):
        aid = int(take()[0])
        aname = take()[0]
        cost = int(take()[0])
        dur = int(take()[0])
        ec = int(take()[0])
        tag = take()[0]
        activities[aid] = {
            "id": aid,
            "name": aname,
            "cost": cost,
            "duration": dur,
            "energy": ec,
            "tag": tag,
        }

    E = int(take()[0])
    events = []
    for _ in range(E):
        etype = take()[0]
        if etype == "DROP":
            day = take()[0]
            user = take()[0]
            events.append(f"DROP {day} {user}")
        elif etype == "WEATHER":
            day = take()[0]
            tag = take()[0]
            events.append(f"WEATHER {day} {tag}")
        elif etype == "FATIGUE":
            day = take()[0]
            user = take()[0]
            ne = take()[0]
            events.append(f"FATIGUE {day} {user} {ne}")
        elif etype == "BUDGET":
            day = take()[0]
            user = take()[0]
            nb = take()[0]
            events.append(f"BUDGET {day} {user} {nb}")
    return N, D, H, users, activities, events


def fmt_day(day, ids, cost, sat):
    if not ids:
        return f"Day {day}: REST | cost=0 satisfaction=0"
    return f"Day {day}: {' '.join(str(i) for i in sorted(ids))} | cost={cost} satisfaction={sat}"


def plan_trip(N, D, H, users, activities, events):
    def active_users():
        return [u for u in users if u["active"]]

    def score(ids):
        group = active_users()
        return sum(
            sum(1 for u in group if activities[aid]["tag"] in u["tags"])
            for aid in ids
        )

    def total_cost(ids):
        return sum(activities[aid]["cost"] for aid in ids)

    def best_day_plan(available, blocked_tags):
        group = active_users()
        if not group:
            return []

        budget_limit = min(u["budget"] for u in group)
        energy_limit = min(u["energy"] for u in group)
        ids = sorted(aid for aid in available if activities[aid]["tag"] not in blocked_tags)

        def rank(entry):
            sat, cost, chosen = entry
            return (-sat, cost, chosen)

        def dominates(a, b):
            return rank(a) <= rank(b)

        def add_entry(entries, candidate):
            for entry in entries:
                if dominates(entry, candidate):
                    return entries
            return [entry for entry in entries if not dominates(candidate, entry)] + [candidate]

        dp = {(0, 0): [(0, 0, ())]}
        for aid in ids:
            a = activities[aid]
            points = sum(1 for u in group if a["tag"] in u["tags"])
            updates = {state: entries[:] for state, entries in dp.items()}

            for (dur, energy), entries in dp.items():
                for sat, cost, chosen in entries:
                    nd = dur + a["duration"]
                    ne = energy + a["energy"]
                    nc = cost + a["cost"]
                    if nd > H or ne > energy_limit or nc > budget_limit:
                        continue
                    candidate = (sat + points, nc, chosen + (aid,))
                    state = (nd, ne)
                    updates[state] = add_entry(updates.get(state, []), candidate)
            dp = updates

        best = (0, 0, ())
        for entries in dp.values():
            for entry in entries:
                if rank(entry) < rank(best):
                    best = entry
        return list(best[2])

    def build_plan(start_day, used_before, weather):
        plan_part = {}
        used = set(used_before)
        all_ids = set(activities)
        for day in range(start_day, D + 1):
            chosen = best_day_plan(all_ids - used, weather.get(day, set()))
            plan_part[day] = chosen
            used.update(chosen)
        return plan_part

    def apply_event(line, weather):
        parts = line.split()
        etype = parts[0]
        day = int(parts[1])

        if etype == "WEATHER":
            weather.setdefault(day, set()).add(parts[2])
        elif etype == "DROP":
            name = parts[2]
            for u in users:
                if u["name"] == name:
                    u["active"] = False
                    break
        elif etype == "FATIGUE":
            name = parts[2]
            energy = int(parts[3])
            for u in users:
                if u["name"] == name:
                    u["energy"] = energy
                    break
        elif etype == "BUDGET":
            name = parts[2]
            budget = int(parts[3])
            for u in users:
                if u["name"] == name:
                    u["budget"] = budget
                    break
        return day

    weather = {}
    current_plan = build_plan(1, set(), weather)

    lines = ["=== PLAN ==="]
    for day in range(1, D + 1):
        ids = current_plan[day]
        lines.append(fmt_day(day, ids, total_cost(ids), score(ids)))

    for idx, event in enumerate(events, 1):
        event_day = apply_event(event, weather)
        used_before = set()
        for day in range(1, event_day):
            used_before.update(current_plan.get(day, []))

        current_plan.update(build_plan(event_day, used_before, weather))

        lines.append(f"=== EVENT {idx}: {event} ===")
        for day in range(event_day, D + 1):
            ids = current_plan[day]
            lines.append(fmt_day(day, ids, total_cost(ids), score(ids)))

    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    _N, _D, _H, _users, _activities, _events = _read_input()
    sys.stdout.write(plan_trip(_N, _D, _H, _users, _activities, _events))
