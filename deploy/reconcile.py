"""Follow the public main image from inside the cluster, without SSH."""
import json
import os
import re
import ssl
import urllib.request
from pathlib import Path

IMAGE = "ghcr.io/youngfish42/papervault"
SA = Path("/var/run/secrets/kubernetes.io/serviceaccount")


def main_digest():
    auth = "https://ghcr.io/token?scope=repository:youngfish42/papervault:pull"
    with urllib.request.urlopen(auth, timeout=20) as response:
        token = json.load(response)["token"]
    request = urllib.request.Request(
        "https://ghcr.io/v2/youngfish42/papervault/manifests/main",
        method="HEAD",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.list.v2+json",
        },
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        digest = response.headers["Docker-Content-Digest"]
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest or ""):
        raise ValueError("Invalid GHCR digest")
    return f"{IMAGE}@{digest}"


def deployment(patch=None):
    host = os.environ["KUBERNETES_SERVICE_HOST"]
    request = urllib.request.Request(
        f"https://{host}/apis/apps/v1/namespaces/papervault/deployments/papervault",
        method="PATCH" if patch else "GET",
        headers={
            "Authorization": "Bearer " + (SA / "token").read_text().strip(),
            "Content-Type": "application/json-patch+json",
        },
        data=json.dumps(patch).encode() if patch else None,
    )
    context = ssl.create_default_context(cafile=str(SA / "ca.crt"))
    with urllib.request.urlopen(request, context=context, timeout=20) as response:
        return json.load(response)


def reconcile():
    current = deployment()
    container = current["spec"]["template"]["spec"]["containers"][0]
    if container["name"] != "papervault" or current["spec"]["replicas"] != 1:
        raise RuntimeError("Unexpected deployment or scaled down")
    image = main_digest()
    if container["image"] == image:
        print("Already current", image)
        return
    if current.get("status", {}).get("availableReplicas", 0) < 1:
        raise RuntimeError("Previous rollout has no available replica")
    path = "/spec/template/spec/containers/0/image"
    deployment([
        {"op": "test", "path": "/metadata/resourceVersion", "value": current["metadata"]["resourceVersion"]},
        {"op": "replace", "path": path, "value": image},
    ])
    print("Requested rollout", image)


if __name__ == "__main__":
    reconcile()
