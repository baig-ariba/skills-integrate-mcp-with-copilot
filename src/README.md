# Mergington High School Activities API

A simple FastAPI application for viewing extracurricular activities and managing registrations with role-based access.

## Features

- View all available extracurricular activities
- Sign in with an administrator or adviser account to manage registrations
- Public activity and participant list

## Getting Started

1. Install the dependencies:

   ```
   pip install -r requirements.txt
   ```

2. Run the application:

   ```
   uvicorn app:app --reload --app-dir src
   ```

3. Open your browser and go to:
   - API documentation: http://localhost:8000/docs
   - Alternative documentation: http://localhost:8000/redoc

## API Endpoints

| Method | Endpoint                                                          | Description                                                         |
| ------ | ----------------------------------------------------------------- | ------------------------------------------------------------------- |
| GET    | `/activities`                                                     | Public list of activities and participants                          |
| POST   | `/auth/login`                                                     | Exchange configured username/password credentials for a bearer token |
| GET    | `/auth/me`                                                        | Get the current authenticated account and role                       |
| POST   | `/auth/logout`                                                    | Revoke the current bearer token                                      |
| POST   | `/activities/{activity_name}/signup?email=student@mergington.edu` | Adviser/admin only: sign up a student                                |
| DELETE | `/activities/{activity_name}/unregister?email=student@mergington.edu` | Adviser/admin only: unregister a student                          |

### Configure accounts

Set `SCHOOL_USERS_JSON` in the server environment before starting the app to a
JSON object whose keys are usernames and whose values contain a password and one of the roles
`admin`, `adviser`, or `student`:

```json
{
  "school-admin": {"password": "replace-with-a-strong-secret", "role": "admin"},
  "club-adviser": {"password": "replace-with-a-strong-secret", "role": "adviser"},
  "student1": {"password": "replace-with-a-strong-secret", "role": "student"}
}
```

Keep this configuration out of source control and use strong, unique passwords.
Login returns an opaque bearer token that expires after one hour. Activity
viewing remains public; only administrators and advisers can change
registrations. Student accounts can sign in but cannot manage registrations.
Use HTTPS outside localhost so passwords and bearer tokens are not sent over
plain HTTP.
If account configuration is absent, login is unavailable and registration
management remains protected. Sessions are held in process memory, so a server
restart signs users out; use a shared session store before running multiple
server processes or replicas.

## Data Model

The application uses a simple data model with meaningful identifiers:

1. **Activities** - Uses activity name as identifier:

   - Description
   - Schedule
   - Maximum number of participants allowed
   - List of student emails who are signed up

2. **Students** - Uses email as identifier:
   - Name
   - Grade level

All data is stored in memory, which means data will be reset when the server restarts.
