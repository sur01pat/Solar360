
import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, EmailStr

BACKEND_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND_ROOT / ".env")

RUNNING_IN_DOCKER = (
    os.getenv("RUNNING_IN_DOCKER", "").lower() == "true"
)


class Settings(BaseModel):
    database_url_admin: str
    database_url_app: str
    database_url_registration: str
    cognito_region: str
    cognito_user_pool_id: str
    cognito_client_id: str
    ses_from_email: EmailStr
    registration_otp_secret: str
    frontend_base_url: str
    aws_region: str = "us-east-1"
    s3_bucket_name: str = "solar360-assets-688533750486-us-east-1-an"

    @classmethod
    def from_environment(cls) -> "Settings":
        if RUNNING_IN_DOCKER:
            admin_url = os.environ["DATABASE_URL_ADMIN"]
            app_url = os.environ["DATABASE_URL_APP"]
            registration_url = os.environ["DATABASE_URL_REGISTRATION"]
        else:
            admin_url = os.getenv(
                "DATABASE_URL_ADMIN_LOCAL",
                os.environ["DATABASE_URL_ADMIN"],
            )
            app_url = os.getenv(
                "DATABASE_URL_APP_LOCAL",
                os.environ["DATABASE_URL_APP"],
            )
            registration_url = os.getenv(
                "DATABASE_URL_REGISTRATION_LOCAL",
                os.environ["DATABASE_URL_REGISTRATION"],
            )

        return cls(
            database_url_admin=admin_url,
            database_url_app=app_url,
            database_url_registration=registration_url,
            cognito_region=os.environ["COGNITO_REGION"],
            cognito_user_pool_id=os.environ["COGNITO_USER_POOL_ID"],
            cognito_client_id=os.environ["COGNITO_CLIENT_ID"],
            ses_from_email=os.environ["SES_FROM_EMAIL"],
            registration_otp_secret=os.environ["REGISTRATION_OTP_SECRET"],
            frontend_base_url=os.environ["FRONTEND_BASE_URL"],
            aws_region=os.getenv(
                "AWS_DEFAULT_REGION",
                os.getenv("AWS_REGION", "us-east-1"),
            ),
            s3_bucket_name=os.getenv(
                "S3_BUCKET_NAME",
                "solar360-assets-688533750486-us-east-1-an",
            ),
        )

    @property
    def cognito_issuer(self) -> str:
        return (
            f"https://cognito-idp.{self.cognito_region}.amazonaws.com/"
            f"{self.cognito_user_pool_id}"
        )

    @property
    def cognito_jwks_url(self) -> str:
        return f"{self.cognito_issuer}/.well-known/jwks.json"


settings = Settings.from_environment()

