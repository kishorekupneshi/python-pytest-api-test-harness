# Python PyTest-Style API Test Harness

A structured REST API testing harness and contract validator built with Python's standard library (`unittest`, `subTest`, schema validation, mock HTTP transport, and JUnit XML output).

## What This Project Covers

- **API Client Abstraction:** Encapsulating endpoints, auth headers, and payload validation inside `OrdersApiClient`.
- **Schema & Contract Checks:** Validating required response keys and data types before running business assertions.
- **Parameterized Scenarios & JUnit XML:** Running multi-case test matrices via `subTest` and exporting JUnit XML reports for CI pipelines.

## Commands

```bash
python -m unittest discover -s tests -v
python tests/test_orders_api.py --junit test-results.xml