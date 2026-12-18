#!/usr/bin/env bash
#
# Deploys or upgrades the complete application with Helm.
# Usage: ./deploy.sh
#
set -euo pipefail

RELEASE="${RELEASE:-webapp}"
NAMESPACE="${NAMESPACE:-nvc5pp}"
CHART="${CHART:-./helm/nvc5pphw}"

echo "=== Helm deployment ==="
echo "release   : ${RELEASE}"
echo "namespace : ${NAMESPACE}"
echo "chart     : ${CHART}"
echo

# 1. Is Helm available?
if ! command -v helm >/dev/null 2>&1; then
    echo "ERROR: helm is not installed or not in PATH." >&2
    exit 1
fi
echo "helm version: $(helm version --short)"
echo

# 2-3. Install if the release does not exist, upgrade if it does.
if helm status "${RELEASE}" -n "${NAMESPACE}" >/dev/null 2>&1; then
    echo "Release '${RELEASE}' already exists -> upgrading"
else
    echo "Release '${RELEASE}' not found -> installing"
fi
echo

# 4. Namespace is created if missing.
helm upgrade --install "${RELEASE}" "${CHART}" \
    --namespace "${NAMESPACE}" \
    --create-namespace \
    --wait --timeout 5m

# 5. Status of the release.
echo
echo "=== Helm release status ==="
helm status "${RELEASE}" -n "${NAMESPACE}"

echo
echo "=== Kubernetes resources ==="
kubectl get all -n "${NAMESPACE}"
