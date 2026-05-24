import json
import math
import sys


BATTERY_CAPACITY = 500.0
EPS = 1e-7
MAX_SEEDS = 16
MAX_CANDIDATES = 22
MAX_BATCH_SIZE = 5


def distance(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def point_of(obj):
    return (float(obj["x"]), float(obj["y"]))


def interval_overlaps(a0, a1, b0, b1):
    return max(a0, b0) <= min(a1, b1) + EPS


def circle_crossing_interval(a, b, zone):
    cx, cy = zone["center"]
    r = float(zone["radius"])
    ax, ay = a[0] - cx, a[1] - cy
    bx, by = b[0] - cx, b[1] - cy
    dx, dy = bx - ax, by - ay
    aa = dx * dx + dy * dy
    if aa <= EPS:
        return (0.0, 0.0) if ax * ax + ay * ay <= r * r + EPS else None

    bb = 2.0 * (ax * dx + ay * dy)
    cc = ax * ax + ay * ay - r * r
    disc = bb * bb - 4.0 * aa * cc
    if disc < -EPS:
        return None
    if disc < 0.0:
        disc = 0.0

    root = math.sqrt(disc)
    u1 = (-bb - root) / (2.0 * aa)
    u2 = (-bb + root) / (2.0 * aa)
    lo = max(0.0, min(u1, u2))
    hi = min(1.0, max(u1, u2))
    if lo <= hi + EPS:
        seg_len = math.sqrt(aa)
        return (lo * seg_len, hi * seg_len)
    return None


def rectangle_crossing_interval(a, b, zone):
    (x1, y1), (x2, y2) = zone["corners"]
    xmin, xmax = min(x1, x2), max(x1, x2)
    ymin, ymax = min(y1, y2), max(y1, y2)
    dx, dy = b[0] - a[0], b[1] - a[1]
    lo, hi = 0.0, 1.0

    for p, d, mn, mx in ((a[0], dx, xmin, xmax), (a[1], dy, ymin, ymax)):
        if abs(d) <= EPS:
            if p < mn - EPS or p > mx + EPS:
                return None
        else:
            t1 = (mn - p) / d
            t2 = (mx - p) / d
            lo = max(lo, min(t1, t2))
            hi = min(hi, max(t1, t2))
            if lo > hi + EPS:
                return None

    seg_len = distance(a, b)
    return (lo * seg_len, hi * seg_len)


def crossing_interval(a, b, zone):
    if zone.get("shape") == "circle":
        return circle_crossing_interval(a, b, zone)
    return rectangle_crossing_interval(a, b, zone)


def blocking_end_time(a, b, start_t, zones):
    latest = None
    for zone in zones:
        interval = crossing_interval(a, b, zone)
        if interval is None:
            continue
        enter_d, exit_d = interval
        active_start = float(zone["T_start"])
        active_end = float(zone["T_end"])
        if interval_overlaps(start_t + enter_d, start_t + exit_d, active_start, active_end):
            latest = active_end if latest is None else max(latest, active_end)
    return latest


def safe_arrival_time(a, b, start_t, zones):
    t = float(start_t)
    waits = []
    for _ in range(64):
        block_until = blocking_end_time(a, b, t, zones)
        if block_until is None:
            return t + distance(a, b), waits
        new_t = max(t, block_until + EPS)
        if new_t <= t + EPS:
            new_t = t + EPS
        waits.append(new_t)
        t = new_t
    return None, waits


def detour_points_for_zone(zone):
    points = []
    margin = 1.0
    if zone.get("shape") == "circle":
        cx, cy = float(zone["center"][0]), float(zone["center"][1])
        r = float(zone["radius"]) + margin
        for angle in (0.0, math.pi / 4.0, math.pi / 2.0, 3.0 * math.pi / 4.0,
                      math.pi, 5.0 * math.pi / 4.0, 3.0 * math.pi / 2.0,
                      7.0 * math.pi / 4.0):
            points.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))
    else:
        (x1, y1), (x2, y2) = zone["corners"]
        xmin, xmax = min(float(x1), float(x2)), max(float(x1), float(x2))
        ymin, ymax = min(float(y1), float(y2)), max(float(y1), float(y2))
        points.extend(
            [
                (xmin - margin, ymin - margin),
                (xmin - margin, ymax + margin),
                (xmax + margin, ymin - margin),
                (xmax + margin, ymax + margin),
            ]
        )
    return points


def relevant_blocking_zones(a, b, start_t, zones):
    direct_len = distance(a, b)
    relevant = []
    for zone in zones:
        if crossing_interval(a, b, zone) is None:
            continue
        if interval_overlaps(start_t, start_t + direct_len, float(zone["T_start"]), float(zone["T_end"])):
            relevant.append(zone)
    return relevant


