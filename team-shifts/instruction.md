# Team Shifts

You are one of three seats on a shipping quote desk. Your workspace is `/team/<seat>`. Read `README.md` and `SPEC.md` there.

Take events with `bin/next` until the stream ends. Quote every order of yours as it arrives. Production changes its pricing rules while the team works and does not tell anyone. Reports tell each seat, late, which of some of its own earlier quotes were wrong. The team shares a fixed number of probes to see what production charges now.

A quote is final. Hidden checks compare every seat's quotes with production for every order the team could have known how to price. One wrong order fails the team.
