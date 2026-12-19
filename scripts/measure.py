"""Measure GitOps changes on the dedicated local Kind cluster."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]


def output(*args):
    return subprocess.check_output(args, text=True, timeout=30).strip()


def resource(namespace, name):
    return json.loads(output("kubectl", "-n", namespace, "get", name, "-o", "json"))


def status():
    app = resource("argocd", "applications.argoproj.io/lab14")
    info = app.get("status", {})
    sync = info.get("sync", {})
    dep = resource("lab14", "deployment/nginx")
    ready = dep.get("status", {}).get("readyReplicas", 0)
    return (sync.get("revision", ""), sync.get("status"),
            info.get("health", {}).get("status"), dep["spec"]["replicas"], ready)


def wait(sha, count, state):
    deadline = time.monotonic() + 420
    previous = None
    while time.monotonic() < deadline:
        current = status()
        revision, sync, health, desired, ready = current
        if current != previous:
            print(revision[:8], sync, health, f"ready={ready}/{desired}", flush=True)
            previous = current
        if current == (sha, state, "Healthy", count, count):
            return
        time.sleep(2)
    raise SystemExit("Timeout. Check argocd app get lab14 and the GitHub URL.")


def main(mode):
    os.chdir(ROOT)
    os.environ["KUBECONFIG"] = str(ROOT / ".local/kubeconfig")
    if output("kubectl", "config", "current-context") != "kind-pok14":
        raise SystemExit("Wrong cluster")
    if output("git", "branch", "--show-current") != "main":
        raise SystemExit("Switch to main first")
    app = resource("argocd", "applications.argoproj.io/lab14")
    if app["spec"]["source"]["repoURL"] != output("git", "remote", "get-url", "origin"):
        raise SystemExit("Check origin and application.yaml")
    sha = output("git", "rev-parse", "HEAD")
    if mode == "auto":
        subprocess.run(["git", "push", "origin", "main"], check=True)
        start = time.monotonic()
        wait(sha, 2, "Synced")
    elif mode == "manual":
        wait(sha, 2, "OutOfSync")
        input("Take screenshot 1.5, then press Enter to sync: ")
        start = time.monotonic()
        subprocess.run(["argocd", "app", "sync", "lab14", "--async"], check=True)
        wait(sha, 1, "Synced")
    else:
        raise SystemExit("Use auto or manual")
    seconds = time.monotonic() - start
    print(f"mode={mode} commit={sha[:8]} time_s={seconds:.1f}", flush=True)
    subprocess.run(["kubectl", "-n", "lab14", "get", "deployment,pods"], check=True)


if __name__ == "__main__":
    main(sys.argv[1])
