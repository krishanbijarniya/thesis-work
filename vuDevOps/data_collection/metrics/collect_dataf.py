import requests
import csv
import time
import argparse
from datetime import datetime

# ------------------------------
# Query Prometheus safely
# ------------------------------
def run_query(query, base_url):
    url = f"http://{base_url}/api/v1/query"
    try:
        response = requests.get(url, params={'query': query}, timeout=5)
        response.raise_for_status()
        data = response.json()
        if data["status"] != "success":
            return []
        return data["data"]["result"]
    except Exception as e:
        print(f"Error running query {query}: {e}")
        return []


# ------------------------------
# Extract metric values + names
# ------------------------------
def extract_metric_values(prom_result, metric_prefix):
    values = {}
    for entry in prom_result:
        labels = entry.get("metric", {})
        svc = labels.get("container_label_com_docker_compose_service",
                         labels.get("name", "unknown"))

        key = f"{metric_prefix}_{svc}"

        try:
            val = float(entry["value"][1])
        except:
            val = 0.0
        values[key] = val
    return values


# ------------------------------
# One scrape = CPU + MEM values
# ------------------------------
def collect_once(prom):
    metrics = {}

    # ---- CPU ----
    cpu_query = 'sum(rate(container_cpu_usage_seconds_total[1m])) by (container_label_com_docker_compose_service)'
    cpu_res = run_query(cpu_query, prom)
    metrics.update(extract_metric_values(cpu_res, "cpu"))

    # ---- MEMORY ----
    mem_query = 'container_memory_usage_bytes'
    mem_res = run_query(mem_query, prom)
    metrics.update(extract_metric_values(mem_res, "mem"))

    return metrics


# ------------------------------
# MAIN LOOP
# ------------------------------
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ip", required=True, help="Prometheus: e.g. localhost:30000")
    parser.add_argument("--output", required=True)
    parser.add_argument("--interval", type=int, default=5)
    args = parser.parse_args()

    print("\n=== Starting Live Metric Collection ===")
    print(f"Prometheus: http://{args.ip}")
    print(f"Writing to: {args.output}\n")

    header_written = False

    with open(args.output, "w", newline="") as f:
        writer = None

        while True:
            timestamp = time.time()
            metrics = collect_once(args.ip)

            if not metrics:
                print("No metrics found! Retrying...")
                time.sleep(args.interval)
                continue

            metrics["time"] = timestamp

            # ------------------------------
            # Dynamically create CSV header
            # ------------------------------
            if not header_written:
                cols = ["time"] + sorted([k for k in metrics.keys() if k != "time"])
                writer = csv.DictWriter(f, fieldnames=cols)
                writer.writeheader()
                header_written = True

            writer.writerow(metrics)
            f.flush()

            print(f"[{datetime.now().strftime('%H:%M:%S')}] Collected: {len(metrics)} metrics")

            time.sleep(args.interval)


if __name__ == "__main__":
    main()
