"""Run an end-to-end walkthrough against the seeded demo shop."""
import argparse
from decimal import Decimal, InvalidOperation
import json
import sys
import urllib.error
import urllib.request

DEMO_HOST = "demo.localhost"
DEMO_EMAIL = "manager@demo.localhost"
DEMO_PASSWORD = "demo-only-password"
PRODUCT_NAME = "Widget"
UNIT_PRICE = Decimal("10.00")


def fail(expected, got):
    print(f"Expected: {expected}\nGot: {got}", file=sys.stderr)
    sys.exit(1)


def parse_decimal(value, label):
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        fail(f"a decimal {label}", repr(value))


def request_json(base_url, method, path, payload=None, token=None):
    headers = {"Host": DEMO_HOST}
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"

    request = urllib.request.Request(
        f"{base_url}{path}",
        data=data,
        headers=headers,
        method=method,
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            status = response.status
            raw = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        status = exc.code
        raw = exc.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError):
        print(f"Could not reach the server at {base_url}.", file=sys.stderr)
        sys.exit(1)

    try:
        return status, json.loads(raw)
    except ValueError:
        return status, raw


def print_step(method, path, status, detail):
    print(f"{method} {path}  {status}  {detail}")


def safe_error(data):
    if isinstance(data, dict):
        return {k: v for k, v in data.items() if k != "token"}
    return data


