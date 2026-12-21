import json

DS = {"type": "prometheus", "uid": "prom"}


def panel(pid, title, expr, legend, x, y, unit):
    return {
        "id": pid, "type": "timeseries", "title": title, "datasource": DS,
        "gridPos": {"x": x, "y": y, "w": 12, "h": 8},
        "targets": [{"expr": expr, "legendFormat": legend, "refId": "A", "datasource": DS}],
        "fieldConfig": {"defaults": {"unit": unit}, "overrides": []},
    }


NS = 'namespace="microshop"'
panels = [
    panel(1, "Pod CPU usage (cores)",
          'sum by (pod) (rate(container_cpu_usage_seconds_total{%s,container!="",container!="POD"}[1m]))' % NS,
          "{{pod}}", 0, 0, "short"),
    panel(2, "Pod memory (working set)",
          'sum by (pod) (container_memory_working_set_bytes{%s,container!="",container!="POD"})' % NS,
          "{{pod}}", 12, 0, "bytes"),
    panel(3, "Running replicas per deployment",
          'kube_deployment_status_replicas_available{%s}' % NS, "{{deployment}}", 0, 8, "short"),
    panel(4, "Container restarts",
          'sum by (pod) (kube_pod_container_status_restarts_total{%s})' % NS, "{{pod}}", 12, 8, "short"),
    panel(5, "Request throughput (req/s)",
          'sum by (service) (rate(http_requests_total[1m]))', "{{service}}", 0, 16, "reqps"),
    panel(6, "p95 response time",
          'histogram_quantile(0.95, sum by (le, service) (rate(http_request_duration_seconds_bucket[1m])))',
          "{{service}}", 12, 16, "s"),
    panel(7, "Application availability (1 = up)",
          'up{job="microshop-apps"}', "{{pod}}", 0, 24, "short"),
    panel(8, "Pods ready (1 = ready)",
          'sum by (pod) (kube_pod_status_ready{%s,condition="true"})' % NS, "{{pod}}", 12, 24, "short"),
]
dash = {"uid": "microshop", "title": "MicroShop Monitoring", "schemaVersion": 39,
        "version": 1, "refresh": "10s", "time": {"from": "now-30m", "to": "now"}, "panels": panels}
with open("dashboard.json", "w") as f:
    json.dump(dash, f, indent=1)
print("dashboard.json written with", len(panels), "panels")
