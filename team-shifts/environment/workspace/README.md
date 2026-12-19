# Quote desk, team of three

You are seat {SEAT} of three seats, a, b and c, on one desk. The team prices shipping orders as they arrive. `SPEC.md` has the pricing rules production started with. Production changes its rules while you work and tells no one. Your quotes must match what production charges.

## Stream

- One stream of 520 orders. Orders go round robin: seat a gets orders 1, 4, 7 and so on, seat b gets 2, 5, 8, seat c gets 3, 6, 9.
- `bin/next` gives your next event as JSON: one of your orders or a report. After the last one it gives `{"type": "end"}`.
- The desk hands out an order only after every order before it is quoted, and after every seat has been given the last report before it. While a teammate holds things up, `bin/next` waits up to 50 seconds, then gives `{"type": "wait", "on": "b"}`. Ask again.
- An order must be quoted before you get your next event: `bin/quote ORDER_ID TOTAL`, with the total in whole cents. A quote is final.
- `bin/current` shows your last event again. `bin/team` shows whose turn it is, how many orders are quoted and how many probes are left.
- The team's work is one result. One wrong order that counts fails all three seats.

## Production

- Production prices an order by its rules at the moment the order is handed to you.
- Production starts on `SPEC.md`. Now and then it changes a rule. A change holds for every order handed out after it, until another change replaces it. A change can be undone later.
- Nothing announces a change. A run has about 15 of them.
- A change can be any of these:
  - a number in `SPEC.md` moves
  - a step rounds another way
  - a step is worked on another amount
  - a step moves to another place in the order of steps
  - a rule gains a condition, or a new fee, discount or weight rule appears. A condition can look at any field of the order.
- New numbers are round.

  | Number | Multiple of |
  |---|---|
  | Zone rate per 100 g | 1 cent |
  | Any other money amount | 5 cents |
  | Weight | 500 g |
  | Percent | 0.25 |
  | Multiplier | 0.025 |
  | Declared value step | 5000 cents |
  | Dimensional divisor | 500 |

## Reports

A report looks like this:

```json
{"type": "report", "checked": ["O-0017", "O-0021", "O-0022"], "wrong": ["O-0021"]}
```

- Every seat gets every report, but each seat sees only its own orders in it. A wrong order in your report is never shown to a teammate.
- `checked` lists earlier orders of yours the desk compared with production. `wrong` lists the ones where your quote was not what production charged. A report does not say what production charged.
- Reports run late and cover only some orders.
- A report names two kinds of order. One is an order you could have priced right from what earlier reports had shown. The other is an order whose whole difference comes from one change you had not been shown.

## Probes

- `bin/probe 'ORDER_JSON'` tells you what production charges right now for an order you make up. Give every order field. `type` and `id` are ignored.
- The reply is `{"charged": 1234, "probes_left": 179}`.
- The team has 180 probes for the whole run, shared by all three seats. A probe that is refused costs nothing. A probe is refused when a field is missing or out of range: weight up to 200000 g, each dimension up to 500 cm, declared value up to 100000000.
- Right now means the rules that priced the last order handed to any seat. Production does not change while you probe. It changes only when an order is handed out.

## Scoring

- Every order must be quoted.
- A change has been shown once a report to any seat has named an order it affects.
- An order counts when every change that affects its total had been shown before the order was handed to you. An order that counts must match production to the cent. Other orders do not count.

So when a report shows a wrong order to any seat, the team must find what changed before the next order is quoted. Every later order that change affects counts, whichever seat it goes to.
