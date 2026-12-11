import json
import pathlib
import sys


def main():
    if len(sys.argv) != 9:
        raise SystemExit(
            "Usage: render_s1.py <N> <w1> <w2> <fortio_img> <probe_img> <probe_py> <out_ns_yaml> <out_workloads_yaml>"
        )
    n_tenants = int(sys.argv[1])
    w1, w2 = sys.argv[2], sys.argv[3]
    fortio_img, probe_img = sys.argv[4], sys.argv[5]
    probe_src = pathlib.Path(sys.argv[6]).read_text()
    out_ns = pathlib.Path(sys.argv[7])
    out_wk = pathlib.Path(sys.argv[8])

    probe_indented = "\n".join("    " + line for line in probe_src.splitlines())

    ns_docs = []
    wk_docs = []

    for i in range(1, n_tenants + 1):
        nn = f"{i:02d}"
        ns = f"tenant-{nn}"
        c_node, s_node = (w1, w2) if (i % 2 == 1) else (w2, w1)

        ns_docs.append(
            f"apiVersion: v1\n"
            f"kind: Namespace\n"
            f"metadata:\n"
            f"  name: {ns}\n"
            f"  labels: {{skripsi: tenant, skripsi-s1: \"true\", tenant: \"{nn}\"}}\n"
        )

        extra_rbac = ""
        extra_client_container = ""
        if i == 1:
            extra_rbac = (
                f"---\n"
                f"apiVersion: v1\n"
                f"kind: ServiceAccount\n"
                f"metadata: {{name: s1-policy-toggler, namespace: {ns}}}\n"
                f"---\n"
                f"apiVersion: rbac.authorization.k8s.io/v1\n"
                f"kind: Role\n"
                f"metadata: {{name: s1-policy-toggler, namespace: {ns}}}\n"
                f"rules:\n"
                f"  - apiGroups: [\"networking.k8s.io\"]\n"
                f"    resources: [\"networkpolicies\"]\n"
                f"    verbs: [\"get\", \"create\", \"delete\"]\n"
                f"---\n"
                f"apiVersion: rbac.authorization.k8s.io/v1\n"
                f"kind: RoleBinding\n"
                f"metadata: {{name: s1-policy-toggler, namespace: {ns}}}\n"
                f"subjects:\n"
                f"  - kind: ServiceAccount\n"
                f"    name: s1-policy-toggler\n"
                f"    namespace: {ns}\n"
                f"roleRef:\n"
                f"  apiGroup: rbac.authorization.k8s.io\n"
                f"  kind: Role\n"
                f"  name: s1-policy-toggler\n"
            )
            extra_client_container = (
                f"    - name: fortio\n"
                f"      image: {json.dumps(fortio_img)}\n"
                f"      imagePullPolicy: IfNotPresent\n"
                f"      args: [server, -http-port, \"18080\", -grpc-port, disabled, -redirect-port, disabled]\n"
                f"      resources: {{requests: {{cpu: 20m, memory: 32Mi}}, limits: {{memory: 256Mi}}}}\n"
            )

        wk_docs.append(
            f"apiVersion: v1\n"
            f"kind: ResourceQuota\n"
            f"metadata: {{name: quota, namespace: {ns}}}\n"
            f"spec:\n"
            f"  hard: {{pods: \"10\", requests.cpu: \"1\", requests.memory: 1Gi, limits.memory: 4Gi}}\n"
            f"---\n"
            f"apiVersion: networking.k8s.io/v1\n"
            f"kind: NetworkPolicy\n"
            f"metadata: {{name: default-deny, namespace: {ns}}}\n"
            f"spec:\n"
            f"  podSelector: {{}}\n"
            f"  policyTypes: [Ingress, Egress]\n"
            f"---\n"
            f"apiVersion: networking.k8s.io/v1\n"
            f"kind: NetworkPolicy\n"
            f"metadata: {{name: allow-dns, namespace: {ns}}}\n"
            f"spec:\n"
            f"  podSelector: {{}}\n"
            f"  policyTypes: [Egress]\n"
            f"  egress:\n"
            f"    - to:\n"
            f"        - namespaceSelector: {{matchLabels: {{kubernetes.io/metadata.name: kube-system}}}}\n"
            f"          podSelector: {{matchLabels: {{k8s-app: kube-dns}}}}\n"
            f"      ports: [{{protocol: UDP, port: 53}}, {{protocol: TCP, port: 53}}]\n"
            f"---\n"
            f"apiVersion: networking.k8s.io/v1\n"
            f"kind: NetworkPolicy\n"
            f"metadata: {{name: allow-intra, namespace: {ns}}}\n"
            f"spec:\n"
            f"  podSelector: {{}}\n"
            f"  policyTypes: [Ingress, Egress]\n"
            f"  ingress: [{{from: [{{podSelector: {{}}}}]}}]\n"
            f"  egress: [{{to: [{{podSelector: {{}}}}]}}]\n"
            f"---\n"
            f"apiVersion: v1\n"
            f"kind: ConfigMap\n"
            f"metadata: {{name: probe, namespace: {ns}}}\n"
            f"data:\n"
            f"  probe.py: |\n"
            f"{probe_indented}\n"
            f"---\n"
            f"apiVersion: apps/v1\n"
            f"kind: Deployment\n"
            f"metadata: {{name: server, namespace: {ns}}}\n"
            f"spec:\n"
            f"  replicas: 1\n"
            f"  selector: {{matchLabels: {{app: server}}}}\n"
            f"  template:\n"
            f"    metadata: {{labels: {{app: server, skripsi-s1-pod: \"true\"}}}}\n"
            f"    spec:\n"
            f"      nodeSelector: {{kubernetes.io/hostname: {json.dumps(s_node)}}}\n"
            f"      containers:\n"
            f"        - name: fortio\n"
            f"          image: {json.dumps(fortio_img)}\n"
            f"          imagePullPolicy: IfNotPresent\n"
            f"          args: [server, -grpc-port, disabled, -redirect-port, disabled]\n"
            f"          ports: [{{containerPort: 8080}}]\n"
            f"          readinessProbe: {{tcpSocket: {{port: 8080}}, periodSeconds: 2}}\n"
            f"          resources: {{requests: {{cpu: 20m, memory: 32Mi}}, limits: {{memory: 256Mi}}}}\n"
            f"---\n"
            f"apiVersion: v1\n"
            f"kind: Service\n"
            f"metadata: {{name: server, namespace: {ns}}}\n"
            f"spec:\n"
            f"  selector: {{app: server}}\n"
            f"  ports: [{{name: http, port: 8080, targetPort: 8080, protocol: TCP}}]\n"
            f"---\n"
            f"apiVersion: v1\n"
            f"kind: Pod\n"
            f"metadata: {{name: client, namespace: {ns}, labels: {{app: client, skripsi-s1-pod: \"true\"}}}}\n"
            f"spec:\n"
            f"  nodeSelector: {{kubernetes.io/hostname: {json.dumps(c_node)}}}\n"
            f"  containers:\n"
            f"    - name: probe\n"
            f"      image: {json.dumps(probe_img)}\n"
            f"      imagePullPolicy: IfNotPresent\n"
            f"      command: [sleep, infinity]\n"
            f"      resources: {{requests: {{cpu: 20m, memory: 32Mi}}, limits: {{memory: 256Mi}}}}\n"
            f"      volumeMounts: [{{name: probe, mountPath: /probe}}]\n"
            f"{extra_client_container}"
            f"  volumes: [{{name: probe, configMap: {{name: probe}}}}]\n"
            f"{extra_rbac}"
        )

    out_ns.write_text("---\n".join(ns_docs))
    out_wk.write_text("---\n".join(wk_docs))


if __name__ == "__main__":
    main()
