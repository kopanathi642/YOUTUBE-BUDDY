"""Stand-in for docker.exe, so SETUP-NEW-SERVER.ps1 can be rehearsed on a Windows machine that can't run Linux containers
(GitHub's). Used only by test-setup.ps1. It writes every command to %FAKE_DIR%/docker-log.txt and answers like Docker would;
checking the compose files is passed on to the real Docker Compose."""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time
import uuid

FAKE = pathlib.Path(os.environ["FAKE_DIR"])
args = sys.argv[1:]
line = " ".join(args)
with open(FAKE / "docker-log.txt", "a") as f:
    f.write(line + "\n")


def count(name):
    """How many times this has happened before."""
    p = FAKE / f"{name}.count"
    n = int(p.read_text()) if p.exists() else 0
    p.write_text(str(n + 1))
    return n


def fail(text):
    print(text, file=sys.stderr)
    sys.exit(1)


SERVER = """
import http.server, sys
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200 if self.path == '/api/v1/health' else 404); self.end_headers(); self.wfile.write(b'{}')
    def log_message(self, *a): pass
http.server.ThreadingHTTPServer(('127.0.0.1', int(sys.argv[1])), H).serve_forever()
"""

if line == "ps":
    if count("ps") < int(os.environ.get("FAKE_STARTUP", "0")):
        fail("error during connect: the docker engine is still starting")
elif line == "compose config -q":
    sys.exit(subprocess.run([os.environ["FAKE_REAL_DOCKER"], *args]).returncode)
elif line.startswith("volume inspect"):
    if not (FAKE / "pgdata").exists():
        fail("Error response from daemon: no such volume")
elif line == "compose run --rm -T setup":
    sys.exit(subprocess.run([sys.executable, "make_env.py", ".env"]).returncode)
elif line.startswith("compose run --rm --no-deps -T tunnel tunnel "):
    cmd, cf = args[7:], pathlib.Path("cloudflared")
    if cmd == ["login"]:
        # the same text, on the same output, as the real cloudflared 2025.4.2 (checked by the Linux job)
        print("Please open the following URL and log in with your Cloudflare account:\n\n"
              "https://dash.cloudflare.com/argotunnel?aud=&callback=https%3A%2F%2Flogin.cloudflareaccess.org%2Ftest\n\n"
              "Leave cloudflared running to download the cert automatically.", file=sys.stderr, flush=True)
        time.sleep(6)          # somebody signs in
        (cf / "cert.pem").write_text("test certificate")
        print("You have successfully logged in.", file=sys.stderr)
    elif cmd[0] == "delete":
        fail("Error deleting tunnel: there should only be 1 non-deleted Tunnel named youtubebuddy")
    elif cmd[:3] == ["create", "--credentials-file", "/root/.cloudflared/tunnel.json"] and (cf / "cert.pem").exists():
        (cf / "tunnel.json").write_text(json.dumps({"AccountTag": "a", "TunnelSecret": "s", "TunnelID": str(uuid.uuid4()), "Endpoint": ""}))
    elif cmd[:3] == ["route", "dns", "-f"] and (cf / "cert.pem").exists():
        assert cmd[3] == json.loads((cf / "tunnel.json").read_text())["TunnelID"]
    else:
        fail(f"cloudflared would refuse: {cmd}")
elif line == "compose build web":
    if count("build") == 0:
        fail("failed to solve: temporary failure (the first build fails on purpose)")
elif line == "compose up -d":
    (FAKE / "pgdata").touch()
    subprocess.Popen([sys.executable, "-c", SERVER, os.environ["FAKE_PORT"]], creationflags=0x00000008 | 0x00000200,   # detached
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
elif args[0] == "cp":
    (FAKE / "copy").write_bytes(b"x" * int(os.environ.get("FAKE_DUMP", "5000")))
    shutil.copy(FAKE / "copy", args[2])
elif args[0] == "exec" or line.startswith(("compose pull db storage tunnel", "image prune -f --filter label=")):
    pass
else:
    fail(f"fake-docker doesn't know: {line}")
