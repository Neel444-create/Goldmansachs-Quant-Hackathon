# Group Trip Planner

Goldman Sachs India Hackathon 2026 - CS, Problem 2

## Story

You and your friends are planning a multi-day group trip. Every member has a different daily budget, different interests, and a different energy level. The planner must choose a joint itinerary, then re-plan whenever real-world events change the group state.

## Objective

For each day, choose a subset of eligible activities that maximizes group satisfaction while respecting fairness constraints.

Interest tags are drawn from:

```text
ADVENTURE, CULTURE, FOOD, NATURE, SHOPPING, NIGHTLIFE
```

## Feasibility Constraints

For the active travelers `U`, a candidate subset `S` is feasible only if:

```text
sum(cost(a) for a in S) <= min(u.budget for u in U)
sum(energy(a) for a in S) <= min(u.energy for u in U)
sum(duration(a) for a in S) <= H
```

An activity is eligible on day `d` if:

- It has not been chosen on a previous day.
- Its tag is not weather-blocked on day `d`.

## Satisfaction Score

```text
satisfaction(S) = sum over a in S of number of active travelers who like tag(a)
```

## Tie-Breaking

Pick the subset with the smallest tuple:

```text
(-satisfaction, total_cost, sorted_activity_id_list)
```

This means:

1. Maximize satisfaction.
2. If tied, minimize total cost.
3. If still tied, choose the lexicographically smallest sorted activity ID list.

## Operational Rules

- If no non-empty feasible subset exists, the day is `REST`.
- Once an activity is chosen, it is removed from future eligibility.
- Events can change the active group, budgets, energies, or weather-blocked tags.
- After each event, remaining days are planned under the new state.

## Input Format

```text
N D H
<userLine>          x N
A
<activityLine>      x A
E
<eventLine>         x E
```

User line:

```text
name dailyBudget energy k tag1 tag2 ... tagk
```

Activity line:

```text
id name cost duration energy tag
```

Event lines:

```text
WEATHER day tag
DROP day name
FATIGUE day name energy
BUDGET day name budget
```

Event effects apply from the event day onward, except `WEATHER`, which blocks the tag on that day.

## Output Format

Print the initial plan:

```text
=== PLAN ===
Day 1: <ids ...>|REST | cost=<c> satisfaction=<s>
...
Day D: ...
```

Then, for each event in input order:

```text
=== EVENT i: <original event line verbatim> ===
Day <event_day>: ...
...
Day D: ...
```

Activity IDs are printed in ascending order, separated by one space. The output must end with a single newline.

## Example

Activities:

| ID | Tag | Cost | Energy | Duration | Points |
| --- | --- | ---: | ---: | ---: | ---: |
| A1 | FOOD | 20 | 20 | 3 | 2 |
| A2 | NATURE | 25 | 30 | 4 | 1 |
| A3 | CULTURE | 30 | 40 | 4 | 1 |

With limits of cost `50`, energy `60`, and time `7`, both `{A1, A2}` and `{A1, A3}` have satisfaction `3`. The planner chooses `{A1, A2}` because it has the lower total cost.
