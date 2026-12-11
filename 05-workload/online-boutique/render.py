import pathlib
import sys

import yaml

HERE = pathlib.Path(__file__).resolve().parent
UP = HERE / "upstream"

GROUP_X = ["frontend", "currencyservice", "productcatalogservice", "cartservice", "redis-cart", "adservice"]
GROUP_Y = ["checkoutservice", "shippingservice", "paymentservice", "emailservice", "recommendationservice",
           "loadgenerator"]

QUOTA = {"pods": "20", "requests.cpu": "2", "requests.memory": "2Gi", "limits.cpu": "4", "limits.memory": "4Gi"}


def env():
    out = {}
    for line in (HERE / "images.env").read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            out[k] = v
    return out


def pinned(image, e):
    if image.startswith(e["OB_REGISTRY"] + "/"):
        name = image.split("/")[-1].split(":")[0]
        return f'{e["OB_REGISTRY"]}/{name}@{e["OB_DIGEST_" + name]}'
    if image.startswith("redis:"):
        return e["OB_REDIS_IMAGE"]
    if "@sha256:" in image:
        return image
    raise SystemExit(f"image tidak di-pin: {image}")


def upstream_docs():
    return [d for d in yaml.safe_load_all((UP / "kubernetes-manifests.yaml").read_text()) if d]


def ns_name(nn):
    return f"ob-{nn}"


def tenant(nn, node_x, node_y):
    e, ns = env(), ns_name(nn)
    docs = [
        {"apiVersion": "v1", "kind": "Namespace",
         "metadata": {"name": ns, "labels": {"skripsi": "tenant", "tenant": nn, "workload": "online-boutique"}}},
        {"apiVersion": "v1", "kind": "ResourceQuota", "metadata": {"name": "quota", "namespace": ns},
         "spec": {"hard": QUOTA}},
    ]
    for d in upstream_docs():
        kind, name = d["kind"], d["metadata"]["name"]
        if kind == "Deployment" and name == "loadgenerator":
            continue
        if kind == "Service" and name == "frontend-external":
            continue
        d["metadata"]["namespace"] = ns
        if kind == "Deployment":
            spec = d["spec"]["template"]["spec"]
            node = node_x if name in GROUP_X else node_y if name in GROUP_Y else None
            if node is None:
                raise SystemExit(f"deployment tanpa grup penempatan: {name}")
            spec["nodeSelector"] = {"kubernetes.io/hostname": node}
            for c in spec.get("initContainers", []) + spec["containers"]:
                c["image"] = pinned(c["image"], e)
        docs.append(d)
    for f in sorted((UP / "network-policies").glob("network-policy-*.yaml")):
        for d in yaml.safe_load_all(f.read_text()):
            if d:
                d["metadata"]["namespace"] = ns
                docs.append(d)
    return docs


LOCUST_SH = """\
mkdir -p /tmp/out
locust -f /loadgen/locustfile.py --headless --host "http://${FRONTEND_ADDR}" -u "$USERS" -r "$SPAWN_RATE" \
  -t "${SECONDS_RUN}s" --reset-stats --stop-timeout 5 --only-summary --csv /tmp/out/ob --json \
  > /tmp/out/stats.json 2> /tmp/out/locust.log
rc=$?
echo "==LOCUST-EXIT $rc"
for f in ob_stats.csv ob_failures.csv ob_exceptions.csv stats.json; do echo "==FILE $f"; cat "/tmp/out/$f"; echo; done
echo "==FILE locust.log"; tail -n 40 /tmp/out/locust.log
echo "==END"
"""


def job(nn, job_name, users, ramp, measure, node_y):
    users, ramp, measure = int(users), int(ramp), int(measure)
    seconds = ramp + measure
    e, ns = env(), ns_name(nn)
    dep = next(d for d in upstream_docs() if d["kind"] == "Deployment" and d["metadata"]["name"] == "loadgenerator")
    pod = dep["spec"]["template"]
    spec = pod["spec"]
    spec.pop("initContainers", None)
    spec["restartPolicy"] = "Never"
    spec["nodeSelector"] = {"kubernetes.io/hostname": node_y}
    c = spec["containers"][0]
    c["image"] = pinned(c["image"], e)
    c["command"] = ["/bin/sh", "-c", LOCUST_SH]
    c["env"] = [x for x in c["env"] if x["name"] not in ("USERS", "RATE")] + [
        {"name": "USERS", "value": str(users)}, {"name": "SPAWN_RATE", "value": f"{users / ramp:.4f}"},
        {"name": "SECONDS_RUN", "value": str(seconds)}]
    c["volumeMounts"] = [{"name": "out", "mountPath": "/tmp"}]
    spec["volumes"] = [{"name": "out", "emptyDir": {}}]
    pod["metadata"]["labels"] = {"app": "loadgenerator", "skripsi-job": job_name}
    return [{
        "apiVersion": "batch/v1", "kind": "Job",
        "metadata": {"name": job_name, "namespace": ns, "labels": {"app": "loadgenerator"}},
        "spec": {"backoffLimit": 0, "activeDeadlineSeconds": seconds + 300, "template": pod},
    }]


def ctr_ref(ref):
    name, _, digest = ref.partition("@")
    if digest and ":" in name.rsplit("/", 1)[-1]:
        name = name.rsplit(":", 1)[0]
    first = name.split("/")[0]
    if "." not in first and ":" not in first:
        name = ("docker.io/library/" if "/" not in name else "docker.io/") + name
    return name + ("@" + digest if digest else "")


def images():
    e = env()
    refs = set()
    for d in upstream_docs():
        if d["kind"] == "Deployment":
            for c in d["spec"]["template"]["spec"]["containers"]:
                refs.add(ctr_ref(pinned(c["image"], e)))
    return sorted(refs)


def main(a):
    if a[:1] == ["tenant"] and len(a) == 4:
        yaml.safe_dump_all(tenant(*a[1:]), sys.stdout, sort_keys=False)
    elif a[:1] == ["job"] and len(a) == 7:
        yaml.safe_dump_all(job(*a[1:]), sys.stdout, sort_keys=False)
    elif a == ["images"]:
        print("\n".join(images()))
    else:
        raise SystemExit(
            'Usage:\n'
            '  render.py tenant <NN> <node-X> <node-Y>\n'
            '  render.py job <NN> <job-name> <users> <ramp-seconds> <measure-seconds> <node-Y>\n'
            '  render.py images'
        )


if __name__ == "__main__":
    main(sys.argv[1:])
