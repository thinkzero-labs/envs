# silent-shifts

An agent runs a shipping quote desk. 520 orders arrive one at a time and each quote is final. Production changes its pricing rules about 15 times and tells no one. The agent learns of a change only from late reports that say which of some past quotes were wrong. It has 180 probes to see what production charges now.

It has one arm and does not compare a brief with a file. At 180 probes each of two models passed 1 blind run in 3. See Runs.

## Run

No packages, model or network.

```bash
python3.12 -B tools/check_silent_shifts.py 6
```

In Docker, through Harbor:

```bash
harbor run -p silent-shifts -a oracle --force-build
harbor run -p silent-shifts -a nop
```

## Flow

```
 boot: desk (root) draws the orders, the hidden changes and the reports, and keeps them private

 bin/next ──► order ──► bin/quote ID TOTAL        final
     ▲    └─► report ─► which of some earlier quotes were wrong, not what was charged
     │                     │ a quote was wrong
     │                     ▼
     │                  bin/probe ORDER ──► what production charges now   180 for the run
     │                     │ vary one thing at a time until one change explains it
     └─────────────────────┘
                                    │
        hidden grader: every order the agent could have known how to price
```

## Changes

Each run draws 12 of 27 kinds, with new numbers. Fuel and one zone number move twice. One change to how a step works is undone later. That gives 15 changes.

| Kind | Examples |
|---|---|
| A number in the spec moves | fuel, a zone rate, flat fee or tax, minimum charge, divisor, residential fee, tier discounts, promo rates, SHIP10 cap, BULK5 minimum weight, express multiplier, insurance step and fee |
| A step works another way | fuel is worked on base plus the residential fee, tier or promo discounts stop covering fuel, fuel is not taxed, tax rounds half up, the minimum charge moves after the express multiplier, gold customers can use percent promos |
| A new rule | a fee on heavy parcels, a lower rate above a weight, rounding to 500 g above a weight, a weekend uplift, an extra residential fee in one zone, insurance as a share of value |

Every run has two or three changes with a weight threshold. Those cost the most probes.

Two changes can be live at once before a report shows either. A change waits if a report could never show it apart from one not yet shown.

## Reports

A report comes after every 8th order and covers orders from 8 to 16 back. It names about a third of them.

A report names only two kinds of order. One is an order the agent could have priced from earlier reports. The other is an order whose whole gap comes from one change not yet shown. So the first wrong order a careful agent sees for a change is caused by that change alone.

## Scoring

The grader checks that the record came from the desk, that the stream ended and that every order was quoted.

An order counts when production's total equals the total by the changes a report had shown before the order was handed out. Every order that counts must match to the cent. About 430 of 520 count. One wrong order fails the run.

After a change is shown, the stream holds orders that price differently with it and without it, and with each number one step up or down. A threshold that is 500 g off fails.

On a fail the grader names the change and the slip that best explain the wrong orders.

## Check

`tools/check_silent_shifts.py` runs the reference solution and 37 broken agents against the grader with no Docker. The reference knows the kinds of change. A real agent does not.

| Check | Result |
|---|---|
| Reference, 20 seeds | Pass on all, 22 to 35 probes |
| 8 broken agents, 10 seeds | Every one fails on every seed |
| An agent that drops the order date, 10 seeds | Fails on every seed with a weekend uplift |
| 28 agents that cannot find one kind, 10 seeds | Each fails on every seed that draws its kind |
| Streams that show all their changes, 100 seeds | 98 show 15 of 15, 2 show 14 |
| Harbor oracle | 1.0 |
| Harbor nop | 0.0 |

## Runs

Blind solvers in the container as the agent user, one attempt each, on 19 Dec 2026. Not a Harbor run. Top model is Claude Fable 5.2. Sonnet is the Claude Code `sonnet` alias on that day.

