import asyncio
from pathlib import Path
from typing import Optional, List

import typer
from dotenv import load_dotenv

from .nodepay import extract_tokens_for_accounts
from .excel import ExcelTokenStore

app = typer.Typer(add_completion=False, no_args_is_help=True)


@app.command(help="Extract NodePay tokens for multiple accounts and write to Excel.")
def extract(
    accounts_file: Path = typer.Option(..., exists=True, readable=True, help="CSV with columns: email,password,label(optional)"),
    excel_file: Path = typer.Option(Path("tokens.xlsx"), help="Output Excel file to write/update tokens"),
    headless: bool = typer.Option(True, help="Run browser headless"),
    token_keys: Optional[List[str]] = typer.Option(None, help="Custom storage keys to check for token (repeat option)"),
    timeout_sec: int = typer.Option(45, help="Max seconds to wait for token per account"),
):
    """Runs the browser automation to find tokens and updates Excel with timestamps."""
    load_dotenv()

    store = ExcelTokenStore(excel_path=excel_file)

    results = asyncio.run(
        extract_tokens_for_accounts(
            accounts_csv_path=accounts_file,
            headless=headless,
            token_keys=token_keys,
            timeout_sec=timeout_sec,
        )
    )

    for result in results:
        store.upsert_token(
            email=result.email,
            token=result.token or "",
            label=result.label,
            found=result.found,
        )

    store.save()
    typer.echo(f"Processed {len(results)} accounts. Wrote: {excel_file}")


@app.command(help="Show where files are stored")
def paths():
    root = Path(__file__).resolve().parent.parent
    typer.echo(f"Project root: {root}")
    typer.echo(f"Default Excel: {root / 'tokens.xlsx'}")


if __name__ == "__main__":
    app()