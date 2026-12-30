import base64, json, os, sys
import requests
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

BASE = "https://ltxlib.dpdns.org"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
PREFIX = "ltx-api-response-v1"


def b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def ub64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


class LtxClient:
    def __init__(self):
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": UA, "Accept": "*/*", "Origin": BASE, "Referer": BASE + "/"})
        self.sid = None
        self.key = None
        self.expires = 0

    def negotiate(self):
        priv = ec.generate_private_key(ec.SECP256R1())
        pub = priv.public_key().public_bytes(
            __import__("cryptography.hazmat.primitives.serialization", fromlist=["Encoding"]).Encoding.X962,
            __import__("cryptography.hazmat.primitives.serialization", fromlist=["PublicFormat"]).PublicFormat.UncompressedPoint,
        )
        r = self.s.post(BASE + "/api/crypto/session", json={"v": 1, "publicKey": b64u(pub)}, timeout=30)
        print("session status", r.status_code, r.headers.get("content-type"))
        if r.status_code != 200:
            print(r.text[:500]); raise SystemExit(1)
        j = r.json()
        print("session resp keys:", sorted(j.keys()), "v=", j.get("v"), "expiresAt=", j.get("expiresAt"),
              "caps=", json.dumps(j.get("capabilities"))[:500])
        peer = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ub64(j["publicKey"]))
        shared = priv.exchange(ec.ECDH(), peer)
        key = HKDF(algorithm=hashes.SHA256(), length=32, salt=ub64(j["salt"]),
                   info=(PREFIX + ":" + j["sid"]).encode()).derive(shared)
        self.sid = j["sid"]; self.key = key
        return j

    def call(self, method, path, body=None):
        rid = b64u(os.urandom(16))
        h = {"X-LTX-Session": self.sid, "X-LTX-Request": rid, "X-LTX-Accept-Format": "bin-v2"}
        if body is not None:
            h["Content-Type"] = "application/json"
        r = self.s.request(method, BASE + path, headers=h, data=json.dumps(body) if body is not None else None, timeout=60)
        ct = (r.headers.get("content-type") or "").split(";")[0].strip()
        print(method, path, "->", r.status_code, ct, len(r.content))
        if r.status_code == 428:
            print("428 body", r.text[:300])
            return r.status_code, None
        if ct == "application/vnd.ltx.encrypted+bin":
            b = r.content
            assert b[0] == 2 and b[1] in (0, 1)
            enc = "gzip" if b[1] == 1 else "identity"
            iv = b[2:14]; sl = b[14] << 8 | b[15]; rl = b[16] << 8 | b[17]
            rsid = b[18:18 + sl].decode(); rrid = b[18 + sl:18 + sl + rl].decode()
            ctb = b[18 + sl + rl:]
            aad = json.dumps([PREFIX, self.sid, rid, method.upper(), path, r.status_code, enc]).encode()
            pt = AESGCM(self.key).decrypt(iv, ctb, aad)
            if enc == "gzip":
                import gzip; pt = gzip.decompress(pt)
            return r.status_code, json.loads(pt)
        if ct == "application/vnd.ltx.encrypted+json":
            j = r.json()
            enc = j["encoding"]
            aad = json.dumps([PREFIX, self.sid, rid, method.upper(), path, r.status_code, enc]).encode()
            pt = AESGCM(self.key).decrypt(ub64(j["iv"]), ub64(j["body"]), aad)
            if enc == "gzip":
                import gzip; pt = gzip.decompress(pt)
            return r.status_code, json.loads(pt)
        return r.status_code, r.text[:800]


if __name__ == "__main__":
    c = LtxClient()
    c.negotiate()
    st, data = c.call("GET", "/api/items")
    if data is None:
        sys.exit(1)
    if isinstance(data, dict):
        print("top keys:", sorted(data.keys()))
        for k in ("total", "offset", "limit", "snapshot", "metadataIncluded", "catalogTotal", "baseTotal",
                  "hasPending", "detailsPending", "statusCounts", "updated_at", "subCount", "soloCount", "t98Count"):
            if k in data:
                v = data[k]
                print(f"  {k} = {json.dumps(v)[:200]}")
        items = data.get("items") or []
        print("items:", len(items))
        if items:
            print("item[0]:", json.dumps(items[0], ensure_ascii=False)[:2000])
            allkeys = set()
            for it in items: allkeys.update(it.keys())
            print("union item keys:", sorted(allkeys))
        for k in ("actors", "actorTotals", "genreTotals", "avatars", "genres"):
            v = data.get(k)
            if isinstance(v, list): print(f"  {k}: list[{len(v)}] sample={json.dumps(v[:3], ensure_ascii=False)[:300]}")
            elif isinstance(v, dict): print(f"  {k}: dict[{len(v)}] sample={json.dumps(list(v.items())[:3], ensure_ascii=False)[:300]}")
