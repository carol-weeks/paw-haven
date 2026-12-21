#!/usr/bin/env python3
"""A silent stand-in for speech-dispatcher, for tests only.

It answers the speech-dispatcher protocol (SSIP) on a Unix socket so the
game's speech library is happy, writes what it was asked to say into a log
file, and never makes a sound. This way a test never starts a real
speech-dispatcher that could talk over the screen reader.

Run: python3 fake_speechd.py SOCKET_PATH LOG_FILE
"""

import os
import socket
import sys
import threading

SOCK, LOG = sys.argv[1], sys.argv[2]


def reply(conn, text):
    conn.sendall((text + "\r\n").encode())


def serve(conn):
    buf = b""
    receiving = False
    msg_id = 0
    with conn, open(LOG, "a") as log:
        while True:
            data = conn.recv(4096)
            if not data:
                return
            buf += data
            while b"\r\n" in buf:
                line, buf = buf.split(b"\r\n", 1)
                text = line.decode(errors="replace")
                if receiving:
                    if text == ".":
                        receiving = False
                        msg_id += 1
                        reply(conn, f"225-{msg_id}")
                        reply(conn, "225 OK MESSAGE QUEUED")
                    else:
                        log.write("SPEECHD: " + text + "\n")
                        log.flush()
                    continue
                cmd = text.split(" ", 1)[0].upper()
                if cmd == "SPEAK":
                    receiving = True
                    reply(conn, "230 OK RECEIVING DATA")
                elif cmd == "QUIT":
                    reply(conn, "231 HAPPY HACKING")
                    return
                elif cmd == "HISTORY" and "GET CLIENT_ID" in text.upper():
                    reply(conn, "245-1")
                    reply(conn, "245 OK CLIENT ID SENT")
                else:
                    reply(conn, "200 OK")


def main():
    if os.path.exists(SOCK):
        os.unlink(SOCK)
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.bind(SOCK)
    s.listen(8)
    while True:
        conn, _ = s.accept()
        threading.Thread(target=serve, args=(conn,), daemon=True).start()


if __name__ == "__main__":
    main()
