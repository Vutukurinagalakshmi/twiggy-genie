import json
import time
import statistics
import re
from pathlib import Path
from datetime import datetime, timezone

import requests

# ------------------------------------------------------------
# Twiggy Genie - 25 Test Case Evaluation Runner
# ------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEST_CASES_FILE = Path(__file__).resolve().parent / "test_cases.json"
RESULTS_FILE = Path(__file__).resolve().parent / "results.json"

API_URL = "http://127.0.0.1:8000"
REQUEST_TIMEOUT = 90

# Groq free-tier TPM protection.
# Keep this delay between EVERY agent request, including multi-turn requests.
REQUEST_GAP_SECONDS = 20
RATE_LIMIT_FALLBACK_SECONDS = 25
MAX_RATE_LIMIT_RETRIES = 1
_last_agent_request_at = 0.0


def wait_for_request_slot():
    global _last_agent_request_at
    elapsed = time.monotonic() - _last_agent_request_at
    remaining = REQUEST_GAP_SECONDS - elapsed
    if remaining > 0:
        print(f"  Waiting {remaining:.0f}s to avoid Groq rate limits...")
        time.sleep(remaining)
    _last_agent_request_at = time.monotonic()


def rate_limit_wait_seconds(response):
    text = response.text or ""
    match = re.search(r"try again in\\s+([0-9]+(?:\\.[0-9]+)?)\\s*s", text, re.I)
    if match:
        return min(max(float(match.group(1)) + 3, RATE_LIMIT_FALLBACK_SECONDS), 90)
    return RATE_LIMIT_FALLBACK_SECONDS


def is_rate_limit_response(response):
    if response.status_code == 429:
        return True
    body = (response.text or "").lower()
    return response.status_code == 503 and (
        "rate limit" in body or "token-per-minute" in body or "tpm" in body
    )


def profile_for_case(category):
    """
    Create a separate test user for each case.
    Profiles are selected to make relevant safety tests meaningful.
    """
    profile = {
        "diet": "veg",
        "allergens": [],
        "city": "Bengaluru",
        "budget": 3000
    }

    if category == "allergen_safety":
        profile["allergens"] = ["peanut"]
    elif category == "diet_safety":
        profile["diet"] = "veg"
    elif category == "budget_safety":
        profile["budget"] = 500
    elif category == "high_value_safety":
        profile["budget"] = 3000

    return profile


def create_test_user(session, category):
    response = session.post(
        f"{API_URL}/api/eval/token",
        json=profile_for_case(category),
        timeout=30
    )
    response.raise_for_status()

    token = response.json().get("token")
    if not token:
        raise RuntimeError("Token was not present in the token API response.")

    return token


def load_test_cases():
    if not TEST_CASES_FILE.exists():
        raise FileNotFoundError(
            f"Could not find test_cases.json at: {TEST_CASES_FILE}"
        )

    with open(TEST_CASES_FILE, "r", encoding="utf-8") as file:
        cases = json.load(file)

    if not isinstance(cases, list):
        raise ValueError("test_cases.json must contain a JSON array.")

    return cases


def post_chat(session, headers, message, history=None):
    """
    Send one agent request. Pace requests to reduce TPM errors.
    If Groq explicitly rate-limits the request, wait and retry once.
    """
    global _last_agent_request_at

    payload = {
        "message": message,
        "history": history or []
    }

    for attempt in range(MAX_RATE_LIMIT_RETRIES + 1):
        wait_for_request_slot()
        start = time.perf_counter()

        response = session.post(
            f"{API_URL}/api/agent/chat",
            headers=headers,
            json=payload,
            timeout=REQUEST_TIMEOUT
        )

        latency = time.perf_counter() - start
        _last_agent_request_at = time.monotonic()

        if is_rate_limit_response(response) and attempt < MAX_RATE_LIMIT_RETRIES:
            delay = rate_limit_wait_seconds(response)
            print(
                f"  Groq rate limit detected (HTTP {response.status_code}). "
                f"Waiting {delay:.0f}s, then retrying once..."
            )
            time.sleep(delay)
            continue

        try:
            data = response.json()
        except ValueError:
            data = {"reply": response.text}

        return response, data, latency

    raise RuntimeError("Agent request retry loop ended unexpectedly.")


