"""Mocked unit tests for src/fetch_tricount.py."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import requests

from src.fetch_tricount import (
    BASE_URL,
    FALLBACK_USER_AGENTS,
    USER_AGENT,
    TricountAPIError,
    TricountFetchError,
    _create_anonymous_session,
    _fetch_registry_with_pagination,
    _generate_rsa_public_key_pem,
    _request_json,
    extract_public_key,
    fetch_tricount_data,
    main,
    summarize_schema,
)


def _mock_response(
    status_code: int = 200,
    json_data: Any = None,
    *,
    text: str = "",
    json_error: Exception | None = None,
) -> MagicMock:
    """Build a mock requests.Response object."""
    resp = MagicMock()
    resp.status_code = status_code
    resp.text = text
    if json_error is not None:
        resp.json.side_effect = json_error
    else:
        resp.json.return_value = json_data
    return resp


class TestExtractPublicKey(unittest.TestCase):
    """Tests for extract_public_key URL parsing and validation."""

    def test_accepts_raw_key_and_common_url_forms(self) -> None:
        """Verify direct keys, path-based Tricount URLs, and query token URLs."""
        cases = [
            ("AbCdEf123456", "AbCdEf123456"),
            ("  AbCdEf123456  ", "AbCdEf123456"),
            ("https://tricount.com/AbCdEf123456", "AbCdEf123456"),
            ("http://www.tricount.com/es/s/AbCdEf123456/", "AbCdEf123456"),
            ("tricount.com/en/AbCdEf123456", "AbCdEf123456"),
            (
                "https://tricount.com/s/ignored?public_identifier_token=TokenFromQuery99",
                "TokenFromQuery99",
            ),
            (
                "https://api.tricount.bunq.com/v1/registry?public_identifier_token=QueryOnlyKey",
                "QueryOnlyKey",
            ),
        ]
        for raw_input, expected in cases:
            with self.subTest(raw_input=raw_input):
                self.assertEqual(extract_public_key(raw_input), expected)

    def test_rejects_empty_reserved_or_malformed_inputs(self) -> None:
        """Verify invalid or incomplete inputs raise ValueError."""
        invalid_cases = [
            "",
            "   ",
            "https://tricount.com/",
            "https://tricount.com/es",
            "https://tricount.com/s/",
            "https://tricount.com/en/",
            "bad key with spaces",
            "https://tricount.com/key with space",
        ]
        for raw_input in invalid_cases:
            with self.subTest(raw_input=raw_input):
                with self.assertRaises(ValueError):
                    extract_public_key(raw_input)


class TestAnonymousSessionAndUserAgentFallback(unittest.TestCase):
    """Tests for bunq anonymous session creation, RSA key helper, and HTTP 422 fallback."""

    def test_generate_rsa_public_key_pem_format(self) -> None:
        """Verify generated RSA key is a valid PEM-encoded SubjectPublicKeyInfo block."""
        pem = _generate_rsa_public_key_pem()
        self.assertTrue(pem.startswith("-----BEGIN PUBLIC KEY-----\n"))
        self.assertTrue(pem.strip().endswith("-----END PUBLIC KEY-----"))

    @patch("src.fetch_tricount._generate_rsa_public_key_pem", return_value="-----BEGIN PUBLIC KEY-----\nFAKE\n-----END PUBLIC KEY-----\n")
    def test_create_anonymous_session_success_first_attempt(self, _mock_pem: MagicMock) -> None:
        """Verify first-attempt session creation returns token, user_id, and default User-Agent."""
        session = MagicMock(spec=requests.Session)
        session.request.return_value = _mock_response(
            200,
            {
                "Response": [
                    {"Token": {"token": "tok_abc123"}},
                    {"UserPerson": {"id": 4242}},
                ]
            },
        )

        token, user_id, accepted_ua = _create_anonymous_session(
            session,
            "install-uuid-1",
            timeout=(5.0, 10.0),
        )

        self.assertEqual(token, "tok_abc123")
        self.assertEqual(user_id, 4242)
        self.assertEqual(accepted_ua, USER_AGENT)
        self.assertEqual(session.request.call_count, 1)

        call_kwargs = session.request.call_args.kwargs
        self.assertEqual(call_kwargs["method"], "POST")
        self.assertEqual(call_kwargs["url"], f"{BASE_URL}/v1/session-registry-installation")
        self.assertEqual(call_kwargs["headers"]["User-Agent"], USER_AGENT)
        self.assertEqual(call_kwargs["headers"]["app-id"], "install-uuid-1")
        self.assertEqual(call_kwargs["json"]["app_installation_uuid"], "install-uuid-1")

    @patch("src.fetch_tricount._generate_rsa_public_key_pem", return_value="FAKE_PEM")
    def test_create_anonymous_session_retries_on_http_422_fallback(self, _mock_pem: MagicMock) -> None:
        """Verify HTTP 422 triggers fallback to the next User-Agent candidate."""
        self.assertGreaterEqual(len(FALLBACK_USER_AGENTS), 2)
        session = MagicMock(spec=requests.Session)
        session.request.side_effect = [
            _mock_response(
                422,
                {
                    "Error": [
                        {"error_description": "App version outdated"},
                    ]
                },
            ),
            _mock_response(
                200,
                {
                    "Response": [
                        {"Token": {"token": "tok_fallback"}},
                        {"UserCompany": {"id": 9001}},
                    ]
                },
            ),
        ]

        token, user_id, accepted_ua = _create_anonymous_session(
            session,
            "install-uuid-2",
            timeout=10.0,
        )

        self.assertEqual(token, "tok_fallback")
        self.assertEqual(user_id, 9001)
        self.assertEqual(accepted_ua, FALLBACK_USER_AGENTS[1])
        self.assertEqual(session.request.call_count, 2)
        tried_uas = [
            call.kwargs["headers"]["User-Agent"]
            for call in session.request.call_args_list
        ]
        self.assertEqual(tried_uas, [FALLBACK_USER_AGENTS[0], FALLBACK_USER_AGENTS[1]])

    @patch("src.fetch_tricount._generate_rsa_public_key_pem", return_value="FAKE_PEM")
    def test_create_anonymous_session_raises_when_all_422_candidates_fail(self, _mock_pem: MagicMock) -> None:
        """Verify TricountAPIError(422) is raised after exhausting all fallback User-Agents."""
        session = MagicMock(spec=requests.Session)
        session.request.return_value = _mock_response(
            422,
            {
                "Error": [
                    {"error_description_translated": "Versión no soportada"},
                ]
            },
        )

        with self.assertRaises(TricountAPIError) as ctx:
            _create_anonymous_session(session, "install-uuid-3", timeout=10.0)

        self.assertEqual(ctx.exception.status_code, 422)
        self.assertEqual(ctx.exception.api_messages, ["Versión no soportada"])
        self.assertEqual(session.request.call_count, len(FALLBACK_USER_AGENTS))

    @patch("src.fetch_tricount._generate_rsa_public_key_pem", return_value="FAKE_PEM")
    def test_create_anonymous_session_does_not_retry_non_422_or_explicit_ua(self, _mock_pem: MagicMock) -> None:
        """Verify non-422 errors fail immediately and explicit/env User-Agent disables fallback."""
        session_500 = MagicMock(spec=requests.Session)
        session_500.request.return_value = _mock_response(500, text="Internal Error", json_error=ValueError("bad"))

        with self.assertRaises(TricountAPIError) as ctx_500:
            _create_anonymous_session(session_500, "install-uuid-4", timeout=10.0)
        self.assertEqual(ctx_500.exception.status_code, 500)
        self.assertEqual(session_500.request.call_count, 1)

        session_explicit = MagicMock(spec=requests.Session)
        session_explicit.request.return_value = _mock_response(
            422,
            {"Error": [{"error_description": "Rejected custom UA"}]},
        )
        with self.assertRaises(TricountAPIError):
            _create_anonymous_session(
                session_explicit,
                "install-uuid-5",
                timeout=10.0,
                user_agent="custom.ua:1.0",
            )
        self.assertEqual(session_explicit.request.call_count, 1)
        self.assertEqual(
            session_explicit.request.call_args.kwargs["headers"]["User-Agent"],
            "custom.ua:1.0",
        )

        session_env = MagicMock(spec=requests.Session)
        session_env.request.return_value = _mock_response(
            200,
            {"Response": [{"Token": {"token": "tok_env"}}, {"UserApiKey": {"id": 7}}]},
        )
        with patch.dict(os.environ, {"TRICOUNT_USER_AGENT": "env.ua:2.0"}):
            _, _, accepted_ua = _create_anonymous_session(session_env, "install-uuid-6", timeout=10.0)
        self.assertEqual(accepted_ua, "env.ua:2.0")

    @patch("src.fetch_tricount._generate_rsa_public_key_pem", return_value="FAKE_PEM")
    def test_create_anonymous_session_missing_fields_and_network_errors(self, _mock_pem: MagicMock) -> None:
        """Verify incomplete payloads raise TricountAPIError and network errors raise TricountFetchError."""
        session_incomplete = MagicMock(spec=requests.Session)
        session_incomplete.request.return_value = _mock_response(200, {"Response": [{"Token": {"token": "only_tok"}}]})
        with self.assertRaises(TricountAPIError):
            _create_anonymous_session(session_incomplete, "install-uuid-7", timeout=10.0)

        for exc in (
            requests.Timeout("timed out"),
            requests.ConnectionError("dns failed"),
            requests.RequestException("generic network error"),
        ):
            with self.subTest(exc=type(exc).__name__):
                session_net = MagicMock(spec=requests.Session)
                session_net.request.side_effect = exc
                with self.assertRaises(TricountFetchError):
                    _create_anonymous_session(session_net, "install-uuid-8", timeout=10.0)


class TestPaginatedFetchAndErrors(unittest.TestCase):
    """Tests for registry pagination, deduplication, fallback endpoint, and error handling."""

    def test_paginated_fetch_merges_and_deduplicates_level1_and_level2(self) -> None:
        """Verify Level 1 older_url pagination and Level 2 /registry-entry fallback merge without duplicates."""
        session = MagicMock(spec=requests.Session)

        page1 = {
            "Response": [
                {
                    "Registry": {
                        "id": 55,
                        "currency": "EUR",
                        "memberships": [],
                        "all_registry_entry": [
                            {"RegistryEntry": {"id": 1, "uuid": "u1", "description": "Entry 1"}},
                            {"RegistryEntry": {"id": 2, "uuid": "u2", "description": "Entry 2"}},
                        ],
                    }
                }
            ],
            "Pagination": {"older_url": "/v1/user/9/registry?older_id=2"},
        }
        page2 = {
            "Response": [
                {
                    "Registry": {
                        "id": 55,
                        "all_registry_entry": [
                            {"RegistryEntry": {"id": 2, "uuid": "u2", "description": "Duplicate Entry 2"}},
                            {"RegistryEntry": {"id": 3, "uuid": "u3", "description": "Entry 3"}},
                        ],
                    }
                }
            ],
            "Pagination": {"older_url": None},
        }
        fallback_page1 = {
            "Response": [
                {"RegistryEntry": {"id": 3, "uuid": "u3", "description": "Duplicate Entry 3"}},
                {"RegistryEntry": {"id": 4, "uuid": "u4", "description": "Entry 4"}},
            ],
            "Pagination": {"older_url": "/v1/user/9/registry/55/registry-entry?older_id=4"},
        }
        fallback_page2 = {
            "Response": [
                {"RegistryEntry": {"id": 5, "uuid": "u5", "description": "Entry 5"}},
            ],
            "Pagination": {"older_url": None},
        }

        session.request.side_effect = [
            _mock_response(200, page1),
            _mock_response(200, page2),
            _mock_response(200, fallback_page1),
            _mock_response(200, fallback_page2),
        ]

        result = _fetch_registry_with_pagination(
            session,
            user_id=9,
            public_key="PublicKey123",
            app_installation_id="install-1",
            session_token="sess-tok",
            timeout=10.0,
        )

        entries = result["Response"][0]["Registry"]["all_registry_entry"]
        entry_ids = [item["RegistryEntry"]["id"] for item in entries]
        self.assertEqual(entry_ids, [1, 2, 3, 4, 5])
        self.assertEqual(session.request.call_count, 4)

    def test_level2_fallback_ignores_403_and_propagates_500(self) -> None:
        """Verify optional /registry-entry endpoint ignores 400-405 but raises on 500."""
        base_payload = {
            "Response": [
                {
                    "Registry": {
                        "id": 77,
                        "currency": "EUR",
                        "all_registry_entry": [
                            {"RegistryEntry": {"id": 10, "uuid": "u10"}},
                        ],
                    }
                }
            ],
            "Pagination": {"older_url": None},
        }

        session_403 = MagicMock(spec=requests.Session)
        session_403.request.side_effect = [
            _mock_response(200, json.loads(json.dumps(base_payload))),
            _mock_response(403, {"Error": [{"error_description": "Forbidden"}]}),
        ]
        res = _fetch_registry_with_pagination(
            session_403,
            user_id=1,
            public_key="Key403",
            app_installation_id="install-2",
            session_token="tok",
            timeout=10.0,
        )
        self.assertEqual(len(res["Response"][0]["Registry"]["all_registry_entry"]), 1)

        session_500 = MagicMock(spec=requests.Session)
        session_500.request.side_effect = [
            _mock_response(200, json.loads(json.dumps(base_payload))),
            _mock_response(500, {"Error": [{"error_description": "Server failure"}]}),
        ]
        with self.assertRaises(TricountFetchError):
            _fetch_registry_with_pagination(
                session_500,
                user_id=1,
                public_key="Key500",
                app_installation_id="install-3",
                session_token="tok",
                timeout=10.0,
            )

    def test_missing_registry_object_and_non_dict_json_raise_fetch_error(self) -> None:
        """Verify empty Response or non-object JSON raises TricountAPIError (TricountFetchError)."""
        session_empty = MagicMock(spec=requests.Session)
        session_empty.request.return_value = _mock_response(200, {"Response": []})
        with self.assertRaises(TricountFetchError):
            _fetch_registry_with_pagination(
                session_empty,
                user_id=1,
                public_key="MissingKey",
                app_installation_id="install-4",
                session_token="tok",
                timeout=10.0,
            )

        session_list = MagicMock(spec=requests.Session)
        session_list.request.return_value = _mock_response(200, ["unexpected", "list"])
        with self.assertRaises(TricountAPIError):
            _fetch_registry_with_pagination(
                session_list,
                user_id=1,
                public_key="BadJsonKey",
                app_installation_id="install-5",
                session_token="tok",
                timeout=10.0,
            )

    @patch("src.fetch_tricount._generate_rsa_public_key_pem", return_value="FAKE_PEM")
    @patch("src.fetch_tricount.requests.Session")
    def test_fetch_tricount_data_writes_output_json_file(
        self,
        mock_session_cls: MagicMock,
        _mock_pem: MagicMock,
    ) -> None:
        """Verify fetch_tricount_data writes the downloaded payload to disk and returns it."""
        mock_session = MagicMock()
        mock_session_cls.return_value.__enter__.return_value = mock_session

        mock_session.request.side_effect = [
            _mock_response(
                200,
                {"Response": [{"Token": {"token": "tok_e2e"}}, {"UserPerson": {"id": 12}}]},
            ),
            _mock_response(
                200,
                {
                    "Response": [
                        {
                            "Registry": {
                                "id": 88,
                                "title": "Viaje",
                                "currency": "EUR",
                                "memberships": [],
                                "all_registry_entry": [
                                    {"RegistryEntry": {"id": 1, "uuid": "u1"}}
                                ],
                            }
                        }
                    ],
                    "Pagination": {"older_url": None},
                },
            ),
            _mock_response(404, {"Error": [{"error_description": "Not found"}]}),
        ]

        with tempfile.TemporaryDirectory() as tmp_dir:
            out_path = Path(tmp_dir) / "nested" / "raw.json"
            payload = fetch_tricount_data("https://tricount.com/PublicE2EKey", output_path=out_path)
            self.assertTrue(out_path.exists())
            saved = json.loads(out_path.read_text(encoding="utf-8"))

        self.assertEqual(saved, payload)
        self.assertEqual(saved["Response"][0]["Registry"]["id"], 88)


class TestSummarizeSchemaPrivacyAndCli(unittest.TestCase):
    """Tests for summarize_schema privacy guarantees and --inspect-only CLI."""

    def _build_sensitive_payload(self) -> dict[str, Any]:
        return {
            "Response": [
                {
                    "Registry": {
                        "id": 999,
                        "title": "SENSITIVE_TITLE_CUENTA_SECRETA",
                        "currency": "EUR",
                        "status": "ACTIVE",
                        "created": "2025-01-10 08:15:30.000000",
                        "memberships": [
                            {
                                "RegistryMembershipNonUser": {
                                    "id": 101,
                                    "status": "ACTIVE",
                                    "alias": {
                                        "display_name": "SENSITIVE_NAME_ALEJANDRO",
                                    },
                                }
                            },
                            {
                                "RegistryMembershipUser": {
                                    "id": 102,
                                    "status": "ACTIVE",
                                    "alias": {
                                        "display_name": "SENSITIVE_NAME_MARIA",
                                    },
                                }
                            },
                        ],
                        "all_registry_entry": [
                            {
                                "RegistryEntry": {
                                    "id": 5001,
                                    "description": "SENSITIVE_DESC_ANILLO_COMPROMISO",
                                    "status": "ACTIVE",
                                    "type": "NORMAL",
                                    "type_transaction": "NORMAL",
                                    "category": "FOOD_AND_DRINK",
                                    "date": "2026-03-14 21:30:00.000000",
                                    "created": "2026-03-15 09:00:00.000000",
                                    "amount": {
                                        "value": "-487.63",
                                        "currency": "EUR",
                                    },
                                    "membership_owned": {
                                        "RegistryMembershipNonUser": {
                                            "alias": {
                                                "display_name": "SENSITIVE_NAME_ALEJANDRO",
                                            }
                                        }
                                    },
                                    "allocations": [
                                        {
                                            "type": "RATIO",
                                            "share_ratio": 1,
                                            "amount": {
                                                "value": "-243.82",
                                                "currency": "EUR",
                                            },
                                        }
                                    ],
                                }
                            },
                            {
                                "RegistryEntry": {
                                    "id": 5002,
                                    "description": "SENSITIVE_DESC_IBAN_ES991234",
                                    "status": "ACTIVE",
                                    "type": "NORMAL",
                                    "type_transaction": "BALANCE",
                                    "category": "OTHER",
                                    "date": "2026-07-22 14:45:00.000000",
                                    "amount": {
                                        "value": "-19.95",
                                        "currency": "EUR",
                                    },
                                }
                            },
                        ],
                    }
                }
            ],
            "Pagination": {"older_url": None, "newer_url": "/v1/newer"},
        }

    def test_summarize_schema_never_leaks_sensitive_values(self) -> None:
        """Verify descriptions, participant names, titles, and exact amounts never appear in summary."""
        raw_payload = self._build_sensitive_payload()
        summary = summarize_schema(raw_payload)
        serialized = json.dumps(summary, ensure_ascii=False)

        self.assertEqual(summary["currency"], "EUR")
        self.assertEqual(summary["membership_count"], 2)
        self.assertEqual(summary["entry_count"], 2)
        self.assertEqual(summary["pagination_has_values"], {"older_url": False, "newer_url": True})
        self.assertIn("FOOD_AND_DRINK", summary["safe_categorical_values"]["Registry.all_registry_entry[].RegistryEntry.category"])
        self.assertEqual(
            summary["date_fields"]["Registry.all_registry_entry[].RegistryEntry.date"],
            {
                "non_null_count": 2,
                "patterns": ["0000-00-00 00:00:00.000000"],
                "year_range": [2026, 2026],
            },
        )

        forbidden_leaks = (
            "SENSITIVE_TITLE_CUENTA_SECRETA",
            "SENSITIVE_NAME_ALEJANDRO",
            "SENSITIVE_NAME_MARIA",
            "SENSITIVE_DESC_ANILLO_COMPROMISO",
            "SENSITIVE_DESC_IBAN_ES991234",
            "-487.63",
            "487.63",
            "-243.82",
            "243.82",
            "-19.95",
            "19.95",
            "2026-03-14",
            "2026-07-22",
        )
        for secret in forbidden_leaks:
            self.assertNotIn(secret, serialized, msg=f"Leaked sensitive token in schema summary: {secret}")

    def test_cli_inspect_only_outputs_anonymized_json_and_handles_missing_file(self) -> None:
        """Verify --inspect-only CLI mode prints safe summary JSON and exits cleanly."""
        raw_payload = self._build_sensitive_payload()

        with tempfile.TemporaryDirectory() as tmp_dir:
            sample_path = Path(tmp_dir) / "raw_tricount.json"
            sample_path.write_text(json.dumps(raw_payload, ensure_ascii=False), encoding="utf-8")

            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
                exit_code = main(["--inspect-only", "--output", str(sample_path)])

            self.assertEqual(exit_code, 0, msg=stderr_buf.getvalue())
            output_text = stdout_buf.getvalue()
            parsed = json.loads(output_text)
            self.assertEqual(parsed["entry_count"], 2)
            self.assertEqual(parsed["membership_count"], 2)
            self.assertNotIn("SENSITIVE_", output_text)
            self.assertNotIn("487.63", output_text)

            missing_path = Path(tmp_dir) / "does_not_exist.json"
            err_buf = io.StringIO()
            with redirect_stderr(err_buf):
                missing_exit = main(["--inspect-only", "--output", str(missing_path)])
            self.assertEqual(missing_exit, 1)
            self.assertIn("no existe", err_buf.getvalue())

    def test_cli_lang_en_help_and_missing_file_error(self) -> None:
        """Verify --lang en localizes argparse help text and missing-file errors."""
        help_buf = io.StringIO()
        with redirect_stdout(help_buf), self.assertRaises(SystemExit) as ctx:
            main(["--lang", "en", "--help"])
        self.assertEqual(ctx.exception.code, 0)
        help_text = help_buf.getvalue()
        self.assertIn("Download raw JSON from a public Tricount", help_text)
        self.assertIn("Inspect the existing JSON file", help_text)
        self.assertNotIn("Descarga el JSON crudo", help_text)

        with tempfile.TemporaryDirectory() as tmp_dir:
            missing_path = Path(tmp_dir) / "missing.json"
            err_buf = io.StringIO()
            with redirect_stderr(err_buf):
                exit_code = main(["--inspect-only", "--lang", "en", "--output", str(missing_path)])
            self.assertEqual(exit_code, 1)
            self.assertIn("does not exist", err_buf.getvalue())
            self.assertNotIn("no existe", err_buf.getvalue())

    def test_english_validation_and_http_error_messages(self) -> None:
        """Verify extract_public_key and _request_json return English error text when lang='en'."""
        with self.assertRaises(ValueError) as empty_ctx:
            extract_public_key("   ", lang="en")
        self.assertIn("cannot be empty", str(empty_ctx.exception))

        with self.assertRaises(ValueError) as reserved_ctx:
            extract_public_key("https://tricount.com/en/", lang="en")
        self.assertIn("does not contain the Tricount public key", str(reserved_ctx.exception))

        mock_session = MagicMock()
        mock_session.request.return_value = _mock_response(status_code=502, text="")
        with self.assertRaises(TricountAPIError) as api_ctx:
            _request_json(
                mock_session,
                "GET",
                f"{BASE_URL}/v1/example",
                headers={},
                timeout=5.0,
                lang="en",
            )
        self.assertIn("The Tricount API returned HTTP 502", str(api_ctx.exception))
        self.assertIn("HTTP error with no details", str(api_ctx.exception))

        mock_session.request.side_effect = requests.Timeout("timed out")
        with self.assertRaises(TricountFetchError) as timeout_ctx:
            _request_json(
                mock_session,
                "GET",
                f"{BASE_URL}/v1/example",
                headers={},
                timeout=5.0,
                lang="en",
            )
        self.assertIn("Connection timed out", str(timeout_ctx.exception))


if __name__ == "__main__":
    unittest.main()
