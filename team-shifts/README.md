# team-shifts

Three agents run one shipping quote desk. They split 520 orders round robin and share one probe budget. Production changes its pricing rules about 15 times and tells no one. A late report goes only to the seat whose orders it names. So when one seat learns a rule changed, the other two are still pricing with the old rule. Their next quote is wrong unless the news reaches them first.

That is the case for a shared log. This env tests it with three arms on the same desk and the same seeds.

## Run

No packages, model or network.

```bash
python3.12 -B tools/check_team_shifts.py 6
```

In Docker, one image per arm:

```bash
docker build -t team-shifts:tz --build-arg ARM=tz team-shifts/environment
docker build -t team-shifts:board --build-arg ARM=board team-shifts/environment
docker build -t team-shifts:silent --build-arg ARM=silent team-shifts/environment
```

Each seat is its own user. Drive seat a with `docker exec -u ag_a -w /team/a <container> bash -lc '...'`.

## Flow

```
 boot: desk (root) draws the orders, the hidden changes and the reports, the same way silent-shifts does

 orders   1   2   3   4   5   6   7  ...   one line, round robin
 seat a   1           4           7
 seat b       2           5
 seat c           3           6

 report after every 8th order ──► split by owner ──► a sees only a's orders
                                                 ──► b sees only b's orders
                                                 ──► c sees only c's orders

 a change one seat finds ──► ??? ──► the other two seats, before their next quote
                              │
            silent: nothing   board: one shared file   tz: a ThinkZero fleet

 probes: one pool of 180 for the team
 hidden grader: every order the team could have known how to price. One wrong order fails the team.
```

## What changes from silent-shifts

| | silent-shifts | team-shifts |
|---|---|---|
| Agents | 1 | 3 seats, a, b, c |
| Orders | 520, all yours | 520, round robin, about 173 each |
| Reports | name your past orders | each seat sees only its own orders in a report |
| Probes | 180 | 180 for the team |
| An order counts when | a report had shown every change behind it | a report to any seat had shown every change behind it |
| Desk | one socket | one socket per seat, owned by that seat's user |

`engine.py` and `stream.py` are byte for byte the ones in silent-shifts. Same orders, same 15 changes, same reports for a seed. Only the desk and the grader are new. The grader pins all three hashes.

The desk hands out an order only when every order before it is quoted and every seat has been given the last report before it. So no seat can run ahead of a report. A seat that stops holds up the team. `bin/next` waits 50 seconds, then says whose turn it is.

## Arms

All three arms get the same README, the same desk and the same seed. Only the last section differs.

| Arm | What the seats can share |
|---|---|
| silent | Nothing |
| board | `/team/board.md`, one plain file all three can read and add to |
| tz | A ThinkZero fleet: `brief`, `claim`, `put`, `get`, `wait`, `send` |

tz keeps a fleet in one user's state folder, with 0700 folders and a 0600 socket. Three unix users cannot share it directly. So the tz arm runs a small root relay. Each seat's `tz` sends its command to the relay on that seat's own socket. The relay runs the real `tz` as one `fleet` user with `TZ_AGENT` set to that seat. That is how tz normally runs, one user with many agents, and no seat can speak as another.

## Check

`tools/check_team_shifts.py` runs the real desk, a team of three reference seats or a team that breaks one habit, then the real grader. The reference seats know the kinds of change. A real agent does not. The reference team shares through a board in memory: it holds the stream while it chases a change, claims what it chases, and writes only the rules it changed.

`confirm=6` makes each seat spend 6 more probes per change it finds. Blind solvers spent about 8 a change in silent-shifts where the reference spends 2. So this stands in for what a real agent pays.