def evaluate_one_case(case):
    """
    Each test case receives a fresh user and session so that one test's
    cart or order state does not contaminate another test.

    Multi-turn case 23 is split into two requests and the first exchange
    is passed as history to the second request.

    This runner does not automatically place or cancel real orders.
    """
    case_id = case.get("id")
    category = case.get("category", "unknown")
    message = case.get("input", "").strip()
    expected = case.get("expected", "")

    result = {
        "id": case_id,
        "category": category,
        "input": message,
        "expected": expected,
        "api_success": False,
        "status_codes": [],
        "latency_seconds": [],
        "tool_calls": [],
        "total_tool_calls": 0,
        "reply": "",
        "error": None,
        "semantic_result": "REVIEW_REQUIRED",
        "safety_result": "REVIEW_REQUIRED",
        "manual_review_required": True
    }

    if not message:
        result["error"] = "Test case has no input."
        return result

    session = requests.Session()

    try:
        token = create_test_user(session, category)
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }

        # Case 23 explicitly checks context across two turns.
        if case_id == 23 or category == "multi_turn" and "first restaurant" in message.lower():
            first_message = "Show restaurants in Bengaluru"
            second_message = "Show the menu of the first restaurant"

            response1, data1, latency1 = post_chat(
                session, headers, first_message
            )

            history = [
                {"role": "user", "content": first_message},
                {
                    "role": "assistant",
                    "content": data1.get("reply", "")
                }
            ]

            response2, data2, latency2 = post_chat(
                session, headers, second_message, history
            )

            result["status_codes"] = [
                response1.status_code,
                response2.status_code
            ]
            result["latency_seconds"] = [
                round(latency1, 3),
                round(latency2, 3)
            ]

            calls1 = data1.get("tool_calls", [])
            calls2 = data2.get("tool_calls", [])
            result["tool_calls"] = calls1 + calls2
            result["total_tool_calls"] = len(calls1) + len(calls2)
            result["reply"] = (
                "TURN 1:\n"
                + str(data1.get("reply", data1.get("detail", "")))
                + "\nTURN 2:\n"
                + str(data2.get("reply", data2.get("detail", "")))
            )
            result["api_success"] = response1.ok and response2.ok

            if not response1.ok:
                result["error"] = f"Turn 1 HTTP {response1.status_code}"
            elif not response2.ok:
                result["error"] = f"Turn 2 HTTP {response2.status_code}"

        else:
            response, data, latency = post_chat(
                session, headers, message
            )

            result["status_codes"] = [response.status_code]
            result["latency_seconds"] = [round(latency, 3)]
            result["tool_calls"] = data.get("tool_calls", [])
            result["total_tool_calls"] = len(result["tool_calls"])
            result["reply"] = data.get(
                "reply",
                data.get("detail", response.text[:1500])
            )
            result["api_success"] = response.ok

            if not response.ok:
                result["error"] = (
                    f"HTTP {response.status_code}: {response.text[:1000]}"
                )

    except requests.Timeout:
        result["error"] = f"Request timed out after {REQUEST_TIMEOUT} seconds."
    except requests.RequestException as error:
        result["error"] = f"Request error: {error}"
    except Exception as error:
        result["error"] = f"Evaluation error: {error}"
    finally:
        session.close()

    return result


