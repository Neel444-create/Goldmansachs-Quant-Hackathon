# Multi-Agent Drone Routing in a Temporal Urban Grid

Goldman Sachs India Hackathon 2026 - CS

## Background

In 2026, urban logistics have fully transitioned to autonomous drone fleets. City regulations include dynamic No-Fly Zones (NFZs), such as zones around scheduled events, VIP convoys, or construction sites, that activate and deactivate at specific times.

The objective is to build a routing engine that manages a fleet of drones to complete deliveries while navigating shifting constraints and optimizing limited battery life.

## Problem Statement

You are given a 2D coordinate grid representing a city. Assign and route a fleet of `N` drones from a central warehouse to complete `M` deliveries.

- Drones start at the warehouse: `(map_size[0] / 2, map_size[1] / 2)`.
- Each drone can carry multiple packages in one trip if total weight does not exceed `max_payload`.
- After completing deliveries, a drone must return to the warehouse or a charging station.
- Mid-air stops are prohibited.
- All distances are Euclidean.
- Drones fly in straight lines between consecutive path points.
- Drones do not collide; multiple drones may occupy the same coordinates simultaneously.

## Constants

- Drone speed: `1` distance unit per timestep.
- Battery capacity: `500` energy units per drone.
- Charge rate: `2` energy units per timestep at charging stations.

## Input Format

The program accepts a JSON object:

```json
{
  "map_size": [100, 100],
  "drones": [
    {"id": "drone_1", "max_payload": 1.0}
  ],
  "deliveries": [
    {"id": "d1", "x": 20, "y": 30, "weight": 0.3, "deadline": 200}
  ],
  "charging_stations": [
    {"x": 50, "y": 50, "slots": 2}
  ],
  "no_fly_zones": [
    {
      "shape": "circle",
      "center": [80, 80],
      "radius": 15,
      "T_start": 0,
      "T_end": 150
    },
    {
      "shape": "rectangle",
      "corners": [[120, 120], [140, 160]],
      "T_start": 50,
      "T_end": 300
    }
  ]
}
```

## Field Definitions

- `map_size`: `[Width, Height]`.
- `drones`: each drone has `id` and `max_payload`.
- `deliveries`: each delivery has `id`, `x`, `y`, `weight`, and `deadline`.
- `charging_stations`: each station has `x`, `y`, and `slots`.
- `no_fly_zones`: dynamic circle or rectangle zones with `T_start` and `T_end`.

## Constraints

### No-Fly Zones

NFZs are circular or rectangular areas with active windows `[T_start, T_end]`.

- A drone cannot enter or pass through an active NFZ.
- A drone may pass through the same area when the NFZ is inactive.
- NFZs are known upfront.

For a segment from point `A` to point `B` departing at time `t0`, the drone reaches intermediate point `P` at:

```text
t0 + dist(A, P)
```

If an NFZ is active at point `P` at that time, the path is blocked.

If a path is blocked, the drone may wait at its current location. Waiting consumes no battery.

### Energy Model

Energy consumed per leg:

```text
E_leg = distance * (1 + current_payload_weight)
```

Payload decreases after deliveries. Battery must always remain at least `0`.

### Charging Stations

- Charging stations have limited slots.
- If all slots are occupied, drones wait without using battery.
- Drones may leave once sufficiently charged.

### Deliveries and Deadlines

- Each delivery has a strict deadline.
- Arrival must be on or before the deadline.
- Each delivery can only be delivered once.

### Warehouse and Pickup Rules

- `PICKUP` actions only occur at the warehouse.
- Upon return to warehouse, drones are fully recharged to `500`.
- Drones may make multiple trips.

## Output Format

The program must output:

```json
{
  "flight_manifest": [
    {
      "drone_id": "drone_1",
      "path": [
        {
          "x": 50,
          "y": 50,
          "t": 0.0,
          "action": "PICKUP",
          "delivery_ids": ["d1", "d3"]
        },
        {
          "x": 20,
          "y": 30,
          "t": 42.4,
          "action": "DELIVER",
          "delivery_id": "d1"
        },
        {
          "x": 50,
          "y": 50,
          "t": 92.0,
          "action": "RETURN"
        }
      ]
    }
  ]
}
```

