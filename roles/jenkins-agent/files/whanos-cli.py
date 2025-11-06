# This file is used to transform a whanos.yml to a Kubernetes deployment YAML
# file. It will output the result to the stdout file descriptor. If nothing is
# written, consider it's an error on whanos.yml side. Something might be
# missing or invalid. It takes four params. The first one is the name of the
# project. The second one is the Docker image to use to run a new container.
# The third one is the domain name to which the ingress will expose the apps.
# The last one is the path of the whanos.yml file.
import sys
import yaml


PROJECT_NAME = sys.argv[1]
IMAGE_NAME = sys.argv[2]
DOMAIN_NAME = sys.argv[3]


def inline_open(path: str) -> str:
    with open(path, "r") as s:
        return s.read()


CONTENT = inline_open(sys.argv[4])


def create_ingress(ports: list):
    if 0 == len(ports):
        return ""

    ingress = f"""---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: "{PROJECT_NAME}-ingress"
  namespace: whanos
  annotations:
    nginx.ingress.kubernetes.io/rewrite-target: /
    kubernetes.io/ingress.class: nginx
    nginx.ingress.kubernetes.io/proxy-body-size: 20m
spec:
  ingressClassName: nginx
  rules:
"""
    for port in ports:
        ingress += f"""
    - host: {PROJECT_NAME}-{port}.{DOMAIN_NAME}
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: "{PROJECT_NAME}-service"
                port:
                  number: {port}
"""
    return ingress


def create_service(ports: list):
    if 0 == len(ports):
        return ""
    services = f"""---
apiVersion: v1
kind: Service
metadata:
  name: {PROJECT_NAME}-service
  namespace: whanos
spec:
  type: ClusterIP
  selector:
    app: {PROJECT_NAME}
  ports:
"""
    for port in ports:
        services += f"""
    - port: {port}
      targetPort: {port}
      name: "{port}"
"""
    return services


def create_deployment(replicas: int, mem_req: str, mem_lim: str, ports: list):
    deployment = f"""---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {PROJECT_NAME}-deployment
  namespace: whanos
  labels:
    app: {PROJECT_NAME}
spec:
  replicas: {replicas}
  selector:
    matchLabels:
      app: {PROJECT_NAME}
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 0
  template:
    metadata:
      labels:
        app: {PROJECT_NAME}
    spec:
      restartPolicy: Always
      containers:
        - name: {PROJECT_NAME}
          image: {IMAGE_NAME}
          imagePullPolicy: Always
          resources:
            limits:
              memory: {mem_lim}
            requests:
              memory: {mem_req}
"""
    if 0 < len(ports):
        deployment += f"""
          ports:
"""
        for port in ports:
            deployment += f"""
            - containerPort: {port}
              name: "port-{port}"
"""
    return deployment


def convert_to_k8s_yml(replicas: int, mem_req: str, mem_lim: str, ports: list):
    ingress = create_ingress(ports=ports)
    service = create_service(ports=ports)
    deployment = create_deployment(
        replicas=replicas, mem_req=mem_req, mem_lim=mem_lim, ports=ports
    )

    if "" != ingress:
        with open(f"{PROJECT_NAME}.ingress.yml", "w+") as s:
            s.write(ingress)
    if "" != service:
        with open(f"{PROJECT_NAME}.service.yml", "w+") as s:
            s.write(service)
    with open(f"{PROJECT_NAME}.deployment.yml", "w+") as s:
        s.write(deployment)


def main():
    yml = yaml.safe_load(CONTENT)

    deployment = yml.get("deployment")
    if None is deployment:
        return 1

    replicas = deployment.get("replicas", 1)

    resources = deployment.get("resources", None)
    if None is resources:
        return 1

    mem_req = resources.get("requests", {}).get("memory", None)
    if None is mem_req:
        return 1

    mem_lim = resources.get("limits", {}).get("memory", None)
    if None is mem_lim:
        return 1

    ports = deployment.get("ports", [])

    convert_to_k8s_yml(replicas=replicas, mem_req=mem_req, mem_lim=mem_lim, ports=ports)

    print("ok")

    return 0


sys.exit(main())
