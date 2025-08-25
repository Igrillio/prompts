import asyncio
import csv
import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from playwright.async_api import async_playwright, Page

NODEPAY_URL = "https://app.nodepay.xyz/"


@dataclass
class Account:
    email: str
    password: str
    label: Optional[str] = None


@dataclass
class TokenResult:
    email: str
    label: Optional[str]
    token: Optional[str]
    found: bool
    error: Optional[str] = None


async def _try_generic_login(page: Page, email: str, password: str) -> None:
    """Best-effort generic login: fill email + password and click common submit buttons.
    Skips silently if fields not present (some sites use OAuth/wallets).
    """
    # Try to locate email input by common patterns
    email_locators = [
        page.locator("input[type=email]"),
        page.get_by_placeholder(re.compile("email", re.I)),
    ]
    for locator in email_locators:
        if await locator.count() > 0:
            try:
                await locator.first.fill(email)
                break
            except Exception:
                pass

    # Try to locate password input
    password_locators = [
        page.locator("input[type=password]"),
        page.get_by_placeholder(re.compile("password|пароль", re.I)),
    ]
    for locator in password_locators:
        if await locator.count() > 0:
            try:
                await locator.first.fill(password)
                break
            except Exception:
                pass

    # Click a likely submit/login button
    button_texts = ["sign in", "log in", "login", "войти", "submit"]
    for txt in button_texts:
        btn = page.get_by_role("button", name=re.compile(txt, re.I))
        if await btn.count() > 0:
            try:
                await btn.first.click()
                break
            except Exception:
                pass


async def _wait_and_extract_token(page: Page, token_keys: Optional[List[str]], timeout_sec: int) -> Optional[str]:
    """Poll localStorage, sessionStorage and cookies for a token-like value."""
    candidate_keys: List[str] = ["token", "auth", "accessToken", "jwt"]
    if token_keys:
        candidate_keys = token_keys + candidate_keys

    end = asyncio.get_event_loop().time() + timeout_sec
    while asyncio.get_event_loop().time() < end:
        try:
            # localStorage scan
            ls = await page.evaluate("Object.fromEntries(Object.entries(localStorage))")
            for key, value in ls.items():
                if any(k.lower() in key.lower() for k in candidate_keys):
                    if isinstance(value, str) and len(value) > 20:
                        return value

            # sessionStorage scan
            ss = await page.evaluate("Object.fromEntries(Object.entries(sessionStorage))")
            for key, value in ss.items():
                if any(k.lower() in key.lower() for k in candidate_keys):
                    if isinstance(value, str) and len(value) > 20:
                        return value

            # cookies scan
            cookies = await page.context.cookies()
            for c in cookies:
                name = c.get("name", "")
                val = c.get("value", "")
                if any(k.lower() in name.lower() for k in candidate_keys) and len(val) > 20:
                    return val
        except Exception:
            pass
        await asyncio.sleep(1.0)
    return None


def _read_accounts_csv(path: Path) -> List[Account]:
    with path.open("r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        accounts: List[Account] = []
        for row in reader:
            email = (row.get("email") or "").strip()
            password = (row.get("password") or "").strip()
            label = (row.get("label") or None)
            if not email:
                continue
            accounts.append(Account(email=email, password=password, label=label))
    return accounts


async def extract_tokens_for_accounts(
    accounts_csv_path: Path,
    headless: bool,
    token_keys: Optional[List[str]],
    timeout_sec: int,
) -> List[TokenResult]:
    accounts = _read_accounts_csv(accounts_csv_path)
    results: List[TokenResult] = []

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=headless)
        for acc in accounts:
            context = await browser.new_context()
            page = await context.new_page()
            try:
                await page.goto(NODEPAY_URL, wait_until="domcontentloaded")
                await _try_generic_login(page, acc.email, acc.password)
                await page.wait_for_timeout(2000)
                token = await _wait_and_extract_token(page, token_keys=token_keys, timeout_sec=timeout_sec)
                found = token is not None
                results.append(TokenResult(email=acc.email, label=acc.label, token=token, found=found))
            except Exception as e:
                results.append(TokenResult(email=acc.email, label=acc.label, token=None, found=False, error=str(e)))
            finally:
                await context.close()
        await browser.close()

    return results