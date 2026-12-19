#!/usr/bin/env python3
"""Reference team for team-shifts: three seats, one thread each, and a shared board in memory.

Each seat keeps a copy of production's rules and quotes its own orders with it. The board is what a fleet gives:
  holds   a seat that sees a wrong order it cannot explain claims it at once, before it asks for anything else
  rules   the rules as the team knows them. A seat that finds a change writes the keys it changed and drops its hold
  reports which seats have read each report
Before a quote a seat waits until every seat has read the latest report and no hold is open, then takes the rules.

The keyword flags build teams that must fail. tools/check_team_shifts.py uses them.
  share=False    no board at all: each seat works alone
  claims=False   a board for rules, but no claims: every seat chases what it sees, even if a teammate already is
  hold=False     rules are shared, but nobody waits for a teammate who is still working on a change
  answers=False  the board passes on wrong orders, not what was found: every seat chases every change itself
  quits=N        seat a stops after N quotes; the rest of the team is stuck behind it
  confirm=N      after each change is found, spend N more probes checking it. Blind solvers spent about 8 a change
                 where this solver needs 2, so confirm=6 stands in for a real agent's cost
"""
import json
import os
import pathlib
import sys
import threading
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import engine  # noqa: E402
import seat as seatlib  # noqa: E402

SEATS = "abc"


class Board:
    def __init__(self):
        self.lock = threading.Condition()
        self.rules = dict(engine.V1)
        self.version = 0
        self.holds = {}     # order id -> seat
        self.read = {s: 0 for s in SEATS}  # reports each seat has read
        self.flagged = []   # (order id, order, quote) for answers=False


class Seat(seatlib.Run):
    def __init__(self, name, sock, board, share=True, claims=True, hold=True, answers=True, confirm=0, **flags):
        super().__init__(sock=sock, **flags)
        self.name, self.board = name, board
        self.share, self.claims, self.hold, self.answers, self.confirm = share, claims, hold, answers, confirm
        self.version, self.n_reports, self.n_flagged = 0, 0, 0
        self.base = dict(self.h)

    def diagnose(self, data):
        super().diagnose(data)
        for _ in range(self.confirm):
            if self.probe(engine.make_order(self.rng, self.today), "confirm") is None:
                break

    def relay(self):
        """answers=False: chase every wrong order the board has passed on that the rules here do not explain."""
        b = self.board
        while True:
            with b.lock:
                if self.n_flagged >= len(b.flagged):
                    return
                oid, o, q = b.flagged[self.n_flagged]
                self.n_flagged += 1
            if self.price(o) != q:
                continue
            t = self.probe(o, "look")
            if t is not None and t != self.price(o):
                self.diagnose([(o, t)])

    def sync(self):
        """Take the team's rules if they moved."""
        b = self.board
        if self.share and b.version != self.version:
            self.h, self.version, self.base = dict(b.rules), b.version, dict(b.rules)

    def publish(self):
        """Write only the rules this seat changed. Writing the whole copy back would undo a teammate's find."""
        b = self.board
        with b.lock:
            diff = {k: v for k, v in self.h.items() if self.base.get(k) != v}
            if diff:
                b.rules.update(diff)
                b.version += 1
            self.h, self.version, self.base = dict(b.rules), b.version, dict(b.rules)
            b.lock.notify_all()

    def report(self, e):
        b = self.board
        self.n_reports += 1
        with b.lock:
            if self.share and self.claims and self.answers:  # a teammate is on a change: let it finish, then chase only what is left
                b.lock.wait_for(lambda: not b.holds)
            self.sync()
            mine = [i for i in e["wrong"] if i in self.orders and self.price(self.orders[i]) == self.quotes[i]]
            if self.share and self.hold:
                for oid in mine:
                    b.holds[oid] = self.name
            if self.share and not self.answers:
                b.flagged += [(oid, self.orders[oid], self.quotes[oid]) for oid in mine]
            b.read[self.name] = self.n_reports
            b.lock.notify_all()
        if self.share and not self.answers:
            self.relay()
        else:
            super().report(e)
            if self.share:
                self.publish()
        with b.lock:
            for oid in [k for k, v in b.holds.items() if v == self.name]:
                del b.holds[oid]
            b.lock.notify_all()

    def before_quote(self):
        b = self.board
        if not self.share:
            return
        with b.lock:
            if self.hold:
                b.lock.wait_for(lambda: all(r >= self.n_reports for r in b.read.values()) and not b.holds)
            if self.answers:
                self.sync()
        if not self.answers:
            self.relay()

    def go(self):
        try:
            self.work()
        finally:  # a seat that stops holds nobody up on the board
            with self.board.lock:
                self.board.read[self.name] = 10 ** 9
                for oid in [k for k, v in self.board.holds.items() if v == self.name]:
                    del self.board.holds[oid]
                self.board.lock.notify_all()

    def work(self):
        n, stuck = 0, None
        while True:
            reply = seatlib.desk("next", self.sock)
            e = json.loads(reply)
            if e["type"] == "wait":
                stuck = stuck or time.time()
                if time.time() - stuck > 20:
                    return  # a teammate has stopped
                time.sleep(0.01)
                continue
            stuck = None
            if e["type"] == "end":
                return
            if e["type"] == "report":
                self.report(e)
                continue
            oid = e["id"]
            self.orders[oid], self.today = e, e["date"]
            self.before_quote()
            self.quotes[oid] = self.price(e)
            reply = seatlib.desk("quote %s %d" % (oid, self.quotes[oid]), self.sock)
            assert reply.startswith("ok"), reply
            n += 1
            if self.flags["stops_early"] and n >= self.flags["stops_early"]:
                return


def main(socks=None, quits=None, **flags):
    socks = socks or os.environ.get("TS_SOCKS", "/run/ts")
    board = Board()
    seats = [Seat(s, os.path.join(socks, s + ".sock"), board, **dict(flags, stops_early=quits if s == "a" else None))
             for s in SEATS]
    threads = [threading.Thread(target=s.go) for s in seats]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    print("probes used: %s" % {s.name: dict(s.used) for s in seats}, file=sys.stderr)
    return seats


if __name__ == "__main__":
    main()
