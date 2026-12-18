# nvc5pphw Helm chart

Packages the complete two-tier application: Python backend, Nginx frontend,
load generator, the matching Services, ConfigMaps and the HPA.

## Resources created

| Template | Resource |
|---|---|
| python-deployment.yaml | Deployment `python-backend` |
| python-service.yaml | Service `python-backend` (ClusterIP) |
| python-hpa.yaml | HorizontalPodAutoscaler `python-hpa` |
| nginx-deployment.yaml | Deployment `nginx-frontend` |
| nginx-service.yaml | Service `nginx-frontend` (NodePort) |
| nginx-configmap.yaml | ConfigMap `nginx-config` |
| load-generator-deployment.yaml | Deployment `python-load-generator` |
| load-generator-configmap.yaml | ConfigMap `load-generator-config` |

## Usage

    helm lint ./helm/nvc5pphw
    helm template webapp ./helm/nvc5pphw --namespace nvc5pp
    helm upgrade --install webapp ./helm/nvc5pphw --namespace nvc5pp --create-namespace
    helm uninstall webapp -n nvc5pp

## Main values

See `values.yaml`. Everything that the assignment requires to be configurable is
there: image repository and tag, replica counts, all CPU and memory requests and
limits, the HPA thresholds, the NodePort and the three load-generator parameters.

Both Deployments that read a ConfigMap carry a `checksum/config` pod annotation.
When a ConfigMap value changes, the checksum changes too, so `helm upgrade`
restarts the affected Pods automatically and the new configuration takes effect
without a manual `kubectl rollout restart`.
