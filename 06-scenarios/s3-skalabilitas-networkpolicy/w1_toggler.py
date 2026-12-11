import http.client
import json
import os
import ssl
import sys
import tempfile
import time


def now_ms():
    return time.time_ns() // 1_000_000


def main():
    cfg_line = sys.stdin.readline()
    if not cfg_line:
        return 1
    cfg = json.loads(cfg_line)
    host = cfg["host"]
    port = int(cfg.get("port", 6443))
    ns = cfg["ns"]
    pol_name = cfg["policy"]
    token = cfg["token"]
    body_bytes = cfg["policy_body"].encode("utf-8")
    base_path = f"/apis/networking.k8s.io/v1/namespaces/{ns}/networkpolicies"

    ca_fd, ca_path = tempfile.mkstemp(prefix="s1-ca-", suffix=".pem")
    conn = None
    try:
        with os.fdopen(ca_fd, "w") as f:
            f.write(cfg["ca_pem"])
        ctx = ssl.create_default_context(cafile=ca_path)

        def connect():
            c = http.client.HTTPSConnection(host, port, context=ctx, timeout=15)
            c.connect()
            return c

        def request_once(c, method, path, body=None):
            hdrs = {"Authorization": f"Bearer {token}", "Connection": "keep-alive"}
            if body is not None:
                hdrs["Content-Type"] = "application/json"
            c.request(method, path, body=body, headers=hdrs)
            resp = c.getresponse()
            resp.read()
            return resp.status

        conn = connect()
        st_warm = request_once(conn, "GET", f"{base_path}/{pol_name}")
        print(f"READY {st_warm}", flush=True)

        for raw in sys.stdin:
            cmd = raw.strip()
            if not cmd or cmd == "QUIT":
                break
            method = "DELETE" if cmd == "DELETE" else "POST"
            path = f"{base_path}/{pol_name}" if cmd == "DELETE" else base_path
            payload = None if cmd == "DELETE" else body_bytes

            t0b = now_ms()
            try:
                status = request_once(conn, method, path, payload)
            except (http.client.HTTPException, OSError):
                conn.close()
                conn = connect()
                t0b = now_ms()
                status = request_once(conn, method, path, payload)
            t0a = now_ms()
            print(f"{status},{t0b},{t0a}", flush=True)
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
        try:
            os.unlink(ca_path)
        except OSError:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