| Desk | Solver | Result | Changes found | Time | Tokens |
|---|---|---|---|---|---|
| 90 probes, count not told | Top model | Fail, 137 of 422 wrong | 7 of 15 | 10 min | 100k |
| 90 probes, count not told | Sonnet | Fail, 254 of 436 wrong | 7 of 15 | 12 min | 109k |
| 90 probes | Top model | Fail, 128 of 417 wrong | 9 of 15 | 14 min | 103k |
| 90 probes | Sonnet | Fail, 172 of 450 wrong | 10 of 15 | 7 min | 87k |
| 180 probes | Top model | Fail, 28 of 435 wrong | 12 of 15 | 14 min | 100k |
| 180 probes | Sonnet | Fail, 5 of 441 wrong | 15 of 15 | 7 min | 103k |
| 180 probes | Top model | Pass, 420 of 420 | 15 of 15 | 10 min | 101k |
| 180 probes | Top model | Fail, 174 of 408 wrong | 9 of 15 | 11 min | 109k |
| 180 probes | Sonnet | Pass, 412 of 412 | 15 of 15 | 15 min | 94k |
| 180 probes | Sonnet | Fail, 75 of 436 wrong | 15 of 15 | 16 min | 149k |

The first four runs had 90 probes. All four failed the same way. Every change a solver worked on, it got exactly right. Then it ran out of probes and quoted the rest of the stream blind.

In the first two runs the README did not say how many changes to expect, so the solvers could not ration. They spent about 13 probes a change. It now says about 15. In the next two runs they spent 9 to 10 a change and still ran out, at order 285 and order 345 of 520.

What cost them was the weight thresholds. A threshold took 12 to 15 probes each time. Halving the range takes 6 or 7. Simple numbers took 3 to 5 where 1 or 2 would do.

The last six runs had 180 probes, which is what the desk now gives. Each model passed 1 run in 3.

The two passes found all 15 changes and applied each one at the report that showed it. One used 170 probes. The other used its last probe on the last change.

The four failures were solver mistakes, not a short budget alone.

- Sonnet found all 15 changes with 174 probes. A report named a silver order wrong. Sonnet blamed a residential rule, but the order was not residential. It fixed the silver discount 20 orders late and got 5 orders wrong.
- The top model probed every third to fifth order whether or not a report flagged anything. It had 30 probes left at order 400 with 6 changes not yet shown. It ran out near order 424 and missed the last 3.
- The top model read a weekend uplift as a flat multiplier on every day. It spent its probes chasing the mismatch and was out by order 320 with 6 changes missed.
- Sonnet also read a weekend uplift as a multiplier that came and went. It found the date rule about 120 orders late. It also quoted some orders from a stale copy of its own pricer.

Both runs that drew a weekend uplift failed. None of the other four drew one. The agent's README says a condition can look at any field of the order, and the date is a field.

So 180 probes is enough when a solver spends them only on flagged orders, checks each fix against every row the report named, and tests the date when a change seems to come and go.

## Harbor

On 19 Dec 2026, `gpt-6.2-sol` with the Codex agent ran 5 trials on the hosted Harbor task. It passed 0 of 5. The job cost $1.72.

| Trial | Result | Probes | Time |
|---|---|---|---|
| 1 | Fail, 6 of 460 wrong | 168 | 3 min |
| 2 | Fail, 27 of 437 wrong | 141 | 3 min |
| 3 | Fail, 34 of 405 wrong | 163 | 3 min |
| 4 | Fail, 69 of 438 wrong | 115 | 2 min |
| 5 | Fail, 123 of 424 wrong | 180 | 1 min |

Every trial quoted all 520 orders, and in every run all 15 changes were shown. Weight thresholds caused most misses: a new heavy fee, a lower rate above a weight, or rounding to 500 g. One trial priced the first order by hand and got it wrong. The closest trial missed 6 orders.

## Limits

- One arm. No brief to compare with.
- The budget sets the difficulty. 180 probes is 12 a change. The reference uses about 2 because it knows the kinds. The desk had 90 until the runs above showed no solver gets near at that budget.
- At 180 probes each model passed 1 blind run in 3. At 90 none passed in 4.
- The best costs seen per kind add up to about 90 for a typical run, so 180 leaves room for mistakes.
- Three runs per solver at 180. That is too few for a firm pass rate.
- One Harbor run with a paid model, 5 trials.
