# ApexLead API Documentation

This directory houses the backend service for the ApexLead Platform. Built with Python (FastAPI) and MongoDB, it exposes endpoints for capturing, updating, and assigning sales leads with role-based access control.

## Setup & Running Locally

1. **Prerequisites**: Python 3.10+ and a MongoDB instance (or Atlas account).
2. **Setup virtual environment**:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate # Windows
   source .venv/bin/activate # Unix
   ```
3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```
4. **Environment Variables**: Create a `.env` file matching:
   ```env
   MONGODB_URI=mongodb+srv://...
   JWT_SECRET=supersecretkey
   JWT_ALGORITHM=HS256
   ACCESS_TOKEN_EXPIRE_MINUTES=1440
   DATABASE_NAME=lead_db
   ```
5. **Start server**:
   ```bash
   uvicorn app.main:app --reload
   ```

---

## Authentication Endpoints

All responses returned are JSON payloads. Protected routes require a standard `Authorization: Bearer <token>` header.

### 1. Register User (Bootstrapping / Setup)
- **URL**: `POST /api/auth/register`
- **Access**: Public (Initial Setup)
- **Description**: Registers a user. If no users exist, it defaults to the first administrator.
- **Request Body**:
  ```json
  {
    "username": "sales_manager",
    "email": "manager@apexlead.com",
    "password": "securepassword",
    "role": "admin"
  }
  ```
- **Success Response (201 Created)**:
  ```json
  {
    "id": "65e231bc...",
    "username": "sales_manager",
    "email": "manager@apexlead.com",
    "role": "admin",
    "created_at": "2026-07-24T14:31:00"
  }
  ```

### 2. Login User
- **URL**: `POST /api/auth/login`
- **Access**: Public
- **Description**: Authenticate credentials and receive a JWT Bearer access token.
- **Request Body**: Form Data (`application/x-www-form-urlencoded`)
  - `username`
  - `password`
- **Success Response (200 OK)**:
  ```json
  {
    "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "token_type": "bearer",
    "role": "admin",
    "username": "sales_manager"
  }
  ```

### 3. Provision Member (Create User)
- **URL**: `POST /api/auth/create-member`
- **Access**: Authenticated (`admin` role required)
- **Description**: Allows an administrator to create sales rep/member accounts.
- **Request Body**: Same schema as `register`.

---

## Leads Endpoints

### 1. Capture Lead (Public Submission)
- **URL**: `POST /api/leads`
- **Access**: Public
- **Description**: Unauthenticated route allowing incoming inquiries from public contact forms.
- **Request Body**:
  ```json
  {
    "first_name": "John",
    "last_name": "Doe",
    "email": "johndoe@example.com",
    "phone": "+1 (555) 019-2834",
    "company": "Acme Corp",
    "estimated_value": 15000.0,
    "initial_note": "Requires high-performance cloud hosting services."
  }
  ```
- **Success Response (201 Created)**: Returns the complete Lead schema (contains initial note and "created" log entry in `activity_trail`).

### 2. List Leads (Paginated & Filtered)
- **URL**: `GET /api/leads`
- **Access**: Authenticated (All Roles)
- **Query Parameters**:
  - `page`: Page index (default: `1`)
  - `size`: Number of records (default: `10`, max: `100`)
  - `status`: Filter by status (`new`, `contacted`, `qualified`, `lost`, `won`)
  - `assigned_to`: Filter by User Object ID (or `"unassigned"` to filter unassigned leads)
  - `q`: Search substring matching first name, last name, company, or email
- **Success Response (200 OK)**:
  ```json
  {
    "items": [
      {
        "id": "65e243ab...",
        "first_name": "John",
        "last_name": "Doe",
        "email": "johndoe@example.com",
        "phone": "+1...",
        "company": "Acme Corp",
        "status": "new",
        "estimated_value": 15000.0,
        "assigned_to": null,
        "assigned_to_name": null,
        "notes": [...],
        "activity_trail": [...],
        "created_at": "...",
        "updated_at": "..."
      }
    ],
    "total": 1,
    "page": 1,
    "pages": 1,
    "size": 10
  }
  ```

### 3. Retrieve Lead Profile
- **URL**: `GET /api/leads/{lead_id}`
- **Access**: Authenticated (All Roles)

### 4. Update Lead Properties
- **URL**: `PATCH /api/leads/{lead_id}`
- **Access**: Authenticated (Dynamic permissions)
- **Description**: Updates status (permitted for `admin` & `member`) and assigned owner (permitted for `admin` only). Appends logs to `activity_trail`.
- **Request Body**:
  ```json
  {
    "status": "contacted",
    "assigned_to": "65e231bc..."
  }
  ```

### 5. Append Lead Note
- **URL**: `POST /api/leads/{lead_id}/notes`
- **Access**: Authenticated (All Roles)
- **Query Parameters**:
  - `note_content`: Text string content
- **Description**: Appends a comment to the notes collection with author and timestamp.

### 6. Delete Lead Profile
- **URL**: `DELETE /api/leads/{lead_id}`
- **Access**: Authenticated (`admin` role required)
- **Success Response**: `204 No Content`

---

## Users Endpoints

### 1. List Team Directory
- **URL**: `GET /api/users`
- **Access**: Authenticated (All Roles)
- **Description**: Returns all provisioned user profiles. Used to populate assignment choices on the frontend.

### 2. Delete Team Account
- **URL**: `DELETE /api/users/{user_id}`
- **Access**: Authenticated (`admin` role required)
- **Description**: Deletes a team profile. Unassigns any active leads assigned to the target user.
