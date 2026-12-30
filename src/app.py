"""
High School Management System API

A simple FastAPI application that lets students view activities and staff
manage registrations at Mergington High School.
"""

from dataclasses import dataclass
import hashlib
import json
import os
import secrets
import time
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import RedirectResponse, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

app = FastAPI(title="Mergington High School API",
              description="API for viewing activities and managing registrations")

# Mount the static files directory
current_dir = Path(__file__).parent
app.mount("/static", StaticFiles(directory=os.path.join(Path(__file__).parent,
          "static")), name="static")

USER_ROLES = {"admin", "adviser", "student"}
SESSION_TTL_SECONDS = 3600
bearer_scheme = HTTPBearer(auto_error=False)


def load_users() -> dict[str, dict[str, str]]:
    configured_users = os.getenv("SCHOOL_USERS_JSON")
    if not configured_users:
        return {}

    try:
        users = json.loads(configured_users)
    except json.JSONDecodeError as error:
        raise RuntimeError("SCHOOL_USERS_JSON must contain valid JSON") from error

    if not isinstance(users, dict):
        raise RuntimeError("SCHOOL_USERS_JSON must be a JSON object")

    for username, account in users.items():
        if (
            not isinstance(username, str)
            or not username
            or not isinstance(account, dict)
            or not isinstance(account.get("password"), str)
            or not account["password"]
            or not isinstance(account.get("role"), str)
            or account.get("role") not in USER_ROLES
        ):
            raise RuntimeError(
                "Each configured user needs a username, non-empty password, "
                "and role of admin, adviser, or student"
            )
    return users


users = load_users()


@dataclass(frozen=True)
class UserSession:
    username: str
    role: str
    expires_at: float


active_sessions: dict[str, UserSession] = {}


class LoginRequest(BaseModel):
    username: str
    password: str


def token_key(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def unauthorized():
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required or session expired",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> UserSession:
    if credentials is None:
        raise unauthorized()

    key = token_key(credentials.credentials)
    session = active_sessions.get(key)
    if session is None or session.expires_at <= time.time():
        active_sessions.pop(key, None)
        raise unauthorized()
    return session


def require_roles(*roles: str):
    def check_role(user: UserSession = Depends(get_current_user)) -> UserSession:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your account is not permitted to manage registrations",
            )
        return user

    return check_role


# In-memory activity database
activities = {
    "Chess Club": {
        "description": "Learn strategies and compete in chess tournaments",
        "schedule": "Fridays, 3:30 PM - 5:00 PM",
        "max_participants": 12,
        "participants": ["michael@mergington.edu", "daniel@mergington.edu"]
    },
    "Programming Class": {
        "description": "Learn programming fundamentals and build software projects",
        "schedule": "Tuesdays and Thursdays, 3:30 PM - 4:30 PM",
        "max_participants": 20,
        "participants": ["emma@mergington.edu", "sophia@mergington.edu"]
    },
    "Gym Class": {
        "description": "Physical education and sports activities",
        "schedule": "Mondays, Wednesdays, Fridays, 2:00 PM - 3:00 PM",
        "max_participants": 30,
        "participants": ["john@mergington.edu", "olivia@mergington.edu"]
    },
    "Soccer Team": {
        "description": "Join the school soccer team and compete in matches",
        "schedule": "Tuesdays and Thursdays, 4:00 PM - 5:30 PM",
        "max_participants": 22,
        "participants": ["liam@mergington.edu", "noah@mergington.edu"]
    },
    "Basketball Team": {
        "description": "Practice and play basketball with the school team",
        "schedule": "Wednesdays and Fridays, 3:30 PM - 5:00 PM",
        "max_participants": 15,
        "participants": ["ava@mergington.edu", "mia@mergington.edu"]
    },
    "Art Club": {
        "description": "Explore your creativity through painting and drawing",
        "schedule": "Thursdays, 3:30 PM - 5:00 PM",
        "max_participants": 15,
        "participants": ["amelia@mergington.edu", "harper@mergington.edu"]
    },
    "Drama Club": {
        "description": "Act, direct, and produce plays and performances",
        "schedule": "Mondays and Wednesdays, 4:00 PM - 5:30 PM",
        "max_participants": 20,
        "participants": ["ella@mergington.edu", "scarlett@mergington.edu"]
    },
    "Math Club": {
        "description": "Solve challenging problems and participate in math competitions",
        "schedule": "Tuesdays, 3:30 PM - 4:30 PM",
        "max_participants": 10,
        "participants": ["james@mergington.edu", "benjamin@mergington.edu"]
    },
    "Debate Team": {
        "description": "Develop public speaking and argumentation skills",
        "schedule": "Fridays, 4:00 PM - 5:30 PM",
        "max_participants": 12,
        "participants": ["charlotte@mergington.edu", "henry@mergington.edu"]
    }
}


@app.get("/")
def root():
    return RedirectResponse(url="/static/index.html")


@app.get("/activities")
def get_activities():
    return activities


@app.post("/auth/login")
def login(request: LoginRequest, response: Response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    if not users:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured",
        )

    account = users.get(request.username)
    if account is None or not secrets.compare_digest(
        request.password, account["password"]
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    now = time.time()
    for key, session in list(active_sessions.items()):
        if session.expires_at <= now:
            del active_sessions[key]

    token = secrets.token_urlsafe(32)
    active_sessions[token_key(token)] = UserSession(
        username=request.username,
        role=account["role"],
        expires_at=now + SESSION_TTL_SECONDS,
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": SESSION_TTL_SECONDS,
        "username": request.username,
        "role": account["role"],
    }


@app.get("/auth/me")
def get_authenticated_user(user: UserSession = Depends(get_current_user)):
    return {"username": user.username, "role": user.role}


@app.post("/auth/logout")
def logout(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    _user: UserSession = Depends(get_current_user),
):
    active_sessions.pop(token_key(credentials.credentials), None)
    return {"message": "Logged out"}


@app.post("/activities/{activity_name}/signup")
def signup_for_activity(
    activity_name: str,
    email: str,
    _user: UserSession = Depends(require_roles("admin", "adviser")),
):
    """Sign up a student for an activity"""
    # Validate activity exists
    if activity_name not in activities:
        raise HTTPException(status_code=404, detail="Activity not found")

    # Get the specific activity
    activity = activities[activity_name]

    # Validate student is not already signed up
    if email in activity["participants"]:
        raise HTTPException(
            status_code=400,
            detail="Student is already signed up"
        )

    # Add student
    activity["participants"].append(email)
    return {"message": f"Signed up {email} for {activity_name}"}


@app.delete("/activities/{activity_name}/unregister")
def unregister_from_activity(
    activity_name: str,
    email: str,
    _user: UserSession = Depends(require_roles("admin", "adviser")),
):
    """Unregister a student from an activity"""
    # Validate activity exists
    if activity_name not in activities:
        raise HTTPException(status_code=404, detail="Activity not found")

    # Get the specific activity
    activity = activities[activity_name]

    # Validate student is signed up
    if email not in activity["participants"]:
        raise HTTPException(
            status_code=400,
            detail="Student is not signed up for this activity"
        )

    # Remove student
    activity["participants"].remove(email)
    return {"message": f"Unregistered {email} from {activity_name}"}