def main():
    parser = argparse.ArgumentParser(description="Walk through the demo POS API.")
    parser.add_argument(
        "--url",
        default="http://127.0.0.1:8000",
        help="Base URL of the running server (default: http://127.0.0.1:8000)",
    )
    args = parser.parse_args()
    base_url = args.url.rstrip("/")

    # 1. Log in as the demo manager.
    login_path = "/tenuser/login/"
    status, data = request_json(
        base_url,
        "POST",
        login_path,
        {"email": DEMO_EMAIL, "password": DEMO_PASSWORD},
    )
    if status != 200 or not isinstance(data, dict) or data.get("role") != "Manager":
        fail("200 with role Manager", f"{status} {safe_error(data)}")
    token_pair = data.get("token")
    token = token_pair.get("access") if isinstance(token_pair, dict) else None
    if not token:
        fail("200 with an access token", "200 without an access token")
    print_step("POST", login_path, status, "role Manager")

    # 2. Find the product and the manager's user id.
    product_path = f"/seller/products/{PRODUCT_NAME}/"
    status, product = request_json(base_url, "GET", product_path, token=token)
    if status != 200 or not isinstance(product, dict):
        fail(f"200 with product {PRODUCT_NAME}", f"{status} {product}")
    initial_stock = product.get("current_stock")
    if (
        not isinstance(initial_stock, int)
        or isinstance(initial_stock, bool)
        or initial_stock < 3
    ):
        print(
            f"{PRODUCT_NAME} stock must be at least 3 to run the walkthrough (got {initial_stock!r}).",
            file=sys.stderr,
        )
        sys.exit(1)
    product_id = product.get("id")
    if product_id is None:
        fail("product id", product)
    print_step("GET", product_path, status, f"stock {initial_stock}")

    users_path = "/tenuser/tenantusers/"
    status, users = request_json(base_url, "GET", users_path, token=token)
    if status != 200 or not isinstance(users, list):
        fail("200 with a list of users", f"{status} {users}")
    manager = next(
        (u for u in users if isinstance(u, dict) and u.get("email") == DEMO_EMAIL),
        None,
    )
    if not manager or manager.get("id") is None:
        fail(f"user with email {DEMO_EMAIL}", users)
    manager_id = manager["id"]
    print_step("GET", users_path, status, f"manager id {manager_id}")

    # 3. Record the baseline summary report.
    report_path = "/seller/reports/summary/"
    status, report = request_json(base_url, "GET", report_path, token=token)
    if status != 200 or not isinstance(report, dict):
        fail("200 with sales summary report", f"{status} {report}")
    base_orders = report.get("orders_count")
    if not isinstance(base_orders, int) or isinstance(base_orders, bool):
        fail("an integer orders_count", repr(base_orders))
    base_revenue = parse_decimal(report.get("revenue"), "revenue")
    print_step("GET", report_path, status, f"orders {base_orders}, revenue {base_revenue:.2f}")

    # 4. Sell all but one unit, sending a bogus total_amount.
    quantity = initial_stock - 1
    expected_total = (Decimal(quantity) * UNIT_PRICE).quantize(Decimal("0.01"))
    orders_path = "/seller/orders/"
    order_payload = {
        "seller": manager_id,
        "status": "completed",
        "items": [{"product_id": product_id, "quantity": quantity}],
        "total_amount": "0.01",
    }
    status, order = request_json(base_url, "POST", orders_path, order_payload, token=token)
    if status != 201 or not isinstance(order, dict):
        fail("201 with created order", f"{status} {order}")
    server_total = parse_decimal(order.get("total_amount"), "total_amount")
    if server_total != expected_total or server_total == Decimal("0.01"):
        fail(f"total_amount {expected_total:.2f}", f"{server_total:.2f}")
    order_id = order.get("id")
    if order_id is None:
        fail("created order id", order)
    print_step("POST", orders_path, status, f"total {server_total:.2f} (the request said 0.01)")

    # 5. Repeating the order must fail for lack of stock.
    expected_msg = f"Not enough stock for {PRODUCT_NAME}"
    status, body = request_json(base_url, "POST", orders_path, order_payload, token=token)
    detail = body.get("detail", body) if isinstance(body, dict) else body
    if status != 400 or expected_msg not in str(detail):
        fail(f"400 containing {expected_msg!r}", f"{status} {body}")
    print_step("POST", orders_path, status, expected_msg)

    # 6. Verify remaining stock and updated report.
    status, product = request_json(base_url, "GET", product_path, token=token)
    if status != 200 or not isinstance(product, dict) or product.get("current_stock") != 1:
        fail("200 with stock 1", f"{status} {product}")
    print_step("GET", product_path, status, "stock 1")

    expected_orders = base_orders + 1
    expected_revenue = (base_revenue + expected_total).quantize(Decimal("0.01"))
    status, report = request_json(base_url, "GET", report_path, token=token)
    if status != 200 or not isinstance(report, dict):
        fail("200 with sales summary report", f"{status} {report}")
    got_orders = report.get("orders_count")
    got_revenue = parse_decimal(report.get("revenue"), "revenue")
    if got_orders != expected_orders or got_revenue != expected_revenue:
        fail(
            f"orders {expected_orders}, revenue {expected_revenue:.2f}",
            f"orders {got_orders}, revenue {got_revenue:.2f}",
        )
    print_step("GET", report_path, status, f"orders {got_orders}, revenue {got_revenue:.2f}")

    # 7. Cancel the order.
    order_path = f"/seller/orders/{order_id}/"
    status, cancelled = request_json(
        base_url, "PATCH", order_path, {"status": "cancelled"}, token=token
    )
    if status != 200 or not isinstance(cancelled, dict) or cancelled.get("status") != "cancelled":
        fail("200 with status cancelled", f"{status} {cancelled}")
    print_step("PATCH", order_path, status, "status cancelled")

    # 8. Verify stock and report are back to their starting values.
    status, product = request_json(base_url, "GET", product_path, token=token)
    if (
        status != 200
        or not isinstance(product, dict)
        or product.get("current_stock") != initial_stock
    ):
        fail(f"200 with stock {initial_stock}", f"{status} {product}")
    print_step("GET", product_path, status, f"stock {initial_stock}")

    status, report = request_json(base_url, "GET", report_path, token=token)
    if status != 200 or not isinstance(report, dict):
        fail("200 with sales summary report", f"{status} {report}")
    got_orders = report.get("orders_count")
    got_revenue = parse_decimal(report.get("revenue"), "revenue")
    if got_orders != base_orders or got_revenue != base_revenue:
        fail(
            f"orders {base_orders}, revenue {base_revenue:.2f}",
            f"orders {got_orders}, revenue {got_revenue:.2f}",
        )
    print_step("GET", report_path, status, f"orders {got_orders}, revenue {got_revenue:.2f}")

    # 9. Cancelling a cancelled order must be refused.
    expected_msg = "A cancelled order cannot be changed."
    status, body = request_json(
        base_url, "PATCH", order_path, {"status": "cancelled"}, token=token
    )
    status_errors = body.get("status", body) if isinstance(body, dict) else body
    if status != 400 or expected_msg not in str(status_errors):
        fail(f"400 containing {expected_msg!r}", f"{status} {body}")
    print_step("PATCH", order_path, status, expected_msg)

    return 0


if __name__ == "__main__":
    sys.exit(main())
