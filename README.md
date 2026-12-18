# Multi-component cloud native application

Container-based cloud platforms - final assignment
Molnar Attila (NVC5PP)

Namespace: `nvc5pp` - Helm release: `webapp` - Helm chart: `nvc5pphw`

---

## 1. Application overview

A two-tier web application running on Kubernetes.

| Component | Role |
|---|---|
| `nginx-frontend` | Serves a static HTML page and reverse-proxies `/api/*` to the backend. Exposed outside the cluster with a NodePort Service. |
| `python-backend` | Flask application with four HTTP endpoints. 2 replicas initially, scaled between 2 and 5 by the HPA. |
| `python-load-generator` | The same Docker image in `load-generator` mode. Continuously calls `/api/compute` on the backend Service to produce CPU load. |

The backend and the load generator use **one** Docker image; the mode is selected
with the `APP_MODE` environment variable (`server` / `load-generator`).

### Backend endpoints

| Endpoint | Description |
|---|---|
| `/api/message` | Returns a simple JSON message |
| `/api/info` | Returns the hostname (Pod name) and the application version |
| `/api/compute?seconds=N` | Prime-number search for N seconds (max 15), returns hostname, duration and result |
| `/health` | Returns HTTP 200, used by the readiness and liveness probes |

## 2. Architecture

    Browser / curl
          |
          v  NodePort 31555
    +-----------------------------+
    | nginx-frontend (1 replica)  |
    |  / -> static HTML           |
    |  /api/* -> proxy_pass       |
    +-----------------------------+
          |  http://python-backend:5055   (Kubernetes Service DNS)
          v
    +-----------------------------+        +----------------------------+
    | python-backend (2-5)        | <----- | python-load-generator (1)  |
    | ClusterIP Service :5055     |        | APP_MODE=load-generator    |
    | HPA: CPU 50%, min 2, max 5  |        | config from ConfigMap      |
    +-----------------------------+        +----------------------------+

Neither Nginx nor the load generator uses Pod IP addresses; both reach the
backend through the `python-backend` Service DNS name.

## 3. Docker image creation

    cd python-app
    docker build -t atismester/python-homework:1.0 .
    docker push atismester/python-homework:1.0

The image is based on `python:3.12-slim`, installs Flask and requests, copies
`app.py` and exposes port 5000.

## 4. Kubernetes deployment (plain manifests)

The manifests in `k8s/` were applied before the Helm chart was created.

    kubectl create namespace nvc5pp
    kubectl apply -f k8s/python-deployment.yaml
    kubectl apply -f k8s/python-service.yaml
    kubectl apply -f k8s/nginx-configmap.yaml
    kubectl apply -f k8s/nginx-deployment.yaml
    kubectl apply -f k8s/nginx-service.yaml
    kubectl apply -f k8s/load-generator-configmap.yaml
    kubectl apply -f k8s/load-generator-deployment.yaml
    kubectl apply -f k8s/python-hpa.yaml

The Python Service must exist before the Nginx Pod starts, because Nginx
resolves the `python-backend` name when it loads its configuration.

## 5. Load generation

The load generator reads every parameter from the `load-generator-config`
ConfigMap through `envFrom`.

| Parameter | Meaning | Initial value |
|---|---|---|
| `BACKEND_URL` | Backend Service URL | `http://python-backend:5055` |
| `REQUEST_INTERVAL` | Seconds between request batches | 1 |
| `COMPUTE_DURATION` | `seconds` parameter of each request | 5 |
| `CONCURRENT_REQUESTS` | Parallel requests per batch | 3 |

It uses `concurrent.futures.ThreadPoolExecutor` and logs every batch and every
connection error.

Environment variables coming from a ConfigMap are not refreshed inside a running
container, so after editing the ConfigMap the Deployment has to be restarted:

    kubectl rollout restart deployment/python-load-generator -n nvc5pp

### Experiments

| Experiment | REQUEST_INTERVAL | COMPUTE_DURATION | CONCURRENT_REQUESTS | Result |
|---|---|---|---|---|
| Low load | 5 | 1 | 1 | (to be filled in) |
| Medium load | 2 | 5 | 3 | (to be filled in) |
| High load | 1 | 10 | 10 | (to be filled in) |

## 6. Resource management

| Component | CPU request | CPU limit | Memory request | Memory limit |
|---|---|---|---|---|
| python-backend | 100m | 500m | 128Mi | 256Mi |
| nginx-frontend | 50m | 250m | 64Mi | 128Mi |
| python-load-generator | 50m | 200m | 64Mi | 128Mi |

Measured with `kubectl top pods -n nvc5pp`.

**What is the difference between a CPU request and a CPU limit?**
The request is the amount the scheduler reserves: a Pod is only placed on a node
that has that much CPU still unreserved, and it is the value the HPA divides by.
The limit is a hard ceiling enforced by the kernel scheduler.

**What happens when a container tries to use more CPU than its limit?**
It is throttled, not killed. The kernel simply gives it no more CPU time in the
current period, so the application becomes slower.

**What happens when a container exceeds its memory limit?**
Memory cannot be throttled, so the kernel OOM-kills the container and the kubelet
restarts it. This shows up as a rising `RESTARTS` counter and reason `OOMKilled`.

**Why are CPU requests important for the HPA?**
The HPA works with utilization, which is current usage divided by the sum of the
CPU requests. Without a request there is no denominator, and the HPA reports
`<unknown>` instead of a percentage.

**Which component consumes most CPU during the high-load experiment?**
The Python backend, because the prime-number search runs there. The load
generator mostly waits for HTTP responses, so it stays near its 50m request.

## 7. Horizontal Pod Autoscaling

    apiVersion: autoscaling/v2
    kind: HorizontalPodAutoscaler
    name: python-hpa
    target: Deployment/python-backend
    minReplicas: 2, maxReplicas: 5
    metric: CPU utilization, target 50%

With a 100m CPU request and a 500m limit, one fully loaded backend Pod reports
roughly 500% utilization, far above the 50% target, so the HPA scales out to the
maximum of five replicas. Scaling back is slower: the HPA uses a five-minute
stabilization window before it reduces the replica count.

| Experiment | Expected | Result |
|---|---|---|
| A - minimum replicas | 2 replicas under low load | (to be filled in) |
| B - scale up | replicas grow, maximum 5 | (to be filled in) |
| C - scale down | back to 2 replicas | (to be filled in) |

## 8. Fault tolerance

**What is the role of a Deployment?**
It describes the desired state of a stateless application: which image, how many
replicas, what configuration. It creates and manages ReplicaSets and performs
rolling updates.

**What is the role of a ReplicaSet?**
It keeps exactly the requested number of Pods running. If a Pod disappears, it
creates a new one.

**What is the role of a Service?**
It gives the constantly changing set of Pods one stable name and virtual IP
address, and load-balances traffic between them.

**Why does deleting a Pod not permanently break the application?**
The ReplicaSet notices that the actual replica count dropped below the desired
one and starts a replacement. The Service endpoint list is updated automatically,
so traffic is routed to the healthy Pods in the meantime.

**What happens to the HPA replica count when a Python Pod is deleted?**
Nothing: the HPA sets the desired replica count, and the ReplicaSet restores it.
The deleted Pod is replaced and the count returns to the HPA's target.

## 9. Helm

    helm lint ./helm/nvc5pphw
    helm template webapp ./helm/nvc5pphw --namespace nvc5pp
    ./deploy.sh
    helm list -n nvc5pp
    helm status webapp -n nvc5pp
    helm get values webapp -n nvc5pp
    helm uninstall webapp -n nvc5pp

`deploy.sh` checks that Helm is installed, then runs `helm upgrade --install`, so
the same command installs the release the first time and upgrades it afterwards.
The namespace is created by `--create-namespace`, not by a chart template.

`helm uninstall` removes every resource the chart created (Deployments,
Services, ConfigMaps, the HPA). The namespace is **not** removed, because it was
not created by the release; it stays behind, empty. The application can be
installed again with the same `./deploy.sh`.

Both Deployments that consume a ConfigMap carry a `checksum/config` annotation,
so a changed ConfigMap value triggers a Pod restart during `helm upgrade`.

## 10. Test results

| No. | Test | Expected result | Status |
|---|---|---|---|
| 1 | Access the frontend | Nginx returns the HTML page | |
| 2 | Call `/api/message` | Python returns JSON | |
| 3 | Call `/api/info` repeatedly | Different backend hostnames appear | |
| 4 | Call `/api/compute` | CPU-intensive calculation runs | |
| 5 | Inspect backend replicas | At least two Python Pods | |
| 6 | Inspect resource consumption | `kubectl top pods` shows metrics | |
| 7 | Increase load | Python CPU utilization grows | |
| 8 | Observe HPA | Replicas increase, up to five | |
| 9 | Reduce load | Replicas return to two | |
| 10 | Delete a Python Pod | Kubernetes creates a replacement | |
| 11 | Delete the Nginx Pod | Kubernetes creates a replacement | |
| 12 | Change a ConfigMap | New configuration becomes effective | |
| 13 | Upgrade the Python image | Rolling update is performed | |
| 14 | Deploy with Helm | All resources installed | |
| 15 | Upgrade with Helm | Configuration change applied | |
| 16 | Uninstall with Helm | Release removed | |

Screenshots: see the `docs/` directory.
