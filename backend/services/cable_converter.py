import re
from collections import Counter

from .connector_normalizer import normalize_connector
from .pin_parser import parse_pins


NOTE_TEXT_PATTERN = re.compile(r"(?:的\d+点一分|一分[二三四]?|点一分|一一对应|点一一对应)")
SPECIAL_POINT_KEYWORDS = (
    "散线插孔",
    "散线插针",
    "插针插孔",
    "同上8种规则",
    "接地片",
    "接地桩",
    "机壳地",
    "散线",
    "插孔",
    "插针",
)
SPECIAL_POINT_FIELDS = ("remark", "start_content", "end_content")


def build_preview_rows(source_rows, matched_columns, limit=20):
    preview_rows, warnings = build_rows(source_rows, matched_columns, limit=limit)
    return preview_rows, warnings


def build_all_rows(source_rows, matched_columns, warnings=None):
    all_rows, collected_warnings = build_rows(source_rows, matched_columns)
    if warnings is not None:
        warnings.extend(collected_warnings)
    return all_rows


def build_rows(source_rows, matched_columns, limit=None):
    preview_rows = []
    warnings = []
    row_number = 1
    special_name_counts = count_special_point_names(source_rows)

    for index, source_row in enumerate(source_rows, start=1):
        note_text = get_note_row_text(source_row)
        if note_text:
            warnings.append(f"第 {index} 条数据跳过说明行：{note_text}")
            continue

        start_connector = normalize_connector(source_row.get("start_connector"))
        end_connector = normalize_connector(source_row.get("end_connector"))
        start_pin_text = str(source_row.get("start_pin") or "").strip()
        end_pin_text = str(source_row.get("end_pin") or "").strip()
        start_pins = parse_pins(source_row.get("start_pin"))
        end_pins = parse_pins(source_row.get("end_pin"))
        remark = source_row.get("remark", "")
        special_name = extract_special_point_name(source_row)
        special_point = get_special_point_info(
            start_connector,
            start_pins,
            end_connector,
            end_pins,
            special_name,
        )

        if special_point:
            connector, pins = special_point
            special_row = build_special_point_row(
                row_number,
                connector,
                pins,
                special_name,
                remark,
                special_name_counts,
            )
            preview_rows.append(special_row)
            warnings.append(
                f"应用特殊点位规则：{special_row['start']} -> {'；'.join(special_row['ends'])}"
            )
            row_number += 1

            if limit is not None and len(preview_rows) >= limit:
                return preview_rows, warnings

            continue

        if not start_connector or not end_connector:
            warnings.append(f"第 {index} 条预览数据缺少标准化后的起点或终点连接器，已跳过")
            continue

        if not start_pins or not end_pins:
            warnings.append(f"第 {index} 条预览数据缺少可配对的起点或终点针脚，已跳过")
            continue

        if len(start_pins) != len(end_pins):
            warnings.append(
                f"第 {index} 条数据跳过多对一/数量不一致行：起点针脚 {start_pin_text}，终点针脚 {end_pin_text}"
            )
            continue

        for pair_index in range(len(start_pins)):
            preview_rows.append({
                "net": f"Net{row_number}",
                "sub": f"*Sub {row_number}",
                "start": format_endpoint(start_connector, start_pins[pair_index]),
                "end": format_endpoint(end_connector, end_pins[pair_index]),
                "remark": remark,
            })
            row_number += 1

            if limit is not None and len(preview_rows) >= limit:
                return preview_rows, warnings

    return preview_rows, warnings


def extract_special_point_name(row):
    for field in SPECIAL_POINT_FIELDS:
        text = str(row.get(field) or "")
        for keyword in SPECIAL_POINT_KEYWORDS:
            if keyword in text:
                return keyword

    return ""


def has_special_point_name(row):
    return bool(extract_special_point_name(row))


def get_special_point_info(start_connector, start_pins, end_connector, end_pins, special_name):
    if not special_name:
        return None

    if end_connector and end_pins:
        return end_connector, end_pins

    if start_connector and start_pins:
        return start_connector, start_pins

    return None


def count_special_point_names(source_rows):
    counts = Counter()
    for source_row in source_rows:
        if get_note_row_text(source_row):
            continue

        start_connector = normalize_connector(source_row.get("start_connector"))
        end_connector = normalize_connector(source_row.get("end_connector"))
        start_pins = parse_pins(source_row.get("start_pin"))
        end_pins = parse_pins(source_row.get("end_pin"))
        special_name = extract_special_point_name(source_row)
        special_point = get_special_point_info(
            start_connector,
            start_pins,
            end_connector,
            end_pins,
            special_name,
        )

        if special_point:
            connector, _ = special_point
            counts[(connector, special_name)] += 1

    return counts


def build_special_point_row(row_number, connector, pins, special_name, remark, special_name_counts):
    start_name = build_special_start_name(connector, special_name, pins, special_name_counts[(connector, special_name)])
    ends = [format_endpoint(connector, pin) for pin in pins]

    return {
        "net": f"Net{row_number}",
        "sub": f"*Sub {row_number}",
        "start": start_name,
        "end": ends[0],
        "ends": ends,
        "remark": remark,
    }


def build_special_start_name(connector, special_name, pins, name_count):
    if len(pins) == 1 and name_count == 1:
        return format_endpoint(connector, special_name)

    pin_suffix = ",".join(pins)
    return format_endpoint(connector, f"{special_name}{pin_suffix}")


def get_note_row_text(row):
    texts = []
    for value in row.values():
        text = str(value or "").strip()
        if text:
            texts.append(text)

    joined_text = " ".join(texts)
    if NOTE_TEXT_PATTERN.search(joined_text):
        return joined_text

    return ""


def format_endpoint(connector, pin):
    return f"{connector}:{pin}"
