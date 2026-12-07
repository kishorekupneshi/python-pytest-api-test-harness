import json
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.error import HTTPError
from urllib.request import Request, urlopen


@dataclass
class ApiResponse:
    status_code: int
    body: Dict[str, Any]
    headers: Dict[str, str]


TransportFn = Callable[[str, str, Optional[Dict[str, Any]], Dict[str, str]], Tuple[int, Dict[str, Any], Dict[str, str]]]


# Default HTTP transport using Python standard library urllib
def default_http_transport(
    method: str,
    url: str,
    payload: Optional[Dict[str, Any]],
    headers: Dict[str, str],
) -> Tuple[int, Dict[str, Any], Dict[str, str]]:
    encoded_body = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = Request(url=url, data=encoded_body, headers=headers, method=method.upper())
    try:
        with urlopen(request, timeout=5.0) as resp:
            raw_text = resp.read().decode("utf-8")
            parsed = json.loads(raw_text) if raw_text else {}
            resp_headers = {k.lower(): v for k, v in resp.headers.items()}
            code = getattr(resp, "status", None) or resp.getcode()
            return int(code), parsed, resp_headers
    except HTTPError as exc:
        raw_err = exc.read().decode("utf-8", errors="replace")
        try:
            parsed_err = json.loads(raw_err) if raw_err else {}
        except json.JSONDecodeError:
            parsed_err = {"raw": raw_err}
        err_headers = {k.lower(): v for k, v in (exc.headers.items() if exc.headers else [])}
        return int(exc.code), parsed_err, err_headers


class OrdersApiClient:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        transport: Optional[TransportFn] = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.transport = transport or default_http_transport

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def create_order(self, item_sku: str, quantity: int, currency: str = "USD") -> ApiResponse:
        if not item_sku.strip():
            raise ValueError("item_sku cannot be empty.")
        if quantity <= 0:
            raise ValueError("quantity must be greater than zero.")

        url = f"{self.base_url}/v1/orders"
        payload = {"item_sku": item_sku.strip(), "quantity": quantity, "currency": currency}
        status, body, headers = self.transport("POST", url, payload, self._headers())
        return ApiResponse(status_code=status, body=body, headers=headers)

    def get_order(self, order_id: str) -> ApiResponse:
        url = f"{self.base_url}/v1/orders/{order_id}"
        status, body, headers = self.transport("GET", url, None, self._headers())
        return ApiResponse(status_code=status, body=body, headers=headers)


# Verify required keys and types exist in API JSON payloads before asserting business fields
def validate_required_fields(payload: Dict[str, Any], required_types: Dict[str, type]) -> List[str]:
    errors: List[str] = []
    for field_name, expected_type in required_types.items():
        if field_name not in payload:
            errors.append(f"Missing required field '{field_name}'.")
        elif not isinstance(payload[field_name], expected_type):
            actual_type = type(payload[field_name]).__name__
            errors.append(
                f"Field '{field_name}' expected {expected_type.__name__}, got {actual_type}."
            )
    return errors
