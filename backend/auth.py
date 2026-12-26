
import secrets
import hashlib
import json

from fastapi import (
    APIRouter,
    HTTPException,
    Depends
)
from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials
)
from pydantic import BaseModel, Field
from sqlalchemy import text

from database import engine


router = APIRouter()
security = HTTPBearer()


# User profile request model
class UserProfile(BaseModel):
    diet: str = Field(
        ...,
        pattern="^(veg|jain|eggetarian|nonveg)$"
    )
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(..., min_length=1)
    budget: float = Field(default=500, gt=0)


# Create a new user and generate authentication token
@router.post("/api/eval/token")
def create_user_token(profile: UserProfile):

    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    try:
        with engine.begin() as conn:
            result = conn.execute(
                text("""
                    INSERT INTO users
                    (diet, allergens, city, budget, auth_token_hash)
                    VALUES
                    (:diet, CAST(:allergens AS jsonb),
                     :city, :budget, :token_hash)
                    RETURNING id
                """),
                {
                    "diet": profile.diet,
                    "allergens": json.dumps(profile.allergens),
                    "city": profile.city.strip(),
                    "budget": profile.budget,
                    "token_hash": token_hash
                }
            )

            user_id = result.scalar_one()

        return {
            "message": "User created successfully",
            "user_id": str(user_id),
            "token": token
        }

    except Exception as error:
        print("Auth error:", error)

        raise HTTPException(
            status_code=500,
            detail="Unable to create user"
        )


# Authenticate user using Bearer token
def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):

    token = credentials.credentials
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    with engine.connect() as conn:
        user = conn.execute(
            text("""
                SELECT id, diet, allergens, city, budget
                FROM users
                WHERE auth_token_hash = :token_hash
            """),
            {"token_hash": token_hash}
        ).mappings().first()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid authentication token"
        )

    return dict(user)
