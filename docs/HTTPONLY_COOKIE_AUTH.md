# Switching SceneSound to `HttpOnly` + `Secure` Cookie Authentication

This guide explains why the current Streamlit Community Cloud deployment uses `window.sessionStorage` for same-tab reloads, what cookie support is already integrated into SceneSound, and the exact steps required to satisfy a strict **`HttpOnly` + `Secure` cookie requirement** on the output website.

## Why Streamlit alone cannot set `HttpOnly` + `Secure` cookies

1. **Browsers block JavaScript from setting `HttpOnly` cookies.** Any browser-side script (including `browser_session_frontend/session.js` or `document.cookie`) can only create JS-accessible cookies. Only an HTTP server response header (`Set-Cookie: ...; HttpOnly; Secure; SameSite=Lax`) can set an `HttpOnly` cookie.
2. **Streamlit (`app.py`) does not emit custom `Set-Cookie` headers on login.** Streamlit communicates over WebSockets (`/_stcore/stream`) after the initial HTML load and only provides a read-only `st.context.cookies` mapping.
3. **Streamlit Community Cloud does not allow a custom reverse proxy** in front of `app.py` to intercept login/logout requests and attach `Set-Cookie` headers.

## What is already integrated in SceneSound

SceneSound's backend and session bridge already include the server-side primitives for `HttpOnly` + `Secure` cookie sessions:

- **`firebase_backend.create_session_cookie(id_token, expires_in_seconds=43200)`**: Verifies the Firebase ID token (`check_revoked=True`), enforces `email_verified == True`, ensures the Firestore `profiles/{uid}` document exists, and mints a Firebase session cookie via `firebase_admin.auth.create_session_cookie(...)`.
- **`firebase_backend.require_user(session)`**: Accepts `{"session_cookie": ...}`, verifies it via `auth.verify_session_cookie(..., check_revoked=True)`, and enforces `email_verified == True` before every protected profile, project, storage, and generation call.
- **`firebase_backend.sign_out(session)`**: Revokes refresh tokens for cookie sessions (`auth.revoke_refresh_tokens(...)`) or deletes the Firestore `scenesound_sessions` record for token sessions.
- **`browser_session.sync_browser_session(...)`**:
  - Reads `SCENESOUND_SESSION_COOKIE_NAME` (default `scenesound_session`) from `st.context.cookies`.
  - When `SCENESOUND_REQUIRE_HTTPONLY_COOKIE=1` is set, disables `window.sessionStorage` reads and writes completely so no credentials ever touch browser JavaScript storage.

## How to add/change to the `HttpOnly` + `Secure` cookie requirement

### 1. Host SceneSound behind a same-origin HTTPS proxy or auth gateway

Because Streamlit Community Cloud cannot run custom HTTP middleware in front of `app.py`, deploy the container/service on a platform where you control the HTTPS ingress and reverse proxy (for example: **Google Cloud Run**, **Fly.io**, **Render**, **Railway**, or a VM with **Nginx / Caddy**).

### 2. Issue and clear the `HttpOnly; Secure` cookie on the HTTP gateway

Run a small HTTP auth service (for example, FastAPI/Starlette) on the **same HTTPS origin** as the proxied Streamlit app, exposing:

- **`POST /auth/session`**:
  1. Receive the verified Firebase `id_token` (or sign in via `firebase_backend.sign_in` if authenticating server-side).
  2. Call `cookie_value = firebase_backend.create_session_cookie(id_token, expires_in_seconds=43200)` (which enforces `email_verified == True`).
  3. Set the cookie on the HTTP response:
     ```http
     Set-Cookie: scenesound_session=<cookie_value>; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=43200
     ```
- **`POST /auth/logout`**:
  1. Read `scenesound_session` from the incoming request cookies.
  2. Call `firebase_backend.sign_out({"session_cookie": cookie_value})`.
  3. Expire the cookie on the HTTP response:
     ```http
     Set-Cookie: scenesound_session=; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=0
     ```

