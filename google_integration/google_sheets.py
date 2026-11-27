"""Запись и оформление отчёта в Google Таблице."""

from __future__ import annotations

from pathlib import Path

from googleapiclient.discovery import build

from google_integration.auth import get_credentials


def color(hex_value: str) -> dict:
    raw = hex_value.lstrip("#")
    return {
        "red": int(raw[0:2], 16) / 255,
        "green": int(raw[2:4], 16) / 255,
        "blue": int(raw[4:6], 16) / 255,
    }


NAVY = color("#1F4E79")
WHITE = {"red": 1, "green": 1, "blue": 1}
ZEBRA = color("#E8F0FE")
TITLE = color("#0D1B2A")
SUMMARY = color("#FFF4D6")


def write_report(
    spreadsheet_id: str,
    rows: list[list],
    header_row: int,
    client_secret: Path,
    token_path: Path,
    sheet_title: str = "Отчёт",
    money_columns: list[int] | None = None,
    money_rows: list[int] | None = None,
) -> None:
    creds = get_credentials(client_secret, token_path)
    service = build("sheets", "v4", credentials=creds)
    meta = (
        service.spreadsheets()
        .get(spreadsheetId=spreadsheet_id, fields="sheets(properties(sheetId,title))")
        .execute()
    )
    sheet_id = meta["sheets"][0]["properties"]["sheetId"]
    column_count = max((len(row) for row in rows), default=1)
    padded = [list(row) + [""] * (column_count - len(row)) for row in rows]

    service.spreadsheets().values().update(
        spreadsheetId=spreadsheet_id,
        range="A1",
        valueInputOption="RAW",
        body={"values": padded},
    ).execute()

    requests: list[dict] = [
        {
            "updateSheetProperties": {
                "properties": {"sheetId": sheet_id, "title": sheet_title},
                "fields": "title",
            }
        },
        {
            "mergeCells": {
                "range": {
                    "sheetId": sheet_id,
                    "startRowIndex": 0,
                    "endRowIndex": 1,
                    "startColumnIndex": 0,
                    "endColumnIndex": column_count,
                },
                "mergeType": "MERGE_ALL",
            }
        },
        {
            "repeatCell": {
                "range": {
                    "sheetId": sheet_id,
                    "startRowIndex": 0,
                    "endRowIndex": 1,
                    "startColumnIndex": 0,
                    "endColumnIndex": column_count,
                },
                "cell": {
                    "userEnteredFormat": {
                        "textFormat": {
                            "bold": True,
                            "fontSize": 16,
                            "foregroundColor": TITLE,
                        }
                    }
                },
                "fields": "userEnteredFormat.textFormat",
            }
        },
        {
            "repeatCell": {
                "range": {
                    "sheetId": sheet_id,
                    "startRowIndex": 2,
                    "endRowIndex": header_row,
                    "startColumnIndex": 0,
                    "endColumnIndex": 2,
                },
                "cell": {
                    "userEnteredFormat": {
                        "backgroundColor": SUMMARY,
                        "textFormat": {"bold": True},
                    }
                },
                "fields": "userEnteredFormat(backgroundColor,textFormat)",
            }
        },
        {
            "updateSheetProperties": {
                "properties": {
                    "sheetId": sheet_id,
                    "gridProperties": {"frozenRowCount": header_row + 1},
                },
                "fields": "gridProperties.frozenRowCount",
            }
        },
        {
            "autoResizeDimensions": {
                "dimensions": {
                    "sheetId": sheet_id,
                    "dimension": "COLUMNS",
                    "startIndex": 0,
                    "endIndex": column_count,
                }
            }
        },
    ]

    if len(padded) > header_row + 1:
        requests.append(
            {
                "addBanding": {
                    "bandedRange": {
                        "range": {
                            "sheetId": sheet_id,
                            "startRowIndex": header_row,
                            "endRowIndex": len(padded),
                            "startColumnIndex": 0,
                            "endColumnIndex": column_count,
                        },
                        "rowProperties": {
                            "headerColor": NAVY,
                            "firstBandColor": WHITE,
                            "secondBandColor": ZEBRA,
                        },
                    }
                }
            }
        )

    requests.append(
        {
            "repeatCell": {
                "range": {
                    "sheetId": sheet_id,
                    "startRowIndex": header_row,
                    "endRowIndex": header_row + 1,
                    "startColumnIndex": 0,
                    "endColumnIndex": column_count,
                },
                "cell": {
                    "userEnteredFormat": {
                        "backgroundColor": NAVY,
                        "textFormat": {"bold": True, "foregroundColor": WHITE},
                        "horizontalAlignment": "CENTER",
                    }
                },
                "fields": "userEnteredFormat(backgroundColor,textFormat,horizontalAlignment)",
            }
        }
    )

    money_format = {"type": "NUMBER", "pattern": "#,##0.00"}
    for column in money_columns or []:
        requests.append(
            {
                "repeatCell": {
                    "range": {
                        "sheetId": sheet_id,
                        "startRowIndex": header_row + 1,
                        "endRowIndex": max(len(padded), header_row + 2),
                        "startColumnIndex": column,
                        "endColumnIndex": column + 1,
                    },
                    "cell": {"userEnteredFormat": {"numberFormat": money_format}},
                    "fields": "userEnteredFormat.numberFormat",
                }
            }
        )
    for row_index in money_rows or []:
        requests.append(
            {
                "repeatCell": {
                    "range": {
                        "sheetId": sheet_id,
                        "startRowIndex": row_index,
                        "endRowIndex": row_index + 1,
                        "startColumnIndex": 1,
                        "endColumnIndex": 2,
                    },
                    "cell": {"userEnteredFormat": {"numberFormat": money_format}},
                    "fields": "userEnteredFormat.numberFormat",
                }
            }
        )

    service.spreadsheets().batchUpdate(
        spreadsheetId=spreadsheet_id,
        body={"requests": requests},
    ).execute()
