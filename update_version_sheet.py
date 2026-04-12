"""
update_version_sheet.py
═══════════════════════════════════════════════════════════════
Reads the current system version from the "Config" tab, then
upserts a row for this component in the matching version tab.

Place at:  .github/scripts/update_version_sheet.py

Environment variables (set by the GitHub Action):
  GOOGLE_SERVICE_ACCOUNT_JSON  – service-account key (JSON string)
  SHEET_ID                     – Google Sheets spreadsheet ID
  COMPONENT_NAME               – from component.yaml
  COMPONENT_VERSION             – from component.yaml
  REPO_NAME                     – owner/repo
  CHANGES                       – commit summary
═══════════════════════════════════════════════════════════════
"""

import json
import os
import sys
from datetime import datetime, timezone

import gspread
from google.oauth2.service_account import Credentials

# ── Constants ────────────────────────────────────────────────
SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

HEADER_ROW = [
    "Component Name",
    "Repo Name",
    "Component Version",
    "Timestamp (UTC)",
    "Changes",
]

CONFIG_TAB_NAME = "Config"
SYSTEM_VERSION_CELL = "B1"  # Config!B1 holds the current system version


# ── Helpers ──────────────────────────────────────────────────

def get_client() -> gspread.Client:
    """Authenticate with the service-account JSON from env."""
    sa_json = os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"]
    info = json.loads(sa_json)
    creds = Credentials.from_service_account_info(info, scopes=SCOPES)
    return gspread.authorize(creds)


def read_system_version(spreadsheet: gspread.Spreadsheet) -> str:
    """Read the current system version from the Config tab."""
    try:
        config_ws = spreadsheet.worksheet(CONFIG_TAB_NAME)
    except gspread.WorksheetNotFound:
        print(f"::error::'{CONFIG_TAB_NAME}' tab not found in the sheet. "
              "Create it and put the system version in cell {SYSTEM_VERSION_CELL}.")
        sys.exit(1)

    version = config_ws.acell(SYSTEM_VERSION_CELL).value
    if not version:
        print(f"::error::System version is empty in {CONFIG_TAB_NAME}!{SYSTEM_VERSION_CELL}")
        sys.exit(1)

    return version.strip()


def get_or_create_version_tab(
    spreadsheet: gspread.Spreadsheet, system_version: str
) -> gspread.Worksheet:
    """Return the worksheet for this system version, creating it if needed."""
    tab_name = f"v{system_version}"
    try:
        ws = spreadsheet.worksheet(tab_name)
    except gspread.WorksheetNotFound:
        ws = spreadsheet.add_worksheet(title=tab_name, rows=100, cols=len(HEADER_ROW))
        ws.append_row(HEADER_ROW)
        ws.format("1", {
            "textFormat": {"bold": True},
            "backgroundColor": {"red": 0.9, "green": 0.93, "blue": 1.0},
        })
        print(f"Created new tab: {tab_name}")
    return ws


def upsert_component_row(ws: gspread.Worksheet, row_data: list[str]) -> None:
    """
    If a row with the same Component Name + Repo Name already exists
    in this tab, update it in place. Otherwise append a new row.
    This means each component appears at most once per version tab,
    always reflecting the latest merge.
    """
    component_name = row_data[0]
    repo_name = row_data[1]

    all_values = ws.get_all_values()

    for idx, row in enumerate(all_values):
        if len(row) >= 2 and row[0] == component_name and row[1] == repo_name:
            row_number = idx + 1  # 1-based
            cell_range = f"A{row_number}:E{row_number}"
            ws.update(cell_range, [row_data])
            print(f"Updated existing row {row_number} for {component_name}")
            return

    ws.append_row(row_data)
    print(f"Appended new row for {component_name}")


# ── Main ─────────────────────────────────────────────────────

def main():
    # Gather env vars
    component_name = os.environ["COMPONENT_NAME"]
    component_version = os.environ["COMPONENT_VERSION"]
    repo_name = os.environ["REPO_NAME"]
    changes = os.environ.get("CHANGES", "")
    sheet_id = os.environ["SHEET_ID"]

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    print(f"Component : {component_name}")
    print(f"Version   : {component_version}")
    print(f"Repo      : {repo_name}")
    print(f"Timestamp : {timestamp}")

    client = get_client()
    spreadsheet = client.open_by_key(sheet_id)

    # 1. Read current system version from Config tab
    system_version = read_system_version(spreadsheet)
    print(f"System ver: {system_version}")

    # 2. Get (or create) the tab for this system version
    ws = get_or_create_version_tab(spreadsheet, system_version)

    # 3. Upsert the component row
    row = [component_name, repo_name, component_version, timestamp, changes]
    upsert_component_row(ws, row)

    # ── Summary annotation for the Actions UI ────────────
    print(f"::notice::✅ {component_name} v{component_version} "
          f"→ system v{system_version}")


if __name__ == "__main__":
    main()
