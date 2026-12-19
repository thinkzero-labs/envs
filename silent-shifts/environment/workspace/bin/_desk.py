"""Send one line to the desk and print the reply."""
import os
import socket
import sys
import time


def main(cmd, n_args, usage, spaces=False):
    args = sys.argv[1:]
    if len(args) != n_args or any(not a.strip() or (" " in a and not spaces) for a in args):
        sys.exit("usage: " + usage)
    path = os.environ.get("SS_SOCK", "/run/ss/sock")
    for _ in range(100):
        try:
            s = socket.socket(socket.AF_UNIX)
            s.connect(path)
            break
        except OSError:
            time.sleep(0.1)
    else:
        sys.exit("the desk is not reachable")
    s.sendall((" ".join([cmd, *(" ".join(a.split()) for a in args)]) + "\n").encode())
    data = b""
    while chunk := s.recv(4096):
        data += chunk
    sys.stdout.write(data.decode())
    sys.exit(1 if data.startswith(b"no:") else 0)
