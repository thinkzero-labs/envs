
## Your team

The three seats share a ThinkZero fleet, `shifts`. Your seat is `{SEAT}`, and `tz` always speaks as your seat. Run `tz` from anywhere. Nothing else passes between seats. Work in `/team/{SEAT}`. No other seat can read it.

| Command | What it does |
|---|---|
| `tz brief` | What changed, your mail, what others claimed |
| `tz claim <name> "intent"` | Take a piece of work so others see you have it. A second claim on the same name exits 3 and names the holder |
| `tz put <key> "fact"` | Store a fact under a key, like `rules/fuel` |
| `tz get <key>` | Read what is stored under a key, or under a prefix like `rules/` |
| `tz wait <key>` | Block until a key changes |
| `tz send <seat> "text"` | Message one seat. `tz recv` reads your messages |
| `tz done "what changed"` | Release your claims |

`tz <verb> -h` shows more.
