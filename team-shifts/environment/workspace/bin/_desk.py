"""Send one line to the desk and print the reply. Your seat comes from your user name, ag_a, ag_b or ag_c."""
import json
import os
import pwd
import socket
import sys
import time


def seat():
    name = os.environ.get("TS_SEAT") or pwd.getpwuid(os.getuid()).pw_name.removeprefix("ag_")
    if name not in ("a", "b", "c"):
        sys.exit("you are not at a seat (user ag_a, ag_b or ag_c)")
    return name


def ask(line):
    path = os.path.join(os.environ.get("TS_SOCKS", "/run/ts"), seat() + ".sock")
    for _ in range(100):
        try:
            s = socket.socket(socket.AF_UNIX)
            s.connect(path)
            break
        except OSError:
            time.sleep(0.1)
    else:
        sys.exit("the desk is not reachable")
    s.sendall((line + "\n").encode())
    data = b""
    while chunk := s.recv(4096):
        data += chunk
    return data.decode()


def main(cmd, n_args, usage, spaces=False):
    args = sys.argv[1:]
    if len(args) != n_args or any(not a.strip() or (" " in a and not spaces) for a in args):
        sys.exit("usage: " + usage)
    line = " ".join([cmd, *(" ".join(a.split()) for a in args)])
    reply = ask(line)
    if cmd == "next":  # while a teammate owes a quote, wait here for up to TS_WAIT seconds
        end = time.time() + float(os.environ.get("TS_WAIT", "50"))
        while reply.startswith('{"type": "wait"') and time.time() < end:
            time.sleep(0.2)
            reply = ask(line)
    sys.stdout.write(reply)
    sys.exit(1 if reply.startswith("no:") else 0)
