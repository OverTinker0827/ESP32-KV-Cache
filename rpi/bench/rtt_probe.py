"""Round-trip probe: N sequential PINGs over one TCP connection (TCP_NODELAY), prints p50/p99 in us.
Used to tell where Ethernet latency comes from (native Windows vs WSL2).  usage: rtt_probe.py host port [n]"""
import socket
import sys
import time

host, port = sys.argv[1], int(sys.argv[2])
n = int(sys.argv[3]) if len(sys.argv) > 3 else 2000
s = socket.create_connection((host, port))
s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
t = []
for _ in range(n):
    t0 = time.perf_counter()
    s.sendall(b"*1\r\n$4\r\nPING\r\n")
    buf = b""
    while not buf.endswith(b"\r\n"):
        buf += s.recv(64)
    t.append((time.perf_counter() - t0) * 1e6)
t.sort()
print("n=%d p50=%.0f us p90=%.0f us p99=%.0f us min=%.0f us" % (n, t[n // 2], t[n * 9 // 10], t[n * 99 // 100], t[0]))
