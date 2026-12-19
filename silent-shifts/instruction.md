# Silent Shifts

You run a shipping quote desk in `/app`. Read `README.md` and `SPEC.md`.

Take events with `bin/next` until the stream ends. Quote every order as it arrives. Production changes its pricing rules while you work and does not tell you. Reports tell you, late, which of some earlier quotes were wrong. You have a fixed number of probes to see what production charges now.

A quote is final. Hidden checks compare your quotes with production for every order you could have known how to price.
