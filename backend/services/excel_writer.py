from openpyxl import Workbook
from openpyxl.utils import get_column_letter


MIN_END_COLUMNS = 3


def write_converted_workbook(output_path, sheets_data):
    workbook = Workbook()
    default_sheet = workbook.active
    workbook.remove(default_sheet)

    for sheet_data in sheets_data:
        rows = sheet_data.get("rows", [])
        end_count = get_max_end_count(rows)
        worksheet = workbook.create_sheet(title=sheet_data["sheet_name"])
        worksheet.append(build_headers(end_count))

        for row in rows:
            ends = get_row_ends(row)
            padded_ends = ends + [""] * (end_count - len(ends))
            worksheet.append([
                row.get("net", ""),
                row.get("sub", ""),
                row.get("start", ""),
                *padded_ends,
                row.get("remark", ""),
            ])

        apply_column_widths(worksheet, end_count)

    if not workbook.sheetnames:
        worksheet = workbook.create_sheet(title="Sheet1")
        end_count = MIN_END_COLUMNS
        worksheet.append(build_headers(end_count))
        apply_column_widths(worksheet, end_count)

    workbook.save(output_path)


def get_row_ends(row):
    ends = row.get("ends")
    if isinstance(ends, list) and ends:
        return ends

    end = row.get("end", "")
    if end:
        return [end]

    return []


def get_max_end_count(rows):
    if not rows:
        return MIN_END_COLUMNS

    return max(MIN_END_COLUMNS, max(len(get_row_ends(row)) for row in rows))


def build_headers(end_count):
    end_headers = ["End"] + [f"End{index}" for index in range(2, end_count + 1)]
    return ["Net", "Sub", "Start", *end_headers, "Remark"]


def apply_column_widths(worksheet, end_count):
    widths = [12, 12, 24, *([24] * end_count), 20]
    for index, width in enumerate(widths, start=1):
        worksheet.column_dimensions[get_column_letter(index)].width = width
