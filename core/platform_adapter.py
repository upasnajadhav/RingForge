"""Honest integration layer separating RingForge's local runtime from native Rings platform specs."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List


class RingsPlatformAdapter(ABC):
    """Abstract interface for Ring packaging/publishing targets."""

    @abstractmethod
    def get_status(self) -> Dict[str, Any]:
        """Return connectivity and implementation status."""

    @abstractmethod
    def publish_ring(self, package_bytes: bytes, manifest: Dict[str, Any]) -> Dict[str, Any]:
        """Publish a Ring package to this target."""

    @abstractmethod
    def list_remote_rings(self) -> List[Dict[str, Any]]:
        """List available Rings from this target."""


class LocalPortableAdapter(RingsPlatformAdapter):
    """Working local runtime for RingForge portable ZIP packages (v1.0)."""

    def get_status(self) -> Dict[str, Any]:
        return {
            "adapter": "LocalPortableAdapter",
            "label": "RingForge Local Portable Runtime",
            "status": "CONNECTED",
            "implemented": True,
            "description": (
                "Fully working local workflow packaging, SHA-256 checksum validation, "
                "workspace import/export, permission enforcement, and execution."
            ),
        }

    def publish_ring(self, package_bytes: bytes, manifest: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "success": True,
            "target": "local-download",
            "ring_id": manifest.get("ring_id"),
            "version": manifest.get("version"),
            "size_bytes": len(package_bytes),
            "message": "Packaged locally as a portable .ring.zip archive ready for sharing.",
        }

    def list_remote_rings(self) -> List[Dict[str, Any]]:
        return []


class NativeRingsPlatformAdapter(RingsPlatformAdapter):
    """Placeholder adapter for the official INCURSION / Rings platform.

    No official Rings SDK, starter workflow template, API endpoint, or authentication
    documentation was present in this repository. We intentionally do NOT invent fake
    endpoints or pretend a ZIP archive is a native Rings deployment.
    """

    def get_status(self) -> Dict[str, Any]:
        return {
            "adapter": "NativeRingsPlatformAdapter",
            "label": "Official Native Rings Platform",
            "status": "NOT_CONNECTED",
            "implemented": False,
            "description": (
                "Placeholder only — official Rings SDK, API documentation, and starter "
                "templates are not present in this project. No fake API calls are made."
            ),
            "requirements_to_connect": [
                "Official Rings manifest schema specification",
                "Official Rings CLI or Python SDK package",
                "Platform API endpoint & sandbox authentication token",
                "Starter Ring template repository reference",
            ],
        }

    def publish_ring(self, package_bytes: bytes, manifest: Dict[str, Any]) -> Dict[str, Any]:
        raise NotImplementedError(
            "Native Rings platform publishing is not configured because official Rings "
            "SDK/API specifications were not provided in this repository."
        )

    def list_remote_rings(self) -> List[Dict[str, Any]]:
        raise NotImplementedError(
            "Native Rings platform listing is not configured because official Rings "
            "SDK/API specifications were not provided in this repository."
        )


def get_integration_readiness() -> Dict[str, Any]:
    """Return an honest summary of what is implemented vs. awaiting official platform access."""
    local = LocalPortableAdapter().get_status()
    native = NativeRingsPlatformAdapter().get_status()
    return {
        "local": local,
        "native": native,
        "implemented_capabilities": [
            "Complete local lifecycle: CREATE → CONFIGURE → PACKAGE → SHARE → INSTALL → APPROVE → EXECUTE → AUDIT",
            "Portable ZIP workflow format (.ring.zip) with manifest.json, workflow_config.json, requirements.txt, INSTRUCTIONS.md, and SHA-256 checksums",
            "Zero personal academic files bundled in exported packages",
            "Strict package validation, zip-slip protection, and permission approval before install",
            "Cross-workspace adaptation tested on renamed folder layouts",
            "Platform-independent core modules ready to wrap inside an official Rings adapter",
        ],
        "pending_for_native_platform": native["requirements_to_connect"],
    }