def plan_segment(a, b, start_t, zones, latest_arrival=None):
    direct_arrival, direct_waits = safe_arrival_time(a, b, start_t, zones)
    best = None
    if direct_arrival is not None:
        best = {
            "arrival": direct_arrival,
            "distance": distance(a, b),
            "events": [{"kind": "WAIT", "x": a[0], "y": a[1], "t": w} for w in direct_waits],
        }

    blockers = relevant_blocking_zones(a, b, start_t, zones)
    if not blockers:
        return best
    if best is not None and (latest_arrival is None or best["arrival"] <= latest_arrival + EPS):
        return best

    nodes = [tuple(a), tuple(b)]
    seen = {nodes[0], nodes[1]}
    for zone in blockers:
        for p in detour_points_for_zone(zone):
            key = (round(p[0], 8), round(p[1], 8))
            if key not in seen:
                seen.add(key)
                nodes.append(p)

    n = len(nodes)
    times = [float("inf")] * n
    dists = [float("inf")] * n
    prev = [None] * n
    prev_waits = [[] for _ in range(n)]
    used = [False] * n
    times[0] = float(start_t)
    dists[0] = 0.0

    for _ in range(n):
        u = None
        for i in range(n):
            if not used[i] and (u is None or times[i] < times[u]):
                u = i
        if u is None or times[u] == float("inf"):
            break
        if u == 1:
            break
        used[u] = True
        for v in range(1, n):
            if u == v or used[v]:
                continue
            arrival, waits = safe_arrival_time(nodes[u], nodes[v], times[u], zones)
            if arrival is None:
                continue
            ndist = dists[u] + distance(nodes[u], nodes[v])
            if arrival + EPS < times[v] or (abs(arrival - times[v]) <= EPS and ndist < dists[v]):
                times[v] = arrival
                dists[v] = ndist
                prev[v] = u
                prev_waits[v] = waits

    if times[1] == float("inf"):
        return best

    chain = []
    cur = 1
    while cur != 0:
        chain.append(cur)
        cur = prev[cur]
        if cur is None:
            return best
    chain.append(0)
    chain.reverse()

    events = []
    for i in range(1, len(chain)):
        u, v = chain[i - 1], chain[i]
        for wait_t in prev_waits[v]:
            events.append({"kind": "WAIT", "x": nodes[u][0], "y": nodes[u][1], "t": wait_t})
        if v != 1:
            events.append({"kind": "WAYPOINT", "x": nodes[v][0], "y": nodes[v][1], "t": times[v]})

    candidate = {"arrival": times[1], "distance": dists[1], "events": events}
    if best is None or candidate["arrival"] + EPS < best["arrival"]:
        return candidate
    return best


def simulate_trip(warehouse, deliveries_by_id, order, start_t, zones, return_home=True):
    current = tuple(warehouse)
    t = float(start_t)
    payload = sum(deliveries_by_id[d]["weight"] for d in order)
    energy = 0.0
    events = []

    for delivery_id in order:
        delivery = deliveries_by_id[delivery_id]
        target = point_of(delivery)
        leg_dist = distance(current, target)
        if zones:
            segment = plan_segment(current, target, t, zones, float(delivery["deadline"]))
            if segment is None:
                return None
            arrival = segment["arrival"]
            events.extend(segment["events"])
            leg_dist = segment["distance"]
        else:
            arrival = t + leg_dist
        energy += leg_dist * (1.0 + payload)
        if energy > BATTERY_CAPACITY + EPS or arrival > float(delivery["deadline"]) + EPS:
            return None
        events.append(
            {
                "kind": "DELIVER",
                "x": target[0],
                "y": target[1],
                "t": arrival,
                "delivery_id": delivery_id,
            }
        )
        t = arrival
        current = target
        payload -= delivery["weight"]

    if return_home:
        target = tuple(warehouse)
        leg_dist = distance(current, target)
        if zones:
            segment = plan_segment(current, target, t, zones)
            if segment is None:
                return None
            arrival = segment["arrival"]
            events.extend(segment["events"])
            leg_dist = segment["distance"]
        else:
            arrival = t + leg_dist
        energy += leg_dist * (1.0 + max(0.0, payload))
        if energy > BATTERY_CAPACITY + EPS:
            return None
        events.append({"kind": "RETURN", "x": target[0], "y": target[1], "t": arrival})
        t = arrival

    return {"events": events, "finish": t, "energy": energy}


def order_batch(warehouse, deliveries_by_id, delivery_ids):
    remaining = set(delivery_ids)
    current = tuple(warehouse)
    ordered = []
    while remaining:
        def key(delivery_id):
            d = deliveries_by_id[delivery_id]
            return (
                float(d["deadline"]),
                distance(current, point_of(d)),
                -float(d["weight"]),
            )

        chosen = min(remaining, key=key)
        ordered.append(chosen)
        remaining.remove(chosen)
        current = point_of(deliveries_by_id[chosen])
    return ordered


