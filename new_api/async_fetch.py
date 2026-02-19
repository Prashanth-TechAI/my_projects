import os
import re
import mimetypes
from typing import Tuple, Optional
import aioboto3
import aiohttp
from aiohttp import ClientTimeout
from urllib.parse import urlparse
from botocore.exceptions import ClientError

_S3_RE = re.compile(r"^s3://(?P<bucket>[^/]+)/(?P<key>.+)$")

async def _fetch_http(url: str, timeout: int = 30, max_bytes: int = 20 * 1024 * 1024) -> Tuple[bytes, str, str]:
    to = ClientTimeout(total=timeout)
    async with aiohttp.ClientSession(timeout=to) as session:
        async with session.get(url) as resp:
            if resp.status != 200:
                raise RuntimeError(f"HTTP fetch failed: {resp.status}")
            ct = resp.headers.get("Content-Type") or "application/octet-stream"
            cl = resp.headers.get("Content-Length")
            if cl and int(cl) > max_bytes:
                raise RuntimeError("Remote file too large")
            data = await resp.read()
            if len(data) > max_bytes:
                raise RuntimeError("Downloaded file too large")
            filename = url.rstrip("/").split("/")[-1] or "download"
            return data, ct, filename

async def _fetch_s3(s3_url: str, region: Optional[str] = None, max_bytes: int = 20 * 1024 * 1024) -> Tuple[bytes, str, str]:
    m = _S3_RE.match(s3_url)
    if not m:
        raise RuntimeError("Invalid s3 URL format. Use s3://bucket/key")
    bucket = m.group("bucket")
    key = m.group("key")
    session = aioboto3.Session()
    async with session.client("s3", region_name=region) as s3:
        obj = await s3.get_object(Bucket=bucket, Key=key)
        ct = obj.get("ContentType") or "application/octet-stream"
        cl = obj.get("ContentLength")
        if cl and int(cl) > max_bytes:
            raise RuntimeError("S3 object too large")
        body = obj["Body"]
        data = await body.read()
        if len(data) > max_bytes:
            raise RuntimeError("S3 object too large after download")
        filename = key.split("/")[-1] or "download"
        if ct == "binary/octet-stream":
            guess, _ = mimetypes.guess_type(filename)
            ct = guess or ct
        return data, ct, filename

async def fetch_image_from_url(url: str, max_bytes: int = 20 * 1024 * 1024) -> Tuple[bytes, str, str]:
    """
    Returns (bytes, content_type, filename).
    Supports:
      - s3://bucket/key (uses aioboto3; region via AWS config/env)
      - http(s)://... (uses aiohttp; also works for S3 pre-signed URLs)
    """
    if url.startswith("s3://"):
        return await _fetch_s3(url, region=os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION"), max_bytes=max_bytes)
    if url.startswith("http://") or url.startswith("https://"):
        return await _fetch_http(url, max_bytes=max_bytes)
    raise RuntimeError("Unsupported URL scheme. Use s3:// or http(s)://")

async def download_s3_file_to_temp(s3_path: str, temp_dir: str = "/tmp") -> str:
    """
    Optional helper: download an S3 object to a local temp file and return its path.
    """
    parsed = urlparse(s3_path)
    if parsed.scheme != "s3":
        raise ValueError("Invalid S3 path. Must start with s3://")
    bucket = parsed.netloc
    key = parsed.path.lstrip("/")
    os.makedirs(temp_dir, exist_ok=True)
    local_path = os.path.join(temp_dir, os.path.basename(key))
    session = aioboto3.Session()
    try:
        async with session.client("s3") as s3:
            await s3.download_file(bucket, key, local_path)
        return local_path
    except ClientError as e:
        raise RuntimeError(f"S3 client error: {e}") from e