Reference FastAPI auth-service snippet (paired with Nginx/Caddy routing `/auth/*` to FastAPI on port `8000` and `/` + `/_stcore/*` WebSockets to Streamlit on port `8501`):

```python
from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel

from firebase_backend import BackendError, create_session_cookie, sign_in, sign_out

COOKIE_NAME = "scenesound_session"
MAX_AGE_SECONDS = 43200  # 12 hours

app = FastAPI()


class LoginRequest(BaseModel):
    email: str
    password: str


@app.post("/auth/login")
def login(payload: LoginRequest, response: Response):
    try:
        session = sign_in(payload.email, payload.password)
        cookie_value = create_session_cookie(
            session["id_token"], expires_in_seconds=MAX_AGE_SECONDS
        )
    except BackendError as error:
        raise HTTPException(status_code=401, detail=str(error)) from None

    response.set_cookie(
        key=COOKIE_NAME,
        value=cookie_value,
        max_age=MAX_AGE_SECONDS,
        httponly=True,
        secure=True,
        samesite="lax",
        path="/",
    )
    return {"ok": True}


@app.post("/auth/logout")
def logout(request: Request, response: Response):
    cookie_value = request.cookies.get(COOKIE_NAME)
    if cookie_value:
        sign_out({"session_cookie": cookie_value})
    response.delete_cookie(
        key=COOKIE_NAME,
        httponly=True,
        secure=True,
        samesite="lax",
        path="/",
    )
    return {"ok": True}
```

Example Nginx reverse-proxy routing on your HTTPS domain:

```nginx
location /auth/ {
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto https;
}

location / {
    proxy_pass http://127.0.0.1:8501;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto https;
    proxy_set_header Cookie $http_cookie;
}
```

### 3. Enable strict `HttpOnly` cookie mode in SceneSound

Set these environment variables (or top-level Streamlit Secrets) on the Streamlit server:

```toml
SCENESOUND_REQUIRE_HTTPONLY_COOKIE = "1"
SCENESOUND_SESSION_COOKIE_NAME = "scenesound_session"
```

When `SCENESOUND_REQUIRE_HTTPONLY_COOKIE` is enabled:

- `browser_session.sync_browser_session` reads `st.context.cookies["scenesound_session"]` directly into server-side `st.session_state["firebase_session"] = {"session_cookie": ...}`.
- `browser_session.queue_save` does **not** write any token to `window.sessionStorage`.
- `firebase_backend.require_user` verifies the Firebase session cookie (`check_revoked=True`) and `email_verified` on every protected operation.

### 4. Update the sign-in / sign-out trigger in the frontend (if keeping Streamlit UI)

When running behind `/auth/login` and `/auth/logout`:
- Post the login credentials from a small HTML/JS form on `/auth/login` (or a custom sign-in page served by the same origin) so the browser receives `Set-Cookie: ...; HttpOnly; Secure; SameSite=Lax`, then redirect to `/`.
- Trigger `fetch('/auth/logout', { method: 'POST', credentials: 'same-origin' })` on logout before reloading `/` so the browser clears the `HttpOnly` cookie and opens a fresh WebSocket without the cookie.

### 5. Verification checklist

1. **HTTPS required:** Confirm the site is served over `https://` (`Secure` cookies are not sent over plain `http://` outside `localhost`).
2. **Cookie attributes:** In browser DevTools -> **Application -> Cookies**, verify `scenesound_session` has **`HttpOnly` = true**, **`Secure` = true**, and **`SameSite` = Lax**.
3. **JS isolation:** In DevTools Console, confirm `document.cookie` does **not** include `scenesound_session` and `window.sessionStorage.getItem('scenesound.auth.session.v1')` is `null`.
4. **Email verification + revocation:** Confirm unverified accounts are rejected by `/auth/login` and `require_user`, and that `/auth/logout` invalidates the session across reloads.
