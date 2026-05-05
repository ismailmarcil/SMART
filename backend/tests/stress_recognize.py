"""
Stress test for the real POST /recognize endpoint.

The script sends N concurrent HTTP requests to the backend, using real images
encoded as base64, so the full API pipeline is exercised from request parsing
to the recognition response.
"""

from __future__ import annotations

import argparse
import base64
import json
import statistics
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse, urlunparse

import requests
from PIL import Image

try:
    from pillow_heif import register_heif_opener

    register_heif_opener()
except Exception:
    pass


BACKEND_DIR = Path(__file__).resolve().parents[1]
DEFAULT_URL = "http://localhost:8000/recognize"
DEFAULT_IMAGE_DIR = BACKEND_DIR / "data" / "raw"
DEFAULT_TIMEOUT_SECONDS = 120
DEFAULT_IMAGE_SIZE = 448
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".heic", ".heif"}
RESPONSE_KEYS = {
    "recognized",
    "label",
    "description",
    "confidence",
    "monument_id",
    "monument_gps",
}


@dataclass(frozen=True)
class PayloadSource:
    image_path: str
    monument_guess: str | None
    payload: dict[str, Any]


@dataclass(frozen=True)
class RequestResult:
    index: int
    image_path: str
    status: str
    status_code: int | None
    latency_ms: float
    recognized: bool | None
    monument_id: str | None
    confidence: float | None
    contract_valid: bool
    error: str | None
    response: dict[str, Any] | None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Send concurrent real HTTP requests to POST /recognize."
    )
    parser.add_argument(
        "concurrency",
        type=int,
        help="Number of simultaneous requests to send.",
    )
    parser.add_argument(
        "--url",
        default=DEFAULT_URL,
        help=f"Full recognize endpoint URL. Default: {DEFAULT_URL}",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT_SECONDS,
        help=f"Timeout per request in seconds. Default: {DEFAULT_TIMEOUT_SECONDS}",
    )
    parser.add_argument(
        "--image-dir",
        type=Path,
        default=DEFAULT_IMAGE_DIR,
        help=f"Directory containing test images. Default: {DEFAULT_IMAGE_DIR}",
    )
    gps_group = parser.add_mutually_exclusive_group()
    gps_group.add_argument(
        "--use-gps",
        action="store_true",
        default=True,
        help="Include GPS coordinates when they can be inferred. Default.",
    )
    gps_group.add_argument(
        "--no-gps",
        dest="use_gps",
        action="store_false",
        help="Send requests without GPS coordinates.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Path of the JSON report. Default: backend/logs/stress_YYYYMMDD_HHMMSS.json",
    )
    parser.add_argument(
        "--sample-responses",
        type=int,
        default=0,
        help="Number of full successful/failed responses to print.",
    )
    return parser.parse_args()


def health_url(recognize_url: str) -> str:
    parsed = urlparse(recognize_url)
    return urlunparse((parsed.scheme, parsed.netloc, "/health", "", "", ""))


def load_monuments() -> dict[str, Any]:
    monuments_path = BACKEND_DIR / "monuments.json"
    with open(monuments_path, encoding="utf-8") as file:
        return json.load(file)


def find_images(image_dir: Path) -> list[Path]:
    if not image_dir.exists():
        raise FileNotFoundError(f"Image directory does not exist: {image_dir}")

    images = [
        path
        for path in image_dir.rglob("*")
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    ]
    return sorted(images)


def resolve_image_dir(image_dir: Path) -> Path:
    if image_dir.is_absolute():
        return image_dir

    cwd_candidate = (Path.cwd() / image_dir).resolve()
    if cwd_candidate.exists():
        return cwd_candidate

    return (BACKEND_DIR / image_dir).resolve()


def infer_monument_id(image_path: Path, image_dir: Path, monuments: dict[str, Any]) -> str | None:
    try:
        folder_name = image_path.relative_to(image_dir).parts[0]
    except ValueError:
        folder_name = image_path.parent.name

    candidates = [
        folder_name,
        folder_name.replace(" ", "_"),
        f"Bat_{folder_name}",
        f"bat_{folder_name}",
    ]
    for candidate in candidates:
        if candidate in monuments:
            return candidate
    return None


def encode_image_for_api(image_path: Path, size: int = DEFAULT_IMAGE_SIZE) -> str:
    with Image.open(image_path) as image:
        image = image.convert("RGB")
        image = image.resize((size, size), Image.Resampling.LANCZOS)
        from io import BytesIO

        buffer = BytesIO()
        image.save(buffer, format="JPEG", quality=90)
        return base64.b64encode(buffer.getvalue()).decode("utf-8")


