"""Policy-conscious public job-source connectors for JobPilot.

Only documented/public endpoints are fetched. Generic career pages are stored as
manual-review sources unless a supported ATS connector can be identified.
"""
from __future__ import annotations

import hashlib
import html
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse, urljoin

import httpx


@dataclass
class NormalizedJob:
    external_id: str
    title: str
    company: str = ""
    location: str = ""
    workplace_type: str = "unspecified"
    employment_type: str = ""
    description: str = ""
    apply_url: str = ""
    published_at: datetime | None = None
    raw: dict[str, Any] | None = None

    @property
    def content_hash(self) -> str:
        value = "|".join((self.title, self.company, self.location, self.description, self.apply_url))
        return hashlib.sha256(value.encode("utf-8")).hexdigest()


class ConnectorError(Exception):
    pass


def _text(value: Any) -> str:
    if isinstance(value, list):
        return ", ".join(str(x) for x in value if x)
    return html.unescape(re.sub(r"<[^>]+>", " ", str(value or ""))).strip()


def _date(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value / 1000 if value > 10**11 else value, timezone.utc)
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (ValueError, TypeError, OverflowError):
        return None


class BaseConnector:
    connector_type = "base"

    async def fetch(self, config: dict[str, Any]) -> list[NormalizedJob]:
        raise NotImplementedError


class GreenhouseConnector(BaseConnector):
    connector_type = "greenhouse"

    async def fetch(self, config: dict[str, Any]) -> list[NormalizedJob]:
        board = str(config.get("board_token", "")).strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,120}", board):
            raise ConnectorError("A valid Greenhouse board_token is required.")
        url = f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true"
        async with httpx.AsyncClient(timeout=20, follow_redirects=False) as client:
            response = await client.get(url, headers={"User-Agent": "JobPilot/0.3 (+open-source job aggregator)"})
            response.raise_for_status()
            payload = response.json()
        jobs = []
        for item in payload.get("jobs", []):
            location = (item.get("location") or {}).get("name", "")
            jobs.append(NormalizedJob(
                external_id=str(item.get("id", "")), title=_text(item.get("title")),
                company=_text(config.get("company")), location=_text(location),
                description=_text(item.get("content")), apply_url=item.get("absolute_url", ""),
                published_at=_date(item.get("updated_at")), raw=item,
            ))
        return jobs


class LeverConnector(BaseConnector):
    connector_type = "lever"

    async def fetch(self, config: dict[str, Any]) -> list[NormalizedJob]:
        site = str(config.get("site", "")).strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,120}", site):
            raise ConnectorError("A valid Lever site slug is required.")
        url = f"https://api.lever.co/v0/postings/{site}?mode=json"
        async with httpx.AsyncClient(timeout=20, follow_redirects=False) as client:
            response = await client.get(url, headers={"User-Agent": "JobPilot/0.3"})
            response.raise_for_status()
            payload = response.json()
        jobs = []
        for item in payload if isinstance(payload, list) else []:
            categories = item.get("categories") or {}
            jobs.append(NormalizedJob(
                external_id=str(item.get("id", "")), title=_text(item.get("text")),
                company=_text(config.get("company")),
                location=_text(categories.get("location")),
                workplace_type="remote" if "remote" in _text(categories.get("workplaceType")).lower() else "unspecified",
                employment_type=_text(categories.get("commitment")),
                description=_text(item.get("descriptionPlain") or item.get("description")),
                apply_url=item.get("hostedUrl") or item.get("applyUrl", ""),
                published_at=_date(item.get("createdAt")), raw=item,
            ))
        return jobs


class WorkdayConnector(BaseConnector):
    """Workday CXS public jobs endpoint; employer tenant/site are required."""
    connector_type = "workday"

    async def fetch(self, config: dict[str, Any]) -> list[NormalizedJob]:
        host = str(config.get("host", "")).strip().lower()
        tenant = str(config.get("tenant", "")).strip()
        site = str(config.get("site", "")).strip()
        if not host or not re.fullmatch(r"[a-z0-9.-]+", host) or not (host == "myworkdayjobs.com" or host.endswith(".myworkdayjobs.com")):
            raise ConnectorError("Workday host must be an employer's *.myworkdayjobs.com hostname.")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", tenant) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", site):
            raise ConnectorError("Workday tenant and site are required.")
        url = f"https://{host}/wday/cxs/{tenant}/{site}/jobs"
        jobs, offset = [], 0
        async with httpx.AsyncClient(timeout=20, follow_redirects=False) as client:
            for _ in range(10):
                response = await client.post(url, json={"limit": 20, "offset": offset, "searchText": ""}, headers={"User-Agent": "JobPilot/0.3", "Content-Type": "application/json"})
                response.raise_for_status()
                payload = response.json()
                postings = payload.get("jobPostings", [])
                for item in postings:
                    external_id = str(item.get("externalPath") or item.get("bulletFields") or item.get("title") or "")
                    apply_url = urljoin(f"https://{host}", item.get("externalPath", ""))
                    jobs.append(NormalizedJob(
                        external_id=external_id, title=_text(item.get("title")),
                        company=_text(config.get("company")),
                        location=_text(item.get("locationsText") or item.get("location")),
                        description=_text(item.get("description")),
                        apply_url=apply_url, raw=item,
                    ))
                total = int(payload.get("total", len(jobs)))
                offset += len(postings)
                if not postings or offset >= total:
                    break
        return jobs


CONNECTORS = {
    "greenhouse": GreenhouseConnector(),
    "lever": LeverConnector(),
    "workday": WorkdayConnector(),
}


def detect_connector(url: str) -> tuple[str | None, dict[str, str]]:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    parts = [p for p in parsed.path.split("/") if p]
    if host.endswith("greenhouse.io") and len(parts) >= 1:
        return "greenhouse", {"board_token": parts[0]}
    if host.endswith("lever.co") and len(parts) >= 1:
        return "lever", {"site": parts[0]}
    if host.endswith("myworkdayjobs.com"):
        # Workday URLs do not reliably expose tenant/site mapping in every deployment.
        return None, {"host": host}
    return None, {}
