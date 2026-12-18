"""Describe the actual session protocol and sanitized validation errors."""

from typing import Any

from fastapi import FastAPI


class RetailAPI(FastAPI):
    def openapi(self) -> dict[str, Any]:
        if self.openapi_schema is not None:
            return self.openapi_schema
        doc = super().openapi()
        doc["components"]["securitySchemes"] = {
            "Session": {"type": "apiKey", "in": "cookie", "name": "retailops_session"},
            "Csrf": {"type": "apiKey", "in": "header", "name": "x-csrf-token"},
        }
        error = {
            "type": "object",
            "properties": {
                "detail": {
                    "type": "object",
                    "properties": {"code": {"type": "string"}, "detail": {"type": "string"}},
                }
            },
        }
        for path, operations in doc["paths"].items():
            for method, operation in operations.items():
                responses = operation["responses"]
                if path.startswith(("/api/v1/", "/pipelines/")) and path not in {
                    "/api/v1/auth/login",
                    "/api/v1/auth/demo",
                }:
                    auth: dict[str, list[str]] = {"Session": []}
                    if method != "get":
                        auth["Csrf"] = []
                    operation["security"] = [auth]
                    responses["401"] = {"description": "Login required"}
                    responses["403"] = {"description": "Role, origin, demo or CSRF restriction"}
                if "422" in responses:
                    responses["422"] = {
                        "description": "Invalid input",
                        "content": {
                            "application/json": {
                                "schema": error,
                                "example": {
                                    "detail": {
                                        "code": "invalid_input",
                                        "detail": "check request fields and values",
                                    }
                                },
                            }
                        },
                    }
                if path.endswith("/export") or path == "/metrics":
                    media = "text/csv" if path.endswith("/export") else "text/plain"
                    responses["200"]["content"] = {media: {"schema": {"type": "string"}}}
        return doc
