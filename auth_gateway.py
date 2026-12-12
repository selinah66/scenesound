"""Same-origin HTTP auth gateway that issues and revokes HttpOnly + Secure cookies.

Run behind an HTTPS reverse proxy alongside Streamlit:
- /auth/* -> FastAPI (this module)
- /       -> Streamlit (app.py)
"""
from __future__ import annotations

import html
import os

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from browser_session import cookie_name
from firebase_backend import (
    BackendError,
    EmailNotVerifiedError,
    LoginRateLimitError,
    create_session_cookie,
    send_password_reset_email,
    send_verification_email,
    sign_in,
    sign_out,
    sign_up,
)
from rate_limits import RateLimitExceeded, check_page_rate_limit

DEFAULT_MAX_AGE_SECONDS = 43200  # 12 hours

app = FastAPI(title="SceneSound Auth Gateway", docs_url=None, redoc_url=None)


@app.middleware("http")
async def _rate_limit_requests(request: Request, call_next):
    if request.url.path != "/auth/health":
        visitor = _client_ip(request) or "anonymous"
        try:
            check_page_rate_limit(visitor)
        except RateLimitExceeded as error:
            wants_json = "application/json" in request.headers.get("accept", "")
            headers = {"Retry-After": "60", "Cache-Control": "no-store"}
            if wants_json:
                return JSONResponse({"detail": str(error)}, status_code=429, headers=headers)
            return HTMLResponse(
                _render_auth_page(mode="signin", error=str(error)),
                status_code=429,
                headers=headers,
            )
    return await call_next(request)


def _cookie_secure() -> bool:
    raw = os.environ.get("SCENESOUND_COOKIE_SECURE", "1").strip().lower()
    return raw not in {"0", "false", "no", "off"}


def _cookie_max_age() -> int:
    raw = os.environ.get("SCENESOUND_SESSION_MAX_AGE_SECONDS", str(DEFAULT_MAX_AGE_SECONDS))
    try:
        seconds = int(raw)
    except ValueError:
        return DEFAULT_MAX_AGE_SECONDS
    return max(300, min(1209600, seconds))


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first:
            return first[:128]
    return request.client.host if request.client and request.client.host else ""


def _no_store(response: HTMLResponse | JSONResponse | RedirectResponse):
    response.headers["Cache-Control"] = "no-store"
    return response


