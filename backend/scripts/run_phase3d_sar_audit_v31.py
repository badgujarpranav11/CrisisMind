"""Runner script for CrisisMind 3.1 Phase 3D Sentinel-1 SAR Catalog & Auth Audit."""

from __future__ import annotations

import json

from backend.services.phase3d_sar_audit_v31 import run_phase3d_sar_audit


def main() -> None:
    res = run_phase3d_sar_audit()
    print(
        json.dumps(
            {
                "scene_count": res["scene_count"],
                "download_status": res["manifest"]["download_status"],
                "unauth_http_status": res["manifest"]["unauthenticated_download_http_status"],
                "preproc_status": res["preproc_audit"]["status"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