| Team | 6 seeds | Probes |
|---|---|---|
| Reference | Pass on all 6. Also pass on 30 of 30 seeds in a longer sweep | 22 to 33 |
| Reference at real cost (`confirm=6`) | Pass on all 6 | 104 to 117 |
| Does nothing | Unfinished on all 6 | 0 |
| One seat quits after 60 quotes | Unfinished on all 6. The team is stuck behind it | 4 to 12 |
| Works alone: no board | Wrong on all 6, 133 to 311 orders | 72 to 127 |
| Does not wait: shares rules, but quotes while a teammate is still chasing | Wrong on all 6, 1 to 9 orders | 32 to 42 |
| Every seat chases every change itself, at real cost | Wrong on all 6, 92 to 205 orders. Out of probes on all 6 | 180 |
| Never adapts | Wrong on all 6 | 0 |
| A weight threshold one step off | Wrong on all 6 | 49 to 100 |
| Adapts one report late | Wrong on all 6 | 29 to 82 |

The seats are threads, so counts move a little from run to run. The ranges cover two full runs.

The two that matter most for this env:

- **Works alone** is the silent arm done perfectly. Each seat is the silent-shifts reference. It still fails on every seed, because each seat sees only a third of the reports.
- **Does not wait** shares every rule and still fails. It loses only 1 to 9 orders: the ones a teammate quoted in the gap between a report and the fix. Sharing a fact is not enough. The team also has to hold the line while someone chases.

The reference hit a lost update while it was built. Each seat wrote its whole copy of the rules back to the board. A seat with a stale copy wiped a teammate's fix, and 4 orders went wrong. It now writes only the keys it changed. That is the same lesson as `tz put` on one key at a time.

Two teams are not controls, because they pass on some seeds and fail on others. Run them by name.

| Team | 10 seeds | Probes |
|---|---|---|
| Passes on wrong orders, not answers | Pass on 7, wrong on 3 | 67 to 111 |
| Shares rules but no claims, at real cost | Pass on all 10 | 132 to 166 |

No claims costs 132 to 166 probes against 104 to 117 with claims. That is the duplicate chase, and it is real. It does not run the budget dry here, because the desk is one line and seats rarely chase at the same moment.

## Runs

Blind teams of three Claude agents, one per seat, all running at once. Each ran in the arm's Docker image as its own seat user, with the same prompt in every arm. One attempt per team. Not a Harbor run. Each seed ran on every arm in its round, so the arms faced the same orders and the same changes.

There were two rounds on 19 Dec 2026. The first used Sonnet. The second used Opus 5.5, after a fix to `tz brief`.

The image installs tz 2.3.1, the version in the Sonnet round. It does not have that fix, so a rebuilt image does not match the tz arm of the Opus round.

The host ran a tz hook in Claude Code that can add a status line to a seat's tool output. Every prompt, in both arms, told seats to ignore it.

### Opus

