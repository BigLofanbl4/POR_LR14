#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
mkdir -p .local
export KUBECONFIG="$PWD/.local/kubeconfig"
docker info >/dev/null
if ! kind get clusters | grep -Fxq pok14; then
  kind create cluster --name pok14 --wait 180s
else
  kind export kubeconfig --name pok14
fi
test "$(kubectl config current-context)" = kind-pok14
kubectl create namespace argocd --dry-run=client -o yaml | kubectl apply -f -
url=https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
kubectl apply -n argocd --server-side --force-conflicts -f "$url"
for item in deployment/argocd-server deployment/argocd-repo-server             statefulset/argocd-application-controller; do
  kubectl -n argocd rollout status "$item" --timeout=300s
done
kubectl apply -f application.yaml
echo "Argo CD: https://localhost:8443"
kubectl -n argocd port-forward svc/argocd-server 8443:443
