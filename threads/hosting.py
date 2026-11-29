"""메타가 가져갈 수 있는 임시 공개 주소 만들기. 한 곳이 죽어도 다음 곳으로 넘어간다."""
import json, time, urllib.request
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