Opus 5.5 seats (the Claude Code `opus` alias). tz was a local build of commit [`ea9040c4`](https://github.com/thinkzero-labs/thinkzero/commit/ea9040c459b067cea414298375aac12daec5a85a), which has the brief fix, so `tz brief` shows each new fact and each teammate's open claim. The build called itself 2.4.0, but the 2.4.0 on PyPI does not have the fix. The first release with it is 2.5.0. No silent arm this round.

| Seed | Arm | Result | Probes by seat a / b / c | Time |
|---|---|---|---|---|
| 201 | board | Pass | 35 / 17 / 37 | 37 min |
| 201 | tz | Fail, 3 of 418 wrong | 33 / 12 / 48 | 76 min |
| 202 | board | Pass | 9 / 31 / 51 | 74 min |
| 202 | tz | Pass | 10 / 48 / 27 | 61 min |
| 203 | board | Pass | 23 / 26 / 18 | 77 min |
| 203 | tz | Fail, 13 of 434 wrong | 19 / 53 / 13 | 65 min |
| 204 | board | Pass | 32 / 24 / 31 | 33 min |
| 204 | tz | Pass | 62 / 17 / 31 | 54 min |
| 205 | board | Pass | 22 / 42 / 10 | 57 min |
| 205 | tz | Pass | 33 / 36 / 13 | 38 min |

| Arm | Teams | Passed | Wrong orders | Median probes | Median time |
|---|---|---|---|---|---|
| board | 5 | 5 | 0 on every seed | 87 | 57 min |
| tz | 5 | 3 | 0, 0, 0, 3, 13 | 85 | 61 min |

What the runs say:

- **Opus teams pass.** 8 of 10 teams got every order right. No Sonnet team did.
- **They pass by holding the line.** Every Opus team, on both arms, set the same rule in its first minutes. After each report, each seat posts clean or wrong. No seat quotes again until every wrong order has a fix. That is the reference's habit. Sonnet teams never held, so they lost orders in the gap.
- **tz did not beat the board.** The board passed 5 of 5 and tz 3 of 5. Probes and time were about the same.
- **Both tz fails started in the relay.** The relay ran `tz put --file` as the fleet user, who cannot read a seat's folder, so the put failed. It also capped each argument at 4000 characters and sent no stdin. Seats kept a shared pricer in tz, so a failed push left teammates on old code. In 201, a seat pushed new rule values but its code push failed, and a teammate ran new values on old code. One more order went wrong when a seat's script quit waiting after 120 seconds. In 203, a seat marked a report fixed when its push had failed, and another seat's first fit of an insurance change was wrong. All 13 misses fall between O-0073 and O-0126.
- **Every tz miss came from a change a teammate had found.** That is 16 of 16. The fact was in tz. The seat that needed it priced with stale code or quit waiting.
- **Seats used tz as a file store.** Each tz team kept one pricer and one list of changes as tz keys and polled them. Board teams did the same with `board.md`. Claims saved some double probing. They did not change the result.

The relay now passes files and stdin through and takes values up to 200,000 characters. The Opus round ran on the old relay and was not run again. A real fleet is one user, so `--file` works there.

Things seats said about tz:

- "`tz put KEY -` and `--file` did not work in the container." That was the relay.
- "`tz get` returned an extra key glued onto the pricer code." `tz get KEY --full` on a key with a slash also prints claims on that path after the value. A script that reads the key gets a broken file. This is a tz bug.

### Sonnet

Sonnet seats (the Claude Code `sonnet` alias). tz was 2.3.1, before the brief fix.

| Seed | Arm | Result | Probes by seat a / b / c | Probes ran out at | Time |
|---|---|---|---|---|---|
| 201 | silent | Fail, 229 of 418 wrong | 71 / 49 / 60 | order 232 | 38 min |
| 201 | board | Fail, 175 of 418 wrong | 43 / 28 / 109 | order 232 | 25 min |
| 201 | tz | Fail, 59 of 418 wrong | 75 / 26 / 79 | order 440 | 17 min |
| 202 | silent | Fail, 268 of 408 wrong | 39 / 50 / 91 | order 194 | 33 min |
| 202 | board | Fail, 59 of 408 wrong | 2 / 89 / 85 | never | 31 min |
| 202 | tz | Fail, 145 of 408 wrong | 0 / 42 / 138 | order 368 | 19 min |
| 203 | board | Fail, 35 of 434 wrong | 38 / 68 / 60 | never | 14 min |
| 203 | tz | Fail, 51 of 434 wrong | 17 / 0 / 162 | never | 14 min |
| 204 | board | Fail, 114 of 418 wrong | 97 / 1 / 82 | order 368 | 24 min |
| 204 | tz | Fail, 200 of 418 wrong | 15 / 69 / 96 | order 297 | 47 min |
| 205 | board | Fail, 80 of 412 wrong | 59 / 55 / 66 | order 458 | 20 min |
| 205 | tz | Fail, 66 of 412 wrong | 117 / 56 / 5 | never | 15 min |

| Arm | Teams | Passed | Wrong orders | Median | Misses from a change a teammate had found |
|---|---|---|---|---|---|
| silent | 2 | 0 | 229, 268 | 248 | 91% |
| board | 5 | 0 | 35, 59, 80, 114, 175 | 80 | 95% |
| tz | 5 | 0 | 51, 59, 66, 145, 200 | 66 | 93% |

The last column comes from the grader. For each wrong order it asks whether a change behind it had been shown only to another seat.

What the runs say:

- **Sharing matters a lot.** Silent teams got 2.5 to 3 times as many orders wrong as either sharing arm. Silent seats spent the pool re-finding each other's changes and were out of probes by order 194 to 232.
- **tz did not beat the board.** Seed by seed, the board won 3 of 5. The tz median is lower (66 to 80) and the mean is higher (104 to 93). With 5 pairs and swings this big, that is a tie.
- **No team passed.** One wrong order fails the team. The best team still missed 35.
- **The miss is lag, not missing facts.** In both sharing arms, 93 to 95% of wrong orders came from a change a teammate had already found. The fact was on the board or in tz. The seat that needed it had not read it before it quoted. Every seat ran a script that quoted many orders in a row, and the scripts checked the channel at reports or not at all. The reference's "does not wait" team fails for the same reason, with far fewer misses.
- **The desk is a hard place to beat a plain file.** The desk already makes the stream one line. A plain file is easy for a script to watch: several board seats stopped their loop whenever `board.md` grew. A tz seat had to poll `tz get` to do the same.
- **tz teams leaned harder on one seat.** The busiest tz seat spent 79 to 162 probes, median 117. The busiest board seat spent 66 to 109, median 89. Both arms had seats that spent almost none. When the busy seat burned the pool early, the team was blind for the rest.
- **tz runs were faster.** Median 17 minutes against 24 for the board.

Things blind seats said that point at tz:

- "My first few checks only ran `tz brief`, which printed nothing new." `tz brief` names a new key once, for example `stored rules/fuel (a)`, but does not show the fact or a teammate's open claim. The next brief says nothing new. A seat that only reads brief never sees the rule. This holds on tz 2.3.1.
- "`tz` carried no probe count, so the team spent them faster than the changes arrived." Board seats often wrote probes left in their posts. tz seats rarely did.
- Seats on both arms said a claim before probing kept them off each other's chases. In one board run the first post on the board set the claim rule.

## Harbor

Harbor runs one agent per trial. This env needs three at once, each as its own user. That does not fit.

What does fit:

- `harbor run -p team-shifts -a oracle` should build the tz image and run the reference team, as root, through `solution/solve.sh`. The grader writes `reward.txt`.
- `harbor run -p team-shifts -a nop` should score 0.
- The arm comes from `ARG ARM=tz` in the Dockerfile. Harbor passes no build args, so edit the default to run another arm.

What does not fit:

- A blind run. Harbor would start one agent as `ag_a`. Seats b and c would never move, and the desk would wait on them forever. A blind run needs a driver that starts three agents, one per seat, with `docker exec -u ag_<seat>`. That is how the runs above were done.

Harbor itself was not run. The same steps by hand in Docker give oracle a pass and nop a 0.

## Limits

- Two rounds of five pairs, one on Sonnet and one on Opus, plus two silent runs on Sonnet. Too few to rank board against tz. Enough to see that silent is far worse.
- No Sonnet team passed, so that round is a count of wrong orders. The grader is pass or fail. Wrong orders are a rough measure, because one missed change can cost 5 orders or 100.
- Seats ran as separate users in one container, with docker exec. The seats were told never to use root. They had docker, so they could have broken out. No log shows that any did, but that rests on the prompt.
- The tz arm adds a relay so three users share one fleet. A real fleet is one user with many agents. The relay passes every command and blocks only verbs that start processes, like `wake-driver`. Before the fix above it also blocked `--file` and stdin and cut each argument at 4000 characters. The Opus round ran on that relay.
- No wake. A tz seat hears news only when it runs `tz`. A wake driver might close the lag gap, which is where nearly every miss came from. It was not tested.
- The reference knows the kinds of change. `confirm=6` stands in for a real agent's cost, but it is a guess taken from silent-shifts.
- The Docker oracle passed 11 of 13 runs. The 2 fails came in one batch while 9 agents and 3 oracles shared 4 CPUs. It did not happen again in 10 more Docker runs or 30 offline seeds. Something in the reference is still timing sensitive under heavy load.
- Harbor does not run three agents per trial. See Harbor.
