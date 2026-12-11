import hashlib
from pathlib import Path
import boto3
from botocore.config import Config
from ..config import settings


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def client(public=False):
    c = settings()
    return boto3.client(
        "s3",
        endpoint_url=(c.s3_public_endpoint if public else "") or c.s3_endpoint or None,
        region_name=c.s3_region,
        aws_access_key_id=c.s3_access_key or None,
        aws_secret_access_key=c.s3_secret_key or None,
        config=Config(
            signature_version="s3v4",
            retries={"max_attempts": 3},
            s3={"addressing_style": "path" if c.s3_endpoint or c.s3_public_endpoint else "auto"},
        ),
    )


def store(account, path, mime):
    sha = digest(path)
    obj = f"{account}/{sha}{Path(path).suffix.lower()}"
    client().upload_file(str(path), settings().s3_bucket, obj, ExtraArgs={"ContentType": mime})
    version = client().head_object(Bucket=settings().s3_bucket, Key=obj).get("VersionId")
    return {
        "object": obj,
        "sha256": sha,
        "bytes": Path(path).stat().st_size,
        "mime": mime,
        **({"version_id": version} if version and version != "null" else {}),
    }


def download(asset, path):
    client().download_file(
        settings().s3_bucket,
        asset["object"],
        str(path),
        ExtraArgs={"VersionId": asset["version_id"]} if asset.get("version_id") else {},
    )
    if digest(path) != asset["sha256"]:
        raise ValueError("Asset digest mismatch")
    return path


def signed(obj, seconds=900, version=None):
    return client(True).generate_presigned_url(
        "get_object",
        Params={"Bucket": settings().s3_bucket, "Key": obj, **({"VersionId": version} if version else {})},
        ExpiresIn=seconds,
    )


def verified_url(asset):
    args = {"Bucket": settings().s3_bucket, "Key": asset["object"]}
    if asset.get("version_id"):
        args["VersionId"] = asset["version_id"]
    body = client().get_object(**args)["Body"]
    h = hashlib.sha256()
    try:
        for chunk in body.iter_chunks(chunk_size=1024 * 1024):
            h.update(chunk)
    finally:
        body.close()
    if h.hexdigest() != asset["sha256"]:
        raise ValueError("Master changed after quality review")
    return signed(asset["object"], 3600, asset.get("version_id"))
