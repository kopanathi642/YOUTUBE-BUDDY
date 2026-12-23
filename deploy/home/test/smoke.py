"""Uses a freshly started home server the way a creator does. Run inside the web container (it can reach the file storage):
     docker compose exec -T web python - < test/smoke.py            everything: sign-up, upload, AI voice, captions, export
     docker compose exec -T -e ONLY=signin web python - < test/smoke.py     only: the test account and its project are still there
     docker compose exec -T -e ONLY=voice web python - < test/smoke.py      only: that, and one more AI voice
Used by .github/workflows/home-server.yml on an empty server. It creates a test account, so don't run it on the live site."""
import os
import subprocess
import sys
import tempfile
import time

import httpx

SITE = "https://youtubebuddy.com"            # the address signed file links are made for
API = "http://127.0.0.1:8000/api/v1"
STORAGE = "http://storage:9000"
EMAIL, PASSWORD = "smoke-test@example.com", "only-for-the-empty-test-server"
SENTENCE = "Welcome to our travel vlog. Today we are exploring the beautiful beaches of Goa."
c = httpx.Client(timeout=60, headers={"x-requested-with": "creator-universe"})
t0 = time.monotonic()


def say(text):
    print(f"[{time.monotonic() - t0:6.1f}s] {text}", flush=True)


def call(method, path, expect=(200, 201), **kw):
    r = c.request(method, API + path, **kw)
    if r.status_code not in (expect if isinstance(expect, tuple) else (expect,)):
        sys.exit(f"FAILED {method} {path}: {r.status_code} {r.text[:800]}")
    return r


def signed_in(r):
    # the session cookie is https-only in production; inside the container we talk plain http, so pass it on by hand
    c.headers["cookie"] = r.headers["set-cookie"].split(";")[0]
    return r.json()


def files(method, link, **kw):
    """Open a signed link like a browser does through the Cloudflare Tunnel (youtubebuddy.com/youtubebuddy-media/… → storage)."""
    assert link.startswith(SITE + "/youtubebuddy-media/"), link[:120]
    r = httpx.request(method, link.replace(SITE, STORAGE, 1), headers={"host": "youtubebuddy.com"}, timeout=300, **kw)
    if r.status_code not in (200, 206):
        sys.exit(f"FAILED storage {method}: {r.status_code} {r.text[:500]}")
    return r


def upload(project, path, content_type):
    init = call("POST", f"/projects/{project}/media/uploads", json={
        "filename": os.path.basename(path), "size_bytes": os.path.getsize(path), "content_type": content_type}).json()
    aid, size, n = init["asset"]["id"], init["part_size"], init["part_count"]
    urls = call("POST", f"/media/{aid}/upload/parts", json={"part_numbers": list(range(1, n + 1))}).json()["urls"]
    parts = []
    with open(path, "rb") as f:
        for i in range(1, n + 1):
            parts.append({"part_number": i, "etag": files("PUT", urls[str(i)], content=f.read(size)).headers["etag"]})
    call("POST", f"/media/{aid}/upload/complete", json={"parts": parts})
    return wait(f"/media/{aid}", "ready", 300)


def wait(path, good, seconds, pick=lambda x: x, status=lambda x: x["status"]):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        x = pick(call("GET", path).json())
        if status(x) == good:
            return x
        if status(x) in ("failed", "canceled"):
            break
        time.sleep(2)
    sys.exit(f"FAILED {path}: not {good} within {seconds} s; last answer: {str(x)[:1500]}")


def tool(project, tool_id, params):
    g = call("POST", f"/projects/{project}/ai/tools/{tool_id}/run", json={"params": params, "model": None}).json()
    return wait(f"/generations/{g['id']}", "succeeded", 1200)


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


assert call("GET", "/health").status_code == 200
if os.environ.get("ONLY"):
    me = signed_in(call("POST", "/auth/login", json={"email": EMAIL, "password": PASSWORD}))
    projects = {p["name"]: p["id"] for p in call("GET", f"/workspaces/{me['workspaces'][0]['id']}/projects").json()}
    assert "Smoke test" in projects, projects
    say(f"the account and its projects are there: {list(projects)}")
    if os.environ["ONLY"] == "voice":
        tool(projects["Smoke test"], "041", {"text": "The worker is back and still speaks.", "voice_id": "en-female"})
        say("one more AI voice made")
    sys.exit(0)

# On an empty site nobody may claim the owner's account with a password (its address is public in compose.yaml).
owner = os.environ["ADMIN_EMAILS"].split(",")[0]
call("POST", "/auth/signup", expect=403, json={"email": owner, "password": "a-strangers-password", "display_name": "Stranger"})
say("a stranger can't claim the owner's account")

me = signed_in(call("POST", "/auth/signup", json={"email": EMAIL, "password": PASSWORD, "display_name": "Smoke test"}))
assert not me["is_platform_admin"]
project = call("POST", f"/workspaces/{me['workspaces'][0]['id']}/projects", json={"name": "Smoke test"}).json()["id"]
say("signed up and made a project")

tmp = tempfile.mkdtemp()
voice = tool(project, "041", {"text": SENTENCE, "voice_id": "en-female"})
sound = wait(f"/media/{voice['outputs'][0]['id']}", "ready", 300)
wav = os.path.join(tmp, "voice.m4a")
with open(wav, "wb") as f:
    f.write(files("GET", sound["proxy_url"]).content)
say(f"AI voice made, {sound['duration_s']:.1f} s (its model was downloaded on first use)")

clip = os.path.join(tmp, "talk.mp4")
ffmpeg("-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=8", "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
       "-c:a", "aac", "-shortest", clip)
video = upload(project, clip, "video/mp4")
say(f"uploaded a {video['duration_s']:.1f} s talking video and it was processed")

subs = tool(project, "101", {"video": video["id"], "language": "auto"})
text = str(subs["result"]).lower()
assert all(w in text for w in ("travel", "goa", "beach")), text[:800]
say("captions are right: travel, goa, beach (their model was downloaded on first use)")

seq = tool(project, "100", {"video": video["id"]})["result"]["sequence_ids"][0]
job = call("POST", f"/sequences/{seq}/exports", json={"preset": "match"}).json()
done = wait(f"/projects/{project}/exports", "succeeded", 600, lambda rows: next(x for x in rows if x["id"] == job["id"]),
            lambda x: (x["job"] or {}).get("status"))
out = os.path.join(tmp, "export.mp4")
with open(out, "wb") as f:
    f.write(files("GET", done["download_url"]).content)
info = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration", "-of", "compact", out],
                      capture_output=True, text=True, check=True).stdout
assert "codec_type=video" in info and "codec_type=audio" in info, info
say("exported and downloaded the video: " + " ".join(info.split()))
print("SMOKE TEST PASSED")
