"""메타가 가져갈 수 있는 임시 공개 주소 만들기. 한 곳이 죽어도 다음 곳으로 넘어간다."""
import json, subprocess, shutil, time, urllib.parse, urllib.request
from pathlib import Path


def _post(url, fields, fname, data, mime, boundary_tag, field_name="fileToUpload", timeout=120):
    b = "----run42195" + boundary_tag + str(int(time.time() * 1000))
    parts = [f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields]
    parts.append((f'--{b}\r\nContent-Disposition: form-data; name="{field_name}"; filename="{fname}"\r\nContent-Type: {mime}\r\n\r\n').encode() + data + b"\r\n")
    parts.append(f"--{b}--\r\n".encode())
    req = urllib.request.Request(url, data=b"".join(parts), method="POST",
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}", "User-Agent": "Mozilla/5.0 run42195"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode().strip()


def upload(path, mime):
    p = Path(path); data = p.read_bytes(); name = p.name
    def litter():
        return _post("https://litterbox.catbox.moe/resources/internals/api.php", [("reqtype", "fileupload"), ("time", "1h")], name, data, mime, "l")
    def catbox():
        return _post("https://catbox.moe/user/api.php", [("reqtype", "fileupload")], name, data, mime, "c")
    def uguu():
        j = json.loads(_post("https://uguu.se/upload", [], name, data, mime, "u", field_name="files[]"))
        return j["files"][0]["url"]
    def tmpfiles():
        j = json.loads(_post("https://tmpfiles.org/api/v1/upload", [], name, data, mime, "t", field_name="file"))
        return j["data"]["url"].replace("tmpfiles.org/", "tmpfiles.org/dl/", 1).replace("http://", "https://")
    for label, fn in (("litterbox", litter), ("catbox", catbox), ("uguu", uguu), ("tmpfiles", tmpfiles)):
        for k in range(2):
            try:
                u = fn()
                if u.startswith("https://"):
                    print(f"  (호스팅: {label})")
                    return u
            except Exception as e:
                print(f"  ({label} 실패: {str(e)[:70]})")
            time.sleep(3)
    raise RuntimeError("임시 호스팅 전부 실패")


def repo_cdn(path, mime, name=None):
    """파일을 (공개) 저장소에 커밋·푸시한 뒤 jsDelivr 주소로 돌려준다. 임시 호스팅 사이트가 막혀도 된다. 실패면 None."""
    try:
        root = Path(__file__).resolve().parent.parent
        dst = root / "threads" / "_host" / (name or Path(path).name)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dst)
        g = lambda *a: subprocess.run(["git", "-C", str(root), *a], capture_output=True, text=True)
        g("config", "user.name", "wp-autopost-bot"); g("config", "user.email", "actions@users.noreply.github.com")
        g("add", "-f", str(dst.relative_to(root)))
        g("commit", "-m", f"카드 임시 파일 {dst.name}")
        for _ in range(5):
            g("pull", "--rebase", "-q")
            if g("push", "-q").returncode == 0:
                break
            time.sleep(4)
        else:
            raise RuntimeError("push 실패")
        sha = g("rev-parse", "HEAD").stdout.strip()
        u = f"https://cdn.jsdelivr.net/gh/Kim-beomjun-0112/wp-autopost@{sha}/threads/_host/{urllib.parse.quote(dst.name)}"
        for _ in range(6):
            try:
                with urllib.request.urlopen(urllib.request.Request(u, method="HEAD"), timeout=60) as r:
                    ct = r.headers.get("Content-Type", ""); n = int(r.headers.get("Content-Length") or 0)
                if ct.startswith(mime) and n == dst.stat().st_size:
                    print("  (호스팅: jsdelivr)"); return u
                print(f"  (jsdelivr 확인 불일치: {ct} {n})")
            except Exception as e:
                print(f"  (jsdelivr 실패: {str(e)[:70]})")
            time.sleep(5)
    except Exception as e:
        print(f"  (저장소 호스팅 실패: {str(e)[:70]})")
    return None
