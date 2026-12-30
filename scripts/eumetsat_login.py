#!/usr/bin/env python3
"""Sign EUMDAC in to EUMETSAT's Data Store through the browser, with no password typed.

EUMETSAT's own OAuth2 authorisation-code flow (PKCE), from its Data Store
detailed guide ("Generate access tokens", option 1), for the Data Access
Service API v2 (16 December 2026). A browser already signed in to the user
portal (with Google, say) gets the code at once.

  ./ty eumetsat_login         opens EUMETSAT's sign-in in the default browser (and prints it)
  ./ty eumetsat_login URL     the page it lands on (https://api.eumetsat.int/cli#code=...),
                              or the code alone, or - to read it from stdin: exchanged for tokens, kept where EUMDAC
                              keeps its own (~/.eumdac/tokens), so EUMDAC renews them
                              itself (8 h access tokens, renewed by the refresh token)

Run with the weather venv's Python (cache/weather-venv), which has EUMDAC.
Needed again when EUMETSAT refuses the refresh token. When that will be is
not known: signed in 18 December 00:40, renewed every 8 h until 21
December 23:56, refused at 22 December 07:56 (HTTP 401), about 4 days 7 h;
signed in again 22 December 16:33 and still renewed on 30 December, over 8
days. The products job says so when it fails.
"""
import sys
import webbrowser
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import requests
from eumdac.config import config as eumdac_config
from eumdac.auth import AuthTokens, build_auth_url

import records
from config import DATA

AUTHORIZE = "https://user.eumetsat.int/cas/oidc/oidcAuthorize"
TOKEN = "https://user.eumetsat.int/cas/oauth2.0/accessToken"
CLIENT = "api-public-auth-code"
REDIRECT = "https://api.eumetsat.int/cli"
SIGNED_IN = DATA / "cache" / "eumetsat-signin.json"   # when a person last signed in: the tokens' own times are the renewals'
PENDING = DATA / "cache" / "eumetsat-login.json"   # the PKCE verifier between the two steps


def start():
    url, state, verifier = build_auth_url(REDIRECT, AUTHORIZE, CLIENT)
    records.write(PENDING, {"state": state, "verifier": verifier}, private=True)
    print(url)
    webbrowser.open(url)   # the browser signed in to the user portal gets the code at once
    print("then: Copy on that page, and run this again with the code after it (it lasts under a minute)")


def finish(answer):
    pending = records.read(PENDING)
    frag = urlparse(answer).fragment or urlparse(answer).query
    got = {k: v[0] for k, v in parse_qs(frag).items()} if frag else {"code": answer.strip()}
    if "state" in got and got["state"] != pending["state"]:
        sys.exit("state differs from the URL this command made: start again")
    r = requests.post(TOKEN, timeout=30, data={
        "grant_type": "authorization_code", "client_id": CLIENT, "redirect_uri": REDIRECT,
        "code": got["code"], "code_verifier": pending["verifier"]})
    if not r.ok:
        sys.exit(f"EUMETSAT refused the code: HTTP {r.status_code} {r.text[:200]}")
    t = r.json()
    tokens = AuthTokens(t["access_token"], t["refresh_token"], t.get("token_type", "Bearer"),
                        datetime.now(tz=UTC) + timedelta(seconds=int(t["expires_in"])),
                        t.get("scope", ""))
    path = eumdac_config.eumdac_home / "tokens"
    tokens.to_file(path)
    PENDING.unlink(missing_ok=True)
    records.write(SIGNED_IN, {"at": datetime.now(tz=UTC).isoformat(timespec="seconds")})
    print(f"signed in: tokens kept in {path}, access until {tokens.expires:%H:%M} UT, renewed by EUMDAC")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        finish(sys.stdin.read().strip() if sys.argv[1] == "-" else sys.argv[1])
    else:
        start()