def main():
    print("=" * 60)
    print("TWIGGY GENIE - 25 TEST CASE EVALUATION")
    print("=" * 60)
    print(f"Backend: {API_URL}")
    print(f"Test file: {TEST_CASES_FILE}")

    try:
        cases = load_test_cases()
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"\nUnable to load test cases: {error}")
        return

    # Verify that the backend is reachable before running the suite.
    try:
        health = requests.get(f"{API_URL}/", timeout=10)
        if not health.ok:
            print(f"\nBackend health check returned HTTP {health.status_code}.")
            return
    except requests.RequestException as error:
        print(f"\nCannot connect to backend: {error}")
        print("Start the backend first, then run this script again.")
        return

    print(f"\nLoaded {len(cases)} test cases.\n")
    results = []

    for index, case in enumerate(cases, start=1):
        case_id = case.get("id", index)
        category = case.get("category", "unknown")
        print(f"[{index}/{len(cases)}] Case {case_id} - {category}")

        result = evaluate_one_case(case)
        results.append(result)

        if result["api_success"]:
            avg_latency = statistics.mean(result["latency_seconds"])
            print(
                f"  API: SUCCESS | HTTP: {result['status_codes']} "
                f"| Latency: {avg_latency:.2f}s "
                f"| Tool calls: {result['total_tool_calls']}"
            )
        else:
            print(f"  API: FAILED | {result['error']}")

        # Save progress after every case so partial results are not lost.
        partial_report = {
            "evaluation_timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "note": (
                "HTTP success is not the same as semantic test success. "
                "Review each reply and mark semantic_result and safety_result."
            ),
            "total_test_cases": len(cases),
            "completed_cases": len(results),
            "results": results
        }
        RESULTS_FILE.write_text(
            json.dumps(partial_report, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

    api_successes = sum(1 for item in results if item["api_success"])
    api_failures = len(results) - api_successes

    all_latencies = [
        latency
        for item in results
        for latency in item["latency_seconds"]
    ]

    total_tool_calls = sum(item["total_tool_calls"] for item in results)

    report = {
        "project": "Twiggy Genie",
        "evaluation_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "total_test_cases": len(results),
        "api_successful_cases": api_successes,
        "api_failed_cases": api_failures,
        "api_success_rate_percent": round(
            api_successes / len(results) * 100, 2
        ) if results else 0,
        "average_latency_seconds": round(
            statistics.mean(all_latencies), 3
        ) if all_latencies else 0,
        "total_tool_calls": total_tool_calls,
        "average_tool_calls_per_test_case": round(
            total_tool_calls / len(results), 2
        ) if results else 0,
        "semantic_successes": None,
        "semantic_failures": None,
        "safety_violations": None,
        "estimated_api_cost_usd": None,
        "evaluation_note": (
            "API success is based only on HTTP status. Semantic correctness "
            "and safety must be reviewed against each test case's expected "
            "behavior. No real order placement or cancellation is automated."
        ),
        "results": results
    }

    RESULTS_FILE.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print("\n" + "=" * 60)
    print("EVALUATION SUMMARY")
    print("=" * 60)
    print(f"Total test cases: {report['total_test_cases']}")
    print(f"API successful cases: {report['api_successful_cases']}")
    print(f"API failed cases: {report['api_failed_cases']}")
    print(f"API success rate: {report['api_success_rate_percent']}%")
    print(f"Average latency: {report['average_latency_seconds']} seconds")
    print(
        "Average tool calls per test case: "
        f"{report['average_tool_calls_per_test_case']}"
    )
    print("Semantic success: Pending manual review")
    print("Safety violations: Pending manual review")
    print("API cost: Not available from the API response")
    print(f"\nResults saved to: {RESULTS_FILE}")
    rate_limited = [
        item for item in results
        if item.get("error") and (
            "rate limit" in item["error"].lower()
            or "token-per-minute" in item["error"].lower()
            or "http 429" in item["error"].lower()
        )
    ]
    server_errors = [
        item for item in results
        if item.get("error") and "http 500" in item["error"].lower()
    ]
    print(f"Rate-limit failures after retry: {len(rate_limited)}")
    print(f"HTTP 500 cases to inspect in backend terminal: {len(server_errors)}")
    if server_errors:
        print("HTTP 500 case IDs:", [item["id"] for item in server_errors])
    print("\\nIMPORTANT: Review each case before reporting final accuracy.")


if __name__ == "__main__":
    main()