def _render_auth_page(
    *,
    mode: str = "signin",
    error: str = "",
    notice: str = "",
    email: str = "",
    display_name: str = "",
    pending_verification: dict | None = None,
) -> str:
    is_signup = mode == "signup"
    is_reset = mode == "reset"
    safe_email = html.escape(email)
    safe_name = html.escape(display_name)
    banner_html = ""
    if notice:
        banner_html += f'<div class="banner notice">{html.escape(notice)}</div>'
    if error:
        banner_html += f'<div class="banner error">{html.escape(error)}</div>'

    verification_html = ""
    if pending_verification:
        v_email = html.escape(pending_verification.get("email") or "your email address")
        v_token = html.escape(pending_verification.get("id_token") or "")
        resend_btn = (
            f"""
            <form method="post" action="/auth/resend-verification" class="inline-form">
              <input type="hidden" name="email" value="{v_email}" />
              <input type="hidden" name="id_token" value="{v_token}" />
              <button type="submit" class="secondary">Resend verification email</button>
            </form>
            """
            if v_token
            else ""
        )
        verification_html = f"""
        <div class="verify-box">
          <strong>Verify your email address</strong>
          <p>Open the verification link sent to <strong>{v_email}</strong> (check spam/junk too), then sign in below.</p>
          {resend_btn}
        </div>
        """

    signin_active = "active" if mode == "signin" else ""
    signup_active = "active" if is_signup else ""
    if is_reset:
        form_html = f"""
        <form method="post" action="/auth/reset-password">
          <label>Email
            <input type="email" name="email" maxlength="254" value="{safe_email}" required autocomplete="email" />
          </label>
          <button type="submit" class="primary">Send reset link</button>
          <p class="hint">We will send a password reset email if an account exists for this address.</p>
        </form>
        """
    elif is_signup:
        form_html = f"""
        <form method="post" action="/auth/signup">
          <label>Display name (optional)
            <input type="text" name="display_name" maxlength="80" value="{safe_name}" autocomplete="name" />
          </label>
          <label>Email
            <input type="email" name="email" maxlength="254" value="{safe_email}" required autocomplete="email" />
          </label>
          <label>Password
            <input type="password" name="password" minlength="8" maxlength="128" required autocomplete="new-password" />
          </label>
          <label>Confirm password
            <input type="password" name="confirm_password" minlength="8" maxlength="128" required autocomplete="new-password" />
          </label>
          <button type="submit" class="primary">Create account</button>
          <p class="hint">Use at least 8 characters. Email verification is required before signing in.</p>
        </form>
        """
    else:
        form_html = f"""
        <form method="post" action="/auth/login">
          <label>Email
            <input type="email" name="email" maxlength="254" value="{safe_email}" required autocomplete="email" />
          </label>
          <label>Password
            <input type="password" name="password" required autocomplete="current-password" />
          </label>
          <button type="submit" class="primary">Sign in</button>
          <p class="hint"><a href="/auth/login?mode=reset" style="color:#93c5fd;text-decoration:none;">Forgot password?</a></p>
        </form>
        """

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>SceneSound · {"Reset password" if is_reset else ("Create account" if is_signup else "Sign in")}</title>
  <style>
    :root {{ color-scheme: dark light; font-family: system-ui, -apple-system, sans-serif; }}
    body {{ margin: 0; min-height: 100vh; display: grid; place-items: center; background: #0f172a; color: #f8fafc; padding: 1.5rem; }}
    .card {{ width: 100%; max-width: 420px; background: #1e293b; border: 1px solid #334155; border-radius: 14px; padding: 1.75rem; box-shadow: 0 20px 50px rgba(0,0,0,0.35); }}
    h1 {{ margin: 0 0 0.25rem; font-size: 1.35rem; }}
    .sub {{ margin: 0 0 1.25rem; color: #94a3b8; font-size: 0.92rem; }}
    .tabs {{ display: flex; gap: 0.5rem; margin-bottom: 1.25rem; }}
    .tabs a {{ flex: 1; text-align: center; padding: 0.55rem 0.75rem; border-radius: 8px; text-decoration: none; font-weight: 600; font-size: 0.9rem; color: #cbd5e1; background: #0f172a; border: 1px solid #334155; }}
    .tabs a.active {{ background: #2563eb; border-color: #2563eb; color: #fff; }}
    label {{ display: block; font-size: 0.88rem; margin-bottom: 0.9rem; color: #e2e8f0; }}
    input {{ width: 100%; box-sizing: border-box; margin-top: 0.35rem; padding: 0.65rem 0.75rem; border-radius: 8px; border: 1px solid #475569; background: #0f172a; color: #f8fafc; font-size: 0.95rem; }}
    button {{ width: 100%; padding: 0.7rem 1rem; border-radius: 8px; border: 0; font-weight: 600; font-size: 0.95rem; cursor: pointer; }}
    button.primary {{ background: #2563eb; color: #fff; margin-top: 0.35rem; }}
    button.secondary {{ background: #334155; color: #f8fafc; margin-top: 0.5rem; }}
    .banner {{ padding: 0.75rem 0.9rem; border-radius: 8px; margin-bottom: 1rem; font-size: 0.9rem; }}
    .banner.error {{ background: rgba(239, 68, 68, 0.16); border: 1px solid #ef4444; color: #fecaca; }}
    .banner.notice {{ background: rgba(59, 130, 246, 0.16); border: 1px solid #3b82f6; color: #bfdbfe; }}
    .verify-box {{ padding: 0.85rem; border-radius: 8px; border: 1px solid #475569; background: #0f172a; margin-bottom: 1rem; font-size: 0.9rem; }}
    .verify-box p {{ margin: 0.4rem 0; color: #cbd5e1; }}
    .hint {{ margin: 0.85rem 0 0; color: #94a3b8; font-size: 0.82rem; }}
    .back {{ display: inline-block; margin-top: 1.1rem; color: #93c5fd; font-size: 0.88rem; text-decoration: none; }}
  </style>
</head>
<body>
  <main class="card">
    <h1>SceneSound</h1>
    <p class="sub">Sign in with a secure HTTPS-only session cookie.</p>
    <div class="tabs">
      <a href="/auth/login" class="{signin_active}">Sign in</a>
      <a href="/auth/login?mode=signup" class="{signup_active}">Create account</a>
    </div>
    {banner_html}
    {verification_html}
    {form_html}
    <a href="/" class="back">← Back to SceneSound</a>
  </main>
</body>
</html>"""


@app.get("/auth/health")
def health() -> dict[str, bool]:
    return {"ok": True}


@app.get("/auth/login", response_class=HTMLResponse)
def login_page(mode: str = "signin", signed_out: str = "") -> HTMLResponse:
    notice = "You have signed out." if signed_out == "1" else ""
    resolved_mode = mode if mode in {"signin", "signup", "reset"} else "signin"
    return _no_store(HTMLResponse(_render_auth_page(mode=resolved_mode, notice=notice)))


@app.post("/auth/login", response_model=None)
def login_submit(
    request: Request,
    email: str = Form(""),
    password: str = Form(""),
) -> HTMLResponse | RedirectResponse:
    try:
        session = sign_in(email, password, client_ip=_client_ip(request))
        cookie_value = create_session_cookie(
            session["id_token"],
            expires_in_seconds=_cookie_max_age(),
        )
    except LoginRateLimitError as error:
        return _no_store(
            HTMLResponse(
                _render_auth_page(mode="signin", error=str(error), email=email.strip()),
                status_code=429,
            )
        )
    except EmailNotVerifiedError as error:
        return _no_store(
            HTMLResponse(
                _render_auth_page(
                    mode="signin",
                    error=str(error),
                    email=getattr(error, "email", email.strip()),
                    pending_verification={
                        "email": getattr(error, "email", email.strip()),
                        "id_token": getattr(error, "id_token", ""),
                    },
                ),
                status_code=403,
            )
        )
    except BackendError as error:
        return _no_store(
            HTMLResponse(
                _render_auth_page(mode="signin", error=str(error), email=email.strip()),
                status_code=401,
            )
        )

    response = RedirectResponse(url="/", status_code=303)
    response.set_cookie(
        key=cookie_name(),
        value=cookie_value,
        max_age=_cookie_max_age(),
        httponly=True,
        secure=_cookie_secure(),
        samesite="lax",
        path="/",
    )
    return _no_store(response)


@app.post("/auth/signup", response_model=None)
def signup_submit(
    display_name: str = Form(""),
    email: str = Form(""),
    password: str = Form(""),
    confirm_password: str = Form(""),
) -> HTMLResponse | RedirectResponse:
    if password != confirm_password:
        return HTMLResponse(
            _render_auth_page(
                mode="signup",
                error="The passwords do not match.",
                email=email.strip(),
                display_name=display_name.strip(),
            ),
            status_code=400,
        )
    try:
        result = sign_up(email, password, display_name)
    except BackendError as error:
        return HTMLResponse(
            _render_auth_page(
                mode="signup",
                error=str(error),
                email=email.strip(),
                display_name=display_name.strip(),
            ),
            status_code=400,
        )

    if isinstance(result, dict) and result.get("verification_required"):
        verified_email = result.get("email") or email.strip()
        notice = (
            f"Account created for {verified_email}. "
            "Verify your email from the link in your inbox, then sign in."
        )
        return HTMLResponse(
            _render_auth_page(
                mode="signin",
                notice=notice,
                error=result.get("verification_error") or "",
                email=verified_email,
                pending_verification={
                    "email": verified_email,
                    "id_token": result.get("id_token") or "",
                },
            )
        )

    cookie_value = create_session_cookie(
        result["id_token"],
        expires_in_seconds=_cookie_max_age(),
    )
    response = RedirectResponse(url="/", status_code=303)
    response.set_cookie(
        key=cookie_name(),
        value=cookie_value,
        max_age=_cookie_max_age(),
        httponly=True,
        secure=_cookie_secure(),
        samesite="lax",
        path="/",
    )
    return response


@app.post("/auth/resend-verification", response_class=HTMLResponse)
def resend_verification(
    email: str = Form(""),
    id_token: str = Form(""),
) -> HTMLResponse:
    try:
        send_verification_email(id_token)
    except BackendError as error:
        return HTMLResponse(
            _render_auth_page(
                mode="signin",
                error=str(error),
                email=email.strip(),
                pending_verification={"email": email.strip(), "id_token": id_token},
            ),
            status_code=400,
        )
    return HTMLResponse(
        _render_auth_page(
            mode="signin",
            notice=f"Verification email sent to {email.strip()}. Check your inbox and spam folder.",
            email=email.strip(),
            pending_verification={"email": email.strip(), "id_token": id_token},
        )
    )


@app.post("/auth/reset-password", response_class=HTMLResponse)
def reset_password(email: str = Form("")) -> HTMLResponse:
    try:
        notice = send_password_reset_email(email)
    except BackendError as error:
        return _no_store(
            HTMLResponse(
                _render_auth_page(mode="reset", error=str(error), email=email.strip()),
                status_code=400,
            )
        )
    return _no_store(
        HTMLResponse(
            _render_auth_page(mode="signin", notice=notice, email=email.strip()),
        )
    )


@app.post("/auth/logout", response_model=None)
def logout(request: Request) -> JSONResponse | RedirectResponse:
    name = cookie_name()
    cookie_value = request.cookies.get(name)
    if cookie_value:
        sign_out({"session_cookie": cookie_value})

    wants_json = "application/json" in request.headers.get("accept", "")
    response: JSONResponse | RedirectResponse = (
        JSONResponse({"ok": True})
        if wants_json
        else RedirectResponse(url="/auth/login?signed_out=1", status_code=303)
    )
    response.delete_cookie(
        key=name,
        httponly=True,
        secure=_cookie_secure(),
        samesite="lax",
        path="/",
    )
    return _no_store(response)
