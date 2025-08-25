from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import pandas as pd


@dataclass
class ExcelTokenStore:
    excel_path: Path

    def __post_init__(self) -> None:
        self._df = self._load()

    def _load(self) -> pd.DataFrame:
        if self.excel_path.exists():
            return pd.read_excel(self.excel_path)
        return pd.DataFrame(columns=["email", "token", "label", "updated_at", "note"])  # type: ignore

    def upsert_token(self, email: str, token: str, label: Optional[str], found: bool) -> None:
        if not email:
            return
        now = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

        mask = (self._df["email"].astype(str).str.lower() == email.lower()) if not self._df.empty else None
        if self._df.empty or (mask is not None and not mask.any()):
            self._df.loc[len(self._df)] = {
                "email": email,
                "token": token if found else "",
                "label": label or "",
                "updated_at": now,
                "note": "updated" if found else "not_found",
            }
            return

        # update existing row
        idx = self._df.index[mask][0]  # type: ignore[index]
        previous = str(self._df.at[idx, "token"]) if pd.notna(self._df.at[idx, "token"]) else ""
        changed = bool(found and token and token != previous)
        self._df.at[idx, "token"] = token if found else previous
        self._df.at[idx, "label"] = label or self._df.at[idx, "label"]
        self._df.at[idx, "updated_at"] = now
        self._df.at[idx, "note"] = "updated" if changed else ("unchanged" if found else "not_found")

    def save(self) -> None:
        self._df.to_excel(self.excel_path, index=False)