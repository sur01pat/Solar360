
from pathlib import Path
from typing import Any
from uuid import UUID

import boto3
from jinja2 import Environment, FileSystemLoader, select_autoescape
from weasyprint import HTML

from app.core.config import settings

BACKEND_ROOT = Path(__file__).resolve().parents[3]
TEMPLATE_DIRECTORY = BACKEND_ROOT / "templates" / "proposals"

DISCLAIMER = (
    "This proposal contains indicative estimates only and does not "
    "constitute a guarantee of system performance, energy generation, "
    "or government subsidy eligibility."
)


def generate_proposal_pdf(
    proposal: Any,
    line_items: list[Any],
    tenant: Any,
    customer: Any,
    site: Any,
) -> tuple[str, str]:
    """Render a proposal PDF, upload it to S3 and return its key and URL."""

    environment = Environment(
        loader=FileSystemLoader(str(TEMPLATE_DIRECTORY)),
        autoescape=select_autoescape(["html", "xml"]),
    )

    template = environment.get_template("proposal.html")

    html_content = template.render(
        proposal=proposal,
        line_items=line_items,
        tenant=tenant,
        customer=customer,
        site=site,
        disclaimer=DISCLAIMER,
    )

    pdf_bytes = HTML(
        string=html_content,
        base_url=str(TEMPLATE_DIRECTORY),
    ).write_pdf()

    tenant_id = UUID(str(proposal.tenant_id))
    proposal_id = UUID(str(proposal.id))

    s3_key = (
        f"tenants/{tenant_id}/proposals/"
        f"{proposal_id}/v{proposal.version}.pdf"
    )

    s3_client = boto3.client(
        "s3",
        region_name=settings.aws_region,
    )

    s3_client.put_object(
        Bucket=settings.s3_bucket_name,
        Key=s3_key,
        Body=pdf_bytes,
        ContentType="application/pdf",
    )

    download_url = s3_client.generate_presigned_url(
        "get_object",
        Params={
            "Bucket": settings.s3_bucket_name,
            "Key": s3_key,
        },
        ExpiresIn=3600,
    )

    return s3_key, download_url
