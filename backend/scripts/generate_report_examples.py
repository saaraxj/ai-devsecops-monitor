"""Capture actual local measurements and render PDF review images.

Run from backend: python -m scripts.generate_report_examples --output-dir data/report-review
No Gemini request is made; no synthetic measurement or AI conclusion is inserted.
"""

import argparse
import base64
import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import psutil
import pypdfium2 as pdfium
from fastapi.testclient import TestClient
from PIL import Image

from app.agents.config import AgentConfig
from app.core.config import Settings
from app.main import create_app
from app.reporting.config import ReportConfig


def wait_report(client, identifier):
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        result = client.get(f"/api/reports/{identifier}").json()
        if result["status"] in {"completed", "error", "interrupted"}:
            if result["status"] != "completed":
                raise RuntimeError("Example generation did not complete")
            return result
        time.sleep(0.05)
    raise TimeoutError("Example report timed out")


def review_pdf(content, directory, name, emit_images):
    path = directory / f"{name}.pdf"
    path.write_bytes(content)
    images, outside = [], 0
    document = pdfium.PdfDocument(content)
    try:
        for index in range(len(document)):
            page = document[index]
            try:
                image = page.render(scale=1.4).to_pil().convert("RGB")
                image.save(directory / f"{name}-page-{index + 1:02}.png")
                text = page.get_textpage()
                try:
                    for character in range(text.count_chars()):
                        left, bottom, right, top = text.get_charbox(character)
                        if (
                            right > left
                            and top > bottom
                            and (left < 44 or right > 568 or bottom < 15 or top > 780)
                        ):
                            outside += 1
                finally:
                    text.close()
                image.thumbnail((390, 520))
                images.append(image.copy())
            finally:
                page.close()
        rows = (len(images) + 1) // 2
        contact = Image.new("RGB", (816, rows * 550), "#dfe7ec")
        for index, image in enumerate(images):
            contact.paste(image, (12 + (index % 2) * 408, 12 + (index // 2) * 550))
        contact.save(directory / f"{name}-contact-sheet.png")
        if emit_images:
            # Chunked, public CI-generated review images; never print evidence or credentials.
            for suffix in ("page-01", "contact-sheet"):
                encoded = base64.b64encode(
                    (directory / f"{name}-{suffix}.png").read_bytes()
                ).decode("ascii")
                print(f"REPORT_IMAGE_BEGIN {name}-{suffix}", flush=True)
                for start in range(0, len(encoded), 6000):
                    print(encoded[start : start + 6000], flush=True)
                print("REPORT_IMAGE_END", flush=True)
        if outside:
            raise AssertionError(f"PDF has {outside} glyphs outside the page's text bounds")
        return {"pages": len(document), "glyphs_outside_bounds": outside}
    finally:
        document.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("data/report-review"))
    parser.add_argument("--seconds", type=float, default=4)
    parser.add_argument("--emit-review-images", action="store_true")
    args = parser.parse_args()
    if not 2 <= args.seconds <= 30:
        parser.error("--seconds must be between 2 and 30")
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
    directory = args.output_dir / stamp
    directory.mkdir(parents=True, exist_ok=False)
    settings = Settings(
        "sqlite:///" + (directory.resolve() / "review.db").as_posix(), ("http://localhost:5173",)
    )
    config = ReportConfig(automatic=False, use_ai=False)
    manifest = {
        "source": "Actual local psutil measurements, no AI provider request",
        "reports": {},
        "database": "review.db",
    }
    with TestClient(create_app(settings, AgentConfig(), report_config=config)) as client:
        process = client.post(
            "/api/sessions",
            json={
                "pid": os.getpid(),
                "process_create_time": psutil.Process().create_time(),
                "sample_interval_seconds": 0.2,
            },
        )
        process.raise_for_status()
        system = client.post("/api/system/sessions", json={"sample_interval_seconds": 0.2})
        system.raise_for_status()
        sessions = {
            "application": ("process", "/api/sessions", process.json()["id"]),
            "system": ("system", "/api/system/sessions", system.json()["id"]),
        }
        end = time.monotonic() + args.seconds
        while time.monotonic() < end:
            # Small, bounded real work while actual collectors sample this process/host.
            sum(value * value for value in range(30000))
            time.sleep(0.01)
        for _name, (_mode, prefix, identifier) in sessions.items():
            client.post(f"{prefix}/{identifier}/stop").raise_for_status()
        for name, (mode, _, identifier) in sessions.items():
            queued = client.post(
                "/api/reports", json={"mode": mode, "session_id": identifier, "use_ai": False}
            )
            queued.raise_for_status()
            report = wait_report(client, queued.json()["id"])
            preview = client.get(f"/api/reports/{report['id']}/preview").json()
            pdf = client.get(f"/api/reports/{report['id']}/pdf")
            pdf.raise_for_status()
            review = review_pdf(pdf.content, directory, name, args.emit_review_images)
            export = client.get(f"/api/reports/{report['id']}/csv")
            export.raise_for_status()
            (directory / f"{name}.csv").write_bytes(export.content)
            manifest["reports"][name] = {
                **review,
                "report_id": report["id"],
                "session_id": identifier,
                "sample_count": preview["snapshot"]["summary"]["sample_count"],
                "cpu_mean": preview["snapshot"]["summary"]["metrics"]["cpu_percent"]["mean"],
                "ai_status": preview["snapshot"]["investigation"]["status"],
            }
    (directory / "layout-review.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Review files: {directory}", flush=True)
    print(json.dumps(manifest, indent=2), flush=True)


if __name__ == "__main__":
    main()
