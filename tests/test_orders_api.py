import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from api_harness.client import OrdersApiClient, validate_required_fields


class FakeOrdersTransport:
    def __init__(self) -> None:
        self.orders: Dict[str, Dict[str, Any]] = {}
        self.last_headers: Dict[str, str] = {}
        self.counter = 100

    def __call__(
        self,
        method: str,
        url: str,
        payload: Optional[Dict[str, Any]],
        headers: Dict[str, str],
    ) -> Tuple[int, Dict[str, Any], Dict[str, str]]:
        self.last_headers = headers

        if headers.get("Authorization") != "Bearer valid-test-token":
            return 401, {"error": "unauthorized"}, {"content-type": "application/json"}

        if method == "POST" and url.endswith("/v1/orders"):
            self.counter += 1
            order_id = f"ord_{self.counter}"
            record = {
                "order_id": order_id,
                "item_sku": payload["item_sku"] if payload else "",
                "quantity": payload["quantity"] if payload else 0,
                "currency": payload["currency"] if payload else "USD",
                "status": "CREATED",
            }
            self.orders[order_id] = record
            return 201, record, {"content-type": "application/json"}

        if method == "GET" and "/v1/orders/" in url:
            order_id = url.rsplit("/", 1)[-1]
            if order_id not in self.orders:
                return 404, {"error": "not_found", "order_id": order_id}, {"content-type": "application/json"}
            return 200, self.orders[order_id], {"content-type": "application/json"}

        return 400, {"error": "bad_request"}, {"content-type": "application/json"}


class TestOrdersApiHarness(unittest.TestCase):
    def setUp(self) -> None:
        self.transport = FakeOrdersTransport()
        self.client = OrdersApiClient(
            base_url="https://api.example.test",
            api_key="valid-test-token",
            transport=self.transport,
        )

    def test_create_and_fetch_order_contract(self) -> None:
        created = self.client.create_order(item_sku="SKU-BOOK-01", quantity=2, currency="USD")
        self.assertEqual(created.status_code, 201)

        schema_errors = validate_required_fields(
            created.body,
            {
                "order_id": str,
                "item_sku": str,
                "quantity": int,
                "currency": str,
                "status": str,
            },
        )
        self.assertEqual(schema_errors, [])
        self.assertEqual(self.transport.last_headers.get("Authorization"), "Bearer valid-test-token")

        fetched = self.client.get_order(created.body["order_id"])
        self.assertEqual(fetched.status_code, 200)
        self.assertEqual(fetched.body["item_sku"], "SKU-BOOK-01")
        self.assertEqual(fetched.body["quantity"], 2)

    def test_parameterized_order_quantities(self) -> None:
        cases = [
            ("SKU-PEN-1", 1, "USD", 201),
            ("SKU-DESK-9", 5, "EUR", 201),
            ("SKU-LAMP-2", 12, "GBP", 201),
        ]
        for sku, qty, currency, expected_status in cases:
            with self.subTest(sku=sku, qty=qty, currency=currency):
                resp = self.client.create_order(item_sku=sku, quantity=qty, currency=currency)
                self.assertEqual(resp.status_code, expected_status)
                self.assertEqual(resp.body["quantity"], qty)
                self.assertEqual(resp.body["currency"], currency)

    def test_unauthorized_and_missing_order_responses(self) -> None:
        bad_client = OrdersApiClient(
            base_url="https://api.example.test",
            api_key="invalid-token",
            transport=self.transport,
        )
        unauth = bad_client.get_order("ord_101")
        self.assertEqual(unauth.status_code, 401)

        missing = self.client.get_order("ord_999")
        self.assertEqual(missing.status_code, 404)

    def test_invalid_inputs_raise_value_error(self) -> None:
        with self.assertRaises(ValueError):
            self.client.create_order(item_sku="", quantity=1)
        with self.assertRaises(ValueError):
            self.client.create_order(item_sku="SKU-1", quantity=0)


# Emit a standard JUnit XML summary file for CI pipelines
def write_junit_xml(result: unittest.TestResult, output_path: Path) -> None:
    suite = ET.Element(
        "testsuite",
        attrib={
            "name": "OrdersApiHarness",
            "tests": str(result.testsRun),
            "failures": str(len(result.failures)),
            "errors": str(len(result.errors)),
        },
    )
    for test_case, _ in result.failures:
        case_el = ET.SubElement(suite, "testcase", attrib={"name": str(test_case)})
        ET.SubElement(case_el, "failure", attrib={"message": "Assertion failed"})
    for test_case, _ in result.errors:
        case_el = ET.SubElement(suite, "testcase", attrib={"name": str(test_case)})
        ET.SubElement(case_el, "error", attrib={"message": "Execution error"})

    tree = ET.ElementTree(suite)
    tree.write(output_path, encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    junit_out: Optional[Path] = None
    filtered_argv = [sys.argv[0]]
    idx = 1
    while idx < len(sys.argv):
        if sys.argv[idx] == "--junit" and idx + 1 < len(sys.argv):
            junit_out = Path(sys.argv[idx + 1])
            idx += 2
        else:
            filtered_argv.append(sys.argv[idx])
            idx += 1

    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(TestOrdersApiHarness)
    runner = unittest.TextTestRunner(verbosity=2)
    test_result = runner.run(suite)

    if junit_out is not None:
        write_junit_xml(test_result, junit_out)

    sys.exit(0 if test_result.wasSuccessful() else 1)
