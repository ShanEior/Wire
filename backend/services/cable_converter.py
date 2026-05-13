import re
from collections import Counter

from .connector_normalizer import normalize_connector
from .pin_parser import parse_pins


NOTE_TEXT_PATTERN = re.compile(r"(?:的\d+点一分|一分[二三四]?|点一分|一一对应|点一一对应)")
LABEL_WHITESPACE_PATTERN = re.compile(r"\s+")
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
SHORT_CIRCUIT_KEYWORD = "短接"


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
    index = 0

    while index < len(source_rows):
        source_row = source_rows[index]
        display_index = index + 1
        note_text = get_note_row_text(source_row)
        if note_text:
            warnings.append(f"第 {display_index} 条数据跳过说明行：{note_text}")
            index += 1
            continue

        if is_short_circuit_row(source_row):
            group = collect_short_circuit_group(source_rows, index)

            group_offset = 0
            while group_offset < len(group):
                group_row = group[group_offset]
                if group_offset + 1 < len(group) and is_paired_short_circuit(group_row, group[group_offset + 1]):
                    first_row = group_row
                    second_row = group[group_offset + 1]
                    start = format_endpoint(
                        normalize_connector(first_row.get("start_connector")),
                        parse_pins(first_row.get("start_pin"))[0],
                    )
                    end = format_endpoint(
                        normalize_connector(second_row.get("start_connector")),
                        parse_pins(second_row.get("start_pin"))[0],
                    )
                    preview_rows.append({
                        "net": f"Net{row_number}",
                        "sub": f"*Sub {row_number}",
                        "start": start,
                        "end": end,
                        "remark": SHORT_CIRCUIT_KEYWORD,
                    })
                    warnings.append(f"应用短接配对规则：{start} -> {end}")
                    row_number += 1
                    group_offset += 2
                else:
                    start_connector = normalize_connector(group_row.get("start_connector"))
                    start_pin = parse_pins(group_row.get("start_pin"))[0]
                    label = get_label(group_row)
                    if not label:
                        warnings.append(f"第 {display_index + group_offset} 条短接独立点位缺少备注或内容名称，已跳过")
                        group_offset += 1
                        continue

                    start = format_endpoint(start_connector, label)
                    end = format_endpoint(start_connector, start_pin)
                    preview_rows.append({
                        "net": f"Net{row_number}",
                        "sub": f"*Sub {row_number}",
                        "start": start,
                        "end": end,
                        "remark": SHORT_CIRCUIT_KEYWORD,
                    })
                    warnings.append(f"应用短接独立点位规则：{start} -> {end}")
                    row_number += 1
                    group_offset += 1

                if limit is not None and len(preview_rows) >= limit:
                    return preview_rows, warnings

            index += len(group)
            continue

        start_connector = normalize_connector(source_row.get("start_connector"))
        end_connector = normalize_connector(source_row.get("end_connector"))
        start_pin_text = str(source_row.get("start_pin") or "").strip()
        end_pin_text = str(source_row.get("end_pin") or "").strip()
        start_pins = parse_regular_pins(source_row.get("start_pin"))
        end_pins = parse_regular_pins(source_row.get("end_pin"))
        remark = source_row.get("remark", "")
        special_name = extract_special_point_name(source_row)
        special_point = get_special_point_info(
            start_connector,
            start_pins,
            end_connector,
            end_pins,
            special_name,
            source_row,
        )

        if special_name and not special_point:
            warnings.append(f"第 {display_index} 条数据无法判断特殊点位归属，已跳过：{special_name}")
            index += 1
            continue

        if special_point:
            connector, pins = special_point
            label = get_label(source_row)
            if not label:
                warnings.append(f"第 {display_index} 条特殊点位缺少备注或内容名称，已跳过")
                index += 1
                continue

            special_row = build_special_point_row(
                row_number,
                connector,
                pins,
                label,
                remark,
                special_name_counts,
            )
            preview_rows.append(special_row)
            warnings.append(
                f"应用特殊点位规则：{special_row['start']} -> {' / '.join(special_row['ends'])}"
            )
            row_number += 1

            if limit is not None and len(preview_rows) >= limit:
                return preview_rows, warnings

            index += 1
            continue

        if not start_connector or not end_connector:
            warnings.append(f"第 {display_index} 条预览数据缺少标准化后的起点或终点连接器，已跳过")
            index += 1
            continue

        if not start_pins or not end_pins:
            warnings.append(f"第 {display_index} 条预览数据缺少可配对的起点或终点针脚，已跳过")
            index += 1
            continue

        if len(start_pins) != len(end_pins):
            warnings.append(
                f"第 {display_index} 条数据跳过多对一/数量不一致行：起点针脚 {start_pin_text}，终点针脚 {end_pin_text}"
            )
            index += 1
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

        index += 1

    return preview_rows, warnings


