# Tech Spec subsection — API Contracts

Applies when HTTP endpoints are exposed. Each endpoint becomes a `#### {METHOD} {/path} (SI-NN.X)` heading carrying the SI cross-ref, followed by the request/response/error skeleton below. Endpoints are separated by a horizontal rule (`---`).

When validation rules exist and are broad enough to warrant a dedicated subsection, append them as `#### Validation Rules` **nested at the end of `### API Contracts`** (never as a sibling H3). Narrow validation rules may alternatively live inline under each endpoint's `**Request body:**` field bullets as `— {constraint}`.

## Template

Emitted for TDs with `Scope: Backend` (per `phase-a.md` § A2). One `#### {METHOD} {/path} (SI-NN.X)` block per endpoint.

````markdown
### API Contracts

#### POST /auth/register (SI-NN.X)

**Request headers:**
- Content-Type: application/json

**Request body:**
- email: string, required — valid email format
- password: string, required — min 8, max 128 characters

**Response 201:**
- id: string (uuid)
- email: string

**Error responses:**
- 409 EMAIL_ALREADY_EXISTS: when the email is already registered
- 400 validation error: when the request body fails schema validation

---

#### GET /auth/confirm-email (SI-NN.X)

**Request query parameters:**
- token: string, required — the raw token from the confirmation email

**Response 204:** No content.

**Error responses:**
- 401 INVALID_TOKEN: when the token is not found or already used
- 400 validation error: when `token` query parameter is missing or empty

---

#### Validation Rules — {scope label}

- `email`: required, valid email format
- `password`: required, min 8, max 128 characters
````