def build_payload(
    image_path: Path,
    image_dir: Path,
    monuments: dict[str, Any],
    use_gps: bool,
) -> PayloadSource:
    monument_id = infer_monument_id(image_path, image_dir, monuments)
    payload: dict[str, Any] = {
        "image": encode_image_for_api(image_path),
        "metadata": {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "image_width": DEFAULT_IMAGE_SIZE,
            "image_height": DEFAULT_IMAGE_SIZE,
        },
    }

    monument = monuments.get(monument_id) if monument_id else None
    gps = monument.get("gps") if monument else None
    if use_gps and gps and gps.get("lat") is not None and gps.get("lng") is not None:
        payload["gps"] = {
            "lat": gps["lat"],
            "lon": gps["lng"],
            "accuracy_m": 15.0,
        }

    return PayloadSource(
        image_path=str(image_path),
        monument_guess=monument_id,
        payload=payload,
    )


def validate_response_contract(data: Any) -> bool:
    if not isinstance(data, dict):
        return False
    if set(data.keys()) != RESPONSE_KEYS:
        return False
    if not isinstance(data.get("recognized"), bool):
        return False
    if not isinstance(data.get("confidence"), (int, float)):
        return False

    recognized = data["recognized"]
    if recognized:
        if not isinstance(data.get("label"), str):
            return False
        if not isinstance(data.get("description"), str):
            return False
        if not isinstance(data.get("monument_id"), str):
            return False
        monument_gps = data.get("monument_gps")
        if not isinstance(monument_gps, dict):
            return False
        return isinstance(monument_gps.get("lat"), (int, float)) and isinstance(
            monument_gps.get("lon"), (int, float)
        )

    return (
        data.get("label") is None
        and data.get("description") is None
        and data.get("monument_id") is None
        and data.get("monument_gps") is None
    )


def send_request(
    index: int,
    source: PayloadSource,
    url: str,
    timeout: float,
    start_barrier: threading.Barrier,
) -> RequestResult:
    start_barrier.wait()
    started = time.perf_counter()

    try:
        response = requests.post(url, json=source.payload, timeout=timeout)
        latency_ms = (time.perf_counter() - started) * 1000
    except requests.Timeout as exc:
        return RequestResult(
            index=index,
            image_path=source.image_path,
            status="timeout",
            status_code=None,
            latency_ms=timeout * 1000,
            recognized=None,
            monument_id=None,
            confidence=None,
            contract_valid=False,
            error=str(exc),
            response=None,
        )
    except requests.RequestException as exc:
        latency_ms = (time.perf_counter() - started) * 1000
        return RequestResult(
            index=index,
            image_path=source.image_path,
            status="network_error",
            status_code=None,
            latency_ms=latency_ms,
            recognized=None,
            monument_id=None,
            confidence=None,
            contract_valid=False,
            error=str(exc),
            response=None,
        )

    try:
        data = response.json()
    except ValueError as exc:
        return RequestResult(
            index=index,
            image_path=source.image_path,
            status="invalid_json",
            status_code=response.status_code,
            latency_ms=latency_ms,
            recognized=None,
            monument_id=None,
            confidence=None,
            contract_valid=False,
            error=str(exc),
            response=None,
        )

    contract_valid = validate_response_contract(data)
    if response.ok and contract_valid:
        status = "ok"
    elif response.ok:
        status = "contract_error"
    else:
        status = "http_error"

    return RequestResult(
        index=index,
        image_path=source.image_path,
        status=status,
        status_code=response.status_code,
        latency_ms=latency_ms,
        recognized=data.get("recognized") if isinstance(data, dict) else None,
        monument_id=data.get("monument_id") if isinstance(data, dict) else None,
        confidence=data.get("confidence") if isinstance(data, dict) else None,
        contract_valid=contract_valid,
        error=None if response.ok else json.dumps(data, ensure_ascii=False),
        response=data if isinstance(data, dict) else None,
    )


def percentile(values: list[float], percent: float) -> float:
    if not values:
        return 0.0
    sorted_values = sorted(values)
    index = (len(sorted_values) - 1) * percent
    lower = int(index)
    upper = min(lower + 1, len(sorted_values) - 1)
    weight = index - lower
    return sorted_values[lower] * (1 - weight) + sorted_values[upper] * weight


def print_result_line(result: RequestResult, total: int) -> None:
    code = result.status_code if result.status_code is not None else "-"
    recognized = (
        str(result.recognized).lower() if result.recognized is not None else "null"
    )
    confidence = f"{result.confidence:.2f}" if result.confidence is not None else "null"
    monument_id = result.monument_id if result.monument_id else "null"

    print(
        f"[{result.index}/{total}] {result.status:<15} "
        f"HTTP {code:<3} {result.latency_ms:>8.0f} ms "
        f"recognized={recognized:<5} id={monument_id:<18} conf={confidence}"
    )