def is_short_circuit_row(row):
    start_connector = normalize_connector(row.get("start_connector"))
    start_pins = parse_pins(row.get("start_pin"))
    end_connector = normalize_connector(row.get("end_connector"))
    end_pins = parse_pins(row.get("end_pin"))
    remark = str(row.get("remark") or "")
    return (
        bool(start_connector)
        and len(start_pins) == 1
        and SHORT_CIRCUIT_KEYWORD in remark
        and (not end_connector or not end_pins)
    )


def collect_short_circuit_group(source_rows, start_index):
    group = []
    for row in source_rows[start_index:]:
        if not is_short_circuit_row(row):
            break
        group.append(row)
    return group


def is_paired_short_circuit(first_row, second_row):
    first_name, first_sign = split_short_circuit_content(first_row.get("start_content"))
    second_name, second_sign = split_short_circuit_content(second_row.get("start_content"))
    return bool(first_name and first_name == second_name and {first_sign, second_sign} == {"+", "-"})


def split_short_circuit_content(value):
    text = str(value or "").strip()
    if not text or text[-1] not in "+-":
        return "", ""

    return text[:-1].strip(), text[-1]


def extract_special_point_name(row):
    for field in SPECIAL_POINT_FIELDS + ("start_pin", "end_pin"):
        text = str(row.get(field) or "")
        for keyword in SPECIAL_POINT_KEYWORDS:
            if keyword in text:
                return keyword

    return ""


def has_special_point_name(row):
    return bool(extract_special_point_name(row))


def has_short_circuit_source_row(row):
    return bool(row.get("start_connector") and row.get("start_pin") and SHORT_CIRCUIT_KEYWORD in str(row.get("remark") or ""))


def get_label(row):
    for field in ("remark", "start_content", "end_content", "start_pin", "end_pin"):
        label = normalize_label(row.get(field))
        if label and contains_special_point_name(label):
            return label

    for field in ("remark", "start_content", "end_content"):
        label = normalize_label(row.get(field))
        if label:
            return label

    return ""


def normalize_label(value):
    if value is None:
        return ""

    text = str(value).strip().replace("\r", " ").replace("\n", " ")
    return LABEL_WHITESPACE_PATTERN.sub(" ", text).strip()


def contains_special_point_name(value):
    text = str(value or "")
    return any(keyword in text for keyword in SPECIAL_POINT_KEYWORDS)


def parse_regular_pins(value):
    if contains_special_point_name(value):
        return []

    return parse_pins(value)


def get_special_point_info(start_connector, start_pins, end_connector, end_pins, special_name, row):
    if not special_name:
        return None

    start_pin_has_special_name = contains_special_point_name(row.get("start_pin"))
    end_pin_has_special_name = contains_special_point_name(row.get("end_pin"))
    start_label_has_special_name = contains_special_point_name(row.get("remark")) or contains_special_point_name(row.get("start_content"))
    end_label_has_special_name = contains_special_point_name(row.get("end_content"))

    if (start_pin_has_special_name or start_label_has_special_name) and end_connector and end_pins:
        return end_connector, end_pins

    if (end_pin_has_special_name or end_label_has_special_name) and start_connector and start_pins:
        return start_connector, start_pins

    if start_pins and not end_pins and start_connector:
        return start_connector, start_pins

    if end_pins and not start_pins and end_connector:
        return end_connector, end_pins

    return None


def count_special_point_names(source_rows):
    counts = Counter()
    for source_row in source_rows:
        if get_note_row_text(source_row) or is_short_circuit_row(source_row):
            continue

        start_connector = normalize_connector(source_row.get("start_connector"))
        end_connector = normalize_connector(source_row.get("end_connector"))
        start_pins = parse_regular_pins(source_row.get("start_pin"))
        end_pins = parse_regular_pins(source_row.get("end_pin"))
        special_name = extract_special_point_name(source_row)
        special_point = get_special_point_info(
            start_connector,
            start_pins,
            end_connector,
            end_pins,
            special_name,
            source_row,
        )

        if special_point:
            connector, _ = special_point
            label = get_label(source_row)
            if label:
                counts[(connector, label)] += 1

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
    if name_count == 1:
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