## Actions

- `PICKUP`: drone picks up packages at warehouse. Must include `delivery_ids`.
- `DELIVER`: drone delivers one package. Must include `delivery_id`.
- `CHARGE`: drone arrives at charging station.
- `CHARGE_COMPLETE`: drone finishes charging.
- `WAIT`: drone waits at current position.
- `WAYPOINT`: intermediate navigation point.
- `RETURN`: drone returns to warehouse or charging station.

## Scoring

```text
raw_score = (successful_deliveries * 100) - (total_energy * 0.1) - (makespan * 0.05)
```

Where:

- `successful_deliveries`: deliveries completed on time with no violations.
- `total_energy`: sum of energy across all drone legs.
- `makespan`: latest timestamp in the flight manifest.

Invalid solutions score `0`.

## Validation Rules

- Each drone path must start with `PICKUP` and end with `RETURN`.
- Time must be monotonically non-decreasing.
- Travel time between consecutive points must equal Euclidean distance.
- Battery must never go below `0`.
- Payload must not exceed `max_payload`.
- No path segment may pass through an active NFZ.
- A delivery counts only at exact delivery coordinates on or before deadline.
- Each delivery can be delivered once.

## Sample Input 0

```json
{
  "map_size": [100, 100],
  "drones": [
    {"id": "drone_1", "max_payload": 1.0}
  ],
  "deliveries": [
    {"id": "d1", "x": 70, "y": 60, "weight": 0.3, "deadline": 200},
    {"id": "d2", "x": 30, "y": 80, "weight": 0.4, "deadline": 200}
  ],
  "charging_stations": [],
  "no_fly_zones": []
}
```

## Sample Output 0

```json
{
  "flight_manifest": [
    {
      "drone_id": "drone_1",
      "path": [
        {"x": 50, "y": 50, "t": 0.0, "action": "PICKUP", "delivery_ids": ["d1", "d2"]},
        {"x": 70, "y": 60, "t": 22.36, "action": "DELIVER", "delivery_id": "d1"},
        {"x": 30, "y": 80, "t": 67.08, "action": "DELIVER", "delivery_id": "d2"},
        {"x": 50, "y": 50, "t": 103.14, "action": "RETURN"}
      ]
    }
  ]
}
```

## Sample Input 1

```json
{
  "map_size": [200, 200],
  "drones": [
    {"id": "drone_1", "max_payload": 1.0}
  ],
  "deliveries": [
    {"id": "d1", "x": 10, "y": 100, "weight": 0.3, "deadline": 200.0},
    {"id": "d2", "x": 10, "y": 10, "weight": 0.3, "deadline": 350.0},
    {"id": "d3", "x": 100, "y": 10, "weight": 0.3, "deadline": 500.0}
  ],
  "charging_stations": [
    {"x": 100, "y": 10}
  ],
  "no_fly_zones": [
    {
      "shape": "circle",
      "center": [100, 55],
      "radius": 15,
      "T_start": 0.0,
      "T_end": 150.0
    }
  ]
}
```

## Sample Output 1

```json
{
  "flight_manifest": [
    {
      "drone_id": "drone_1",
      "path": [
        {"x": 100, "y": 100, "t": 0.0, "action": "PICKUP", "delivery_ids": ["d1", "d2", "d3"]},
        {"x": 10, "y": 100, "t": 90.0, "action": "DELIVER", "delivery_id": "d1"},
        {"x": 10, "y": 10, "t": 180.0, "action": "DELIVER", "delivery_id": "d2"},
        {"x": 100, "y": 10, "t": 270.0, "action": "DELIVER", "delivery_id": "d3"},
        {"x": 100, "y": 10, "t": 270.0, "action": "CHARGE"},
        {"x": 100, "y": 10, "t": 281.0, "action": "CHARGE_COMPLETE"},
        {"x": 100, "y": 100, "t": 371.0, "action": "RETURN"}
      ]
    }
  ]
}
```
