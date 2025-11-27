import argparse
import time
import requests
import pandas as pd
import numpy as np
from datetime import datetime

SCRAPE_INTERVAL = 5  # seconds

QUERIES = {
    "cpu": "sum(rate(container_cpu_usage_seconds_total[1m])) by (container_label_com_docker_compose_service)",
    "memory": "sum(container_memory_usage_bytes) by (container_label_com_docker_compose_service)",
    "memory_rss": "sum(container_memory_rss) by (container_label_com_docker_compose_service)",
    "memory_cache": "sum(container_memory_cache) by (container_label_com_docker_compose_service)",
    "disk": "sum(rate(container_fs_reads_bytes_total[1m])) by (container_label_com_docker_compose_service)",
    "power": "sum(rate(scaph_process_power_consumption_microwatts[1m])) by (container_label_com_docker_compose_service) / 1000000",
}

CONTAINERS = {
    'rabbitmq', 'redis', 'ts-ui-dashboard', 'ts-auth-service', 'ts-auth-mongo',
    'ts-user-service', 'ts-user-mongo', 'ts-verification-code-service', 'ts-account-mongo',
    'ts-route-service', 'ts-route-mongo', 'ts-contacts-service', 'ts-contacts-mongo',
    'ts-order-service', 'ts-order-mongo', 'ts-order-other-service', 'ts-order-other-mongo',
    'ts-config-service', 'ts-config-mongo', 'ts-station-service', 'ts-station-mongo',
    'ts-train-service', 'ts-train-mongo', 'ts-travel-service', 'ts-travel-mongo',
    'ts-travel2-service', 'ts-travel2-mongo', 'ts-preserve-service', 'ts-preserve-other-service',
    'ts-basic-service', 'ts-ticketinfo-service', 'ts-price-service', 'ts-price-mongo',
    'ts-notification-service', 'ts-security-service', 'ts-security-mongo',
    'ts-inside-payment-service', 'ts-inside-payment-mongo', 'ts-execute-service',
    'ts-payment-service', 'ts-payment-mongo', 'ts-rebook-service', 'ts-rebook-mongo',
    'ts-cancel-service', 'ts-assurance-service', 'ts-assurance-mongo', 'ts-seat-service',
    'ts-travel-plan-service', 'ts-ticket-office-service', 'ts-ticket-office-mongo',
    'ts-news-service', 'ts-news-mongo', 'ts-voucher-mysql', 'ts-voucher-service',
    'ts-food-map-service', 'ts-food-map-mongo', 'ts-route-plan-service', 'ts-food-service',
    'ts-consign-service', 'ts-consign-mongo', 'ts-consign-price-service', 'ts-consign-price-mongo',
    'ts-food-mongo', 'ts-admin-basic-info-service', 'ts-admin-order-service',
    'ts-admin-route-service', 'ts-admin-travel-service', 'ts-admin-user-service', 'ts-avatar-service'
}


def run_query(query, prom_url):
    """Runs an instant Prometheus query."""
    response = requests.get(
        f"http://{prom_url}/api/v1/query",
        params={"query": query}
    )
    result = response.json()["data"]["result"]

    data = {}
    for item in result:
        labels = item["metric"]

        # service name detection
        for key in ["container", "name", "container_label_com_docker_compose_service"]:
            if key in labels:
                service = labels[key]
                break
        else:
            continue

        if service not in CONTAINERS:
            continue

        # Instant value: [timestamp, value]
        ts, val = item["value"]
        data[service] = float(val)

    return data


def collect_once(prom_url):
    """Collect single scrape for all metrics"""
    timestamp = datetime.utcnow().timestamp()
    row = {"time": timestamp}

    for metric_name, query in QUERIES.items():
        metric_results = run_query(query, prom_url)

        for service, value in metric_results.items():
            col = f"{service}_{metric_name}"
            row[col] = value

    return row


def write_header_if_needed(output_file):
    try:
        with open(output_file, "r"):
            return  # exists
    except FileNotFoundError:
        with open(output_file, "w") as f:
            f.write("time\n")


def main():
    parser = argparse.ArgumentParser(description="Continuously collect Prometheus metrics")
    parser.add_argument("--ip", required=True, help="Prometheus IP/host")
    parser.add_argument("--duration", type=int, default=-1,
                        help="Duration in seconds (-1 = run forever)")
    parser.add_argument("--output", required=True, help="Output CSV file")
    args = parser.parse_args()

    write_header_if_needed(args.output)

    print("Starting live Prometheus data collection...")
    start_time = time.time()

    while True:
        row = collect_once(args.ip)
        df = pd.DataFrame([row])
        df.to_csv(args.output, mode="a", header=False, index=False)

        print(f"[{datetime.utcnow()}] Collected data point. ({len(row)} columns)")

        time.sleep(SCRAPE_INTERVAL)

        if args.duration != -1 and time.time() - start_time >= args.duration:
            print("Finished collection.")
            break


if __name__ == "__main__":
    main()