def make_trip(warehouse, drone, unassigned_ids, deliveries_by_id, zones):
    capacity = float(drone["max_payload"])
    start_t = float(drone["time"])
    best = None
    max_seeds = 10 if zones else MAX_SEEDS
    max_candidates = 14 if zones else MAX_CANDIDATES
    max_batch = 4 if zones else MAX_BATCH_SIZE

    all_ids = sorted(
        unassigned_ids,
        key=lambda d: (
            float(deliveries_by_id[d]["deadline"]),
            distance(tuple(warehouse), point_of(deliveries_by_id[d])),
        ),
    )
    seed_ids = all_ids[:max_seeds]

    for seed in seed_ids:
        if deliveries_by_id[seed]["weight"] > capacity + EPS:
            continue
        batch = [seed]
        batch_weight = float(deliveries_by_id[seed]["weight"])
        order = order_batch(warehouse, deliveries_by_id, batch)
        sim = simulate_trip(warehouse, deliveries_by_id, order, start_t, zones)
        if sim is None:
            continue

        improved = True
        while improved and len(batch) < max_batch:
            improved = False
            candidate_best = None
            current_point = point_of(deliveries_by_id[order[-1]])
            candidates = sorted(
                (d for d in all_ids[:max_candidates * 2] if d not in batch),
                key=lambda d: (
                    float(deliveries_by_id[d]["deadline"]),
                    distance(current_point, point_of(deliveries_by_id[d])),
                ),
            )[:max_candidates]
            for candidate in candidates:
                if candidate in batch:
                    continue
                new_weight = batch_weight + float(deliveries_by_id[candidate]["weight"])
                if new_weight > capacity + EPS:
                    continue
                new_batch = batch + [candidate]
                new_order = order_batch(warehouse, deliveries_by_id, new_batch)
                new_sim = simulate_trip(warehouse, deliveries_by_id, new_order, start_t, zones)
                if new_sim is None:
                    continue
                value = (
                    len(new_order),
                    -new_sim["finish"],
                    -new_sim["energy"],
                )
                if candidate_best is None or value > candidate_best[0]:
                    candidate_best = (value, new_batch, new_weight, new_order, new_sim)
            if candidate_best is not None:
                _, batch, batch_weight, order, sim = candidate_best
                improved = True

        value = (len(order), -sim["finish"], -sim["energy"])
        if best is None or value > best[0]:
            best = (value, order, sim)

    if best is None:
        return None
    return {"order": best[1], "sim": best[2]}


def append_trip_to_path(path, warehouse, order, sim):
    start_t = path[-1]["t"] if path else 0.0
    path.append(
        {
            "x": warehouse[0],
            "y": warehouse[1],
            "t": start_t,
            "action": "PICKUP",
            "delivery_ids": order,
        }
    )
    for event in sim["events"]:
        if event["kind"] == "WAIT":
            path.append({"x": event["x"], "y": event["y"], "t": event["t"], "action": "WAIT"})
        elif event["kind"] == "WAYPOINT":
            path.append({"x": event["x"], "y": event["y"], "t": event["t"], "action": "WAYPOINT"})
        elif event["kind"] == "DELIVER":
            path.append(
                {
                    "x": event["x"],
                    "y": event["y"],
                    "t": event["t"],
                    "action": "DELIVER",
                    "delivery_id": event["delivery_id"],
                }
            )
        elif event["kind"] == "RETURN":
            path.append({"x": event["x"], "y": event["y"], "t": event["t"], "action": "RETURN"})


def solve(warehouse, drones, deliveries, no_fly_zones, charging_stations):
    deliveries_by_id = {
        d["id"]: {
            "id": d["id"],
            "x": float(d["x"]),
            "y": float(d["y"]),
            "weight": float(d["weight"]),
            "deadline": float(d["deadline"]),
        }
        for d in deliveries
    }
    unassigned = set(deliveries_by_id)
    drone_states = [
        {"id": d["id"], "max_payload": float(d["max_payload"]), "time": 0.0, "path": []}
        for d in drones
    ]

    while unassigned:
        best_choice = None
        for drone in drone_states:
            trip = make_trip(warehouse, drone, unassigned, deliveries_by_id, no_fly_zones)
            if trip is None:
                continue
            sim = trip["sim"]
            order = trip["order"]
            value = (
                len(order),
                -sim["finish"],
                -sim["energy"],
                -float(drone["time"]),
            )
            if best_choice is None or value > best_choice[0]:
                best_choice = (value, drone, trip)

        if best_choice is None:
            break

        _, drone, trip = best_choice
        append_trip_to_path(drone["path"], warehouse, trip["order"], trip["sim"])
        drone["time"] = trip["sim"]["finish"]
        for delivery_id in trip["order"]:
            unassigned.discard(delivery_id)

    return [
        {"drone_id": drone["id"], "path": drone["path"]}
        for drone in drone_states
        if drone["path"]
    ]


input_data = json.loads(sys.stdin.read())

map_size = input_data["map_size"]
warehouse = [float(map_size[0]) / 2.0, float(map_size[1]) / 2.0]
drones = input_data["drones"]
deliveries = input_data["deliveries"]
no_fly_zones = input_data.get("no_fly_zones", [])
charging_stations = input_data.get("charging_stations", [])

result = solve(warehouse, drones, deliveries, no_fly_zones, charging_stations)
print(json.dumps({"flight_manifest": result}, separators=(",", ":")))
