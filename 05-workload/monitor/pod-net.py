import os
import re
import sys
import time

UID = re.compile(r"pod([0-9a-f]{8}[-_][0-9a-f]{4}[-_][0-9a-f]{4}[-_][0-9a-f]{4}[-_][0-9a-f]{12})")


def sample():
    t = int(time.time() * 1000)
    seen, out = set(), []
    for p in os.listdir("/proc"):
        if not p.isdigit():
            continue
        try:
            with open(f"/proc/{p}/cgroup") as f:
                m = UID.search(f.read())
            if not m:
                continue
            uid = m.group(1).replace("_", "-")
            if uid in seen:
                continue
            with open(f"/proc/{p}/net/dev") as f:
                lines = f.read().splitlines()[2:]
        except OSError:
            continue
        seen.add(uid)
        for line in lines:
            name, _, rest = line.partition(":")
            if name.strip() == "eth0":
                c = rest.split()
                out.append(f"{t},{uid},{c[0]},{c[1]},{c[3]},{c[8]},{c[9]},{c[11]}")
                break
    return out


def main():
    iv = float(sys.argv[1]) if len(sys.argv) > 1 else 15
    while True:
        lines = sample()
        if lines:
            print("\n".join(lines), flush=True)
        time.sleep(iv)


if __name__ == "__main__":
    try:
        main()
    except (BrokenPipeError, KeyboardInterrupt):
        pass