def print_summary(results: list[RequestResult], report_path: Path) -> None:
    latencies = [result.latency_ms for result in results if result.status != "timeout"]
    ok_results = [result for result in results if result.status == "ok"]
    http_200_results = [result for result in results if result.status_code == 200]

    print("\nSummary")
    print(f"Total requests      : {len(results)}")
    print(f"Successful HTTP 200 : {len(http_200_results)}")
    print(f"Recognized true     : {sum(result.recognized is True for result in ok_results)}")
    print(f"Recognized false    : {sum(result.recognized is False for result in ok_results)}")
    print(f"HTTP errors         : {sum(result.status == 'http_error' for result in results)}")
    print(f"Timeouts            : {sum(result.status == 'timeout' for result in results)}")
    print(f"Network errors      : {sum(result.status == 'network_error' for result in results)}")
    print(f"Invalid JSON        : {sum(result.status == 'invalid_json' for result in results)}")
    print(
        "Contract violations : "
        f"{sum(result.status == 'contract_error' for result in results)}"
    )

    print("\nLatency")
    if latencies:
        print(f"Min   : {min(latencies):.0f} ms")
        print(f"Max   : {max(latencies):.0f} ms")
        print(f"Mean  : {statistics.mean(latencies):.0f} ms")
        print(f"P50   : {percentile(latencies, 0.50):.0f} ms")
        print(f"P95   : {percentile(latencies, 0.95):.0f} ms")
    else:
        print("No completed request latency available.")

    print(f"\nReport saved to:\n{report_path}")


def write_report(
    report_path: Path,
    args: argparse.Namespace,
    sources: list[PayloadSource],
    results: list[RequestResult],
    total_duration_ms: float,
) -> None:
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "url": args.url,
        "concurrency": args.concurrency,
        "timeout_seconds": args.timeout,
        "image_dir": str(args.image_dir),
        "gps_enabled": args.use_gps,
        "total_duration_ms": total_duration_ms,
        "sources": [
            {
                "image_path": source.image_path,
                "monument_guess": source.monument_guess,
                "has_gps": "gps" in source.payload,
            }
            for source in sources
        ],
        "results": [asdict(result) for result in results],
    }
    with open(report_path, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=2, ensure_ascii=False)


def main() -> int:
    args = parse_args()
    if args.concurrency <= 0:
        raise ValueError("concurrency must be greater than 0")
    if args.timeout <= 0:
        raise ValueError("--timeout must be greater than 0")

    report_path = args.output
    if report_path is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_path = BACKEND_DIR / "logs" / f"stress_{timestamp}.json"

    print("SMART stress test - /recognize")
    print(f"Backend   : {args.url}")

    health_endpoint = health_url(args.url)
    try:
        health_response = requests.get(health_endpoint, timeout=5)
        health_status = "OK" if health_response.ok else f"HTTP {health_response.status_code}"
    except requests.RequestException as exc:
        health_status = f"FAILED ({exc})"
    print(f"Health    : {health_status}")
    if health_status != "OK":
        print("Backend is not healthy. Start it with: python main.py")
        return 1

    monuments = load_monuments()
    image_dir = resolve_image_dir(args.image_dir)

    images = find_images(image_dir)
    if not images:
        print(f"No test images found in {image_dir}")
        return 1

    selected_images = [images[index % len(images)] for index in range(args.concurrency)]
    print(f"Images    : {len(images)} found in {image_dir}")
    print(f"GPS       : {'enabled' if args.use_gps else 'disabled'}")
    print(f"Resize    : {DEFAULT_IMAGE_SIZE}x{DEFAULT_IMAGE_SIZE}")
    print(f"Timeout   : {args.timeout:.0f}s")
    print(f"Requests  : {args.concurrency}")
    print(f"Parallel  : {args.concurrency}")

    print("\nPreparing payloads...")
    sources = [
        build_payload(image_path, image_dir, monuments, args.use_gps)
        for image_path in selected_images
    ]
    print(f"{len(sources)} payloads ready")
    print("Starting simultaneous batch...\n")

    start_barrier = threading.Barrier(args.concurrency)
    results: list[RequestResult] = []
    batch_started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.concurrency) as executor:
        futures = [
            executor.submit(
                send_request,
                index,
                source,
                args.url,
                args.timeout,
                start_barrier,
            )
            for index, source in enumerate(sources, start=1)
        ]

        for future in as_completed(futures):
            result = future.result()
            results.append(result)
            print_result_line(result, args.concurrency)

    total_duration_ms = (time.perf_counter() - batch_started) * 1000
    results.sort(key=lambda result: result.index)

    if args.sample_responses > 0:
        print("\nSample responses")
        for result in results[: args.sample_responses]:
            print(f"\nRequest {result.index} - {Path(result.image_path).name}")
            print(json.dumps(result.response or {"error": result.error}, indent=2, ensure_ascii=False))

    write_report(report_path, args, sources, results, total_duration_ms)
    print_summary(results, report_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
