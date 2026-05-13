from io import BytesIO
from pathlib import Path
from threading import Timer
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile
import os
import shutil
import socket
import sys
import traceback
import webbrowser

from flask import Flask, jsonify, request, send_file, send_from_directory
from flask_cors import CORS
from openpyxl.utils import column_index_from_string
from werkzeug.utils import secure_filename

from services.cable_converter import build_all_rows, build_preview_rows, has_short_circuit_source_row, has_special_point_name
from services.column_detector import detect_columns
from services.excel_reader import ExcelReadError, read_workbook
from services.excel_writer import write_converted_workbook

APP_NAME = "dianlan"
BASE_DIR = Path(__file__).resolve().parent
ALLOWED_EXTENSIONS = {"xlsx", "xls"}


def get_resource_root():
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return BASE_DIR.parent


def get_frontend_dist_dir():
    return get_resource_root() / "frontend" / "dist"


def get_data_root():
    local_app_data = Path(os.getenv("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    return local_app_data / APP_NAME


def ensure_runtime_directories():
    upload_dir = get_data_root() / "uploads"
    output_dir = get_data_root() / "outputs"
    upload_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    return upload_dir, output_dir


UPLOAD_DIR, OUTPUT_DIR = ensure_runtime_directories()
FRONTEND_DIST_DIR = get_frontend_dist_dir()
FRONTEND_ASSETS_DIR = FRONTEND_DIST_DIR / "assets"

app = Flask(__name__, static_folder=str(FRONTEND_DIST_DIR), static_url_path="")
CORS(app)

uploaded_files = {}
converted_files = {}


def build_batch_response(batch_id, items):
    success_count = sum(1 for item in items if item.get("success"))
    failure_count = len(items) - success_count
    return {
        "batch_id": batch_id,
        "total_count": len(items),
        "success_count": success_count,
        "failure_count": failure_count,
        "items": items,
    }


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def generate_file_id(filename):
    suffix = Path(filename).suffix.lower()
    return f"file_{uuid4().hex}{suffix}"


def build_output_filename(filename):
    path = Path(filename)
    stem = path.stem
    if not stem.startswith("（新）"):
        stem = f"（新）{stem}"
    return f"{stem}编程表.xlsx"


def build_saved_filename(file_id, original_filename):
    original_path = Path(original_filename)
    suffix = original_path.suffix.lower()
    safe_filename = secure_filename(original_filename)
    safe_path = Path(safe_filename) if safe_filename else None

    if safe_path and safe_path.stem and safe_path.suffix.lower() == suffix:
        return f"{Path(file_id).stem}_{safe_filename}"

    return f"{Path(file_id).stem}{suffix}"


def build_parse_result(file_path):
    sheets = []
    warnings = []
    valid_sheet_count = 0
    parsed_sheets = []

    for sheet in read_workbook(file_path):
        rows = sheet["data"]
        detection = detect_columns(rows)
        matched_columns = detection["matched_columns"]
        header_row = detection["header_row"]
        valid = detection["valid"]
        source_rows = []
        source_preview_rows = []
        converted_preview_rows = []

        if valid:
            source_rows = build_source_rows(rows, header_row, matched_columns)
            source_preview_rows = source_rows[:20]
            if source_rows:
                valid_sheet_count += 1
                converted_preview_rows, preview_warnings = build_preview_rows(
                    source_rows,
                    matched_columns,
                    limit=20,
                )
                warnings.extend(f"Sheet {sheet['sheet_name']}：{warning}" for warning in preview_warnings)
            else:
                valid = False
                warnings.append(f"Sheet {sheet['sheet_name']} 未识别到有效数据行")
        else:
            warnings.append(f"Sheet {sheet['sheet_name']} 未识别到起点/终点插件和针脚关键字段")

        parsed_sheets.append({
            "sheet_name": sheet["sheet_name"],
            "valid": valid,
            "header_row": header_row,
            "matched_columns": matched_columns,
            "source_rows": source_rows,
        })
        sheets.append({
            "sheet_name": sheet["sheet_name"],
            "valid": valid,
            "header_row": header_row,
            "row_count": len(source_rows),
            "matched_columns": matched_columns,
            "source_preview_rows": source_preview_rows,
            "converted_preview_rows": converted_preview_rows,
        })

    errors = []
    if valid_sheet_count == 0:
        errors.append("未识别到有效 Sheet")

    return sheets, warnings, errors, parsed_sheets


def build_source_rows(rows, header_row, matched_columns):
    source_rows = []
    field_columns = {
        field: column_index_from_string(column_letter) - 1
        for field, column_letter in matched_columns.items()
    }

    for row in rows[header_row:]:
        item = {
            "start_connector": get_row_value(row, field_columns.get("start_connector")),
            "start_pin": get_row_value(row, field_columns.get("start_pin")),
            "start_content": get_row_value(row, field_columns.get("start_content")),
            "end_connector": get_row_value(row, field_columns.get("end_connector")),
            "end_pin": get_row_value(row, field_columns.get("end_pin")),
            "end_content": get_row_value(row, field_columns.get("end_content")),
            "signal_type": get_row_value(row, field_columns.get("signal_type")),
            "remark": get_row_value(row, field_columns.get("remark")),
        }

        if is_valid_source_row(item):
            source_rows.append(item)

    return source_rows


def get_row_value(row, column_index):
    if column_index is None or column_index >= len(row):
        return ""
    return row[column_index]


def is_valid_source_row(row):
    has_connector = bool(row["start_connector"] or row["end_connector"])
    has_pin = bool(row["start_pin"] or row["end_pin"])
    has_special_point = has_special_point_name(row)
    has_short_circuit = has_short_circuit_source_row(row)
    return has_connector and (has_pin or has_special_point or has_short_circuit)


def build_upload_error_response(message):
    return jsonify({
        "error": message,
        "errors": [message],
    }), 400


def get_upload_files():
    files = request.files.getlist("files")
    if files:
        return files

    file = request.files.get("file")
    if file:
        return [file]

    return []


def process_upload_item(file):
    original_filename = file.filename or ""

    if original_filename == "":
        return {
            "success": False,
            "filename": "",
            "warnings": [],
            "errors": ["未选择文件"],
        }

    if not allowed_file(original_filename):
        return {
            "success": False,
            "filename": original_filename,
            "warnings": [],
            "errors": ["仅支持 .xlsx 或 .xls 文件"],
        }

    file_id = generate_file_id(original_filename)
    saved_filename = build_saved_filename(file_id, original_filename)
    save_path = UPLOAD_DIR / saved_filename
    file.save(save_path)

    if not save_path.exists():
        return {
            "success": False,
            "filename": original_filename,
            "warnings": [],
            "errors": [f"Excel 文件保存失败: {save_path}"],
        }

    try:
        sheets, warnings, errors, parsed_sheets = build_parse_result(save_path)
    except ExcelReadError as error:
        message = str(error)
        print(f"[process_upload_item] Excel 读取失败: {save_path}")
        traceback.print_exc()
        return {
            "success": False,
            "filename": original_filename,
            "warnings": [],
            "errors": [message],
        }
    except Exception as error:
        message = f"Excel 文件读取失败: {error}"
        print(f"[process_upload_item] Excel 读取失败: {save_path}")
        traceback.print_exc()
        return {
            "success": False,
            "filename": original_filename,
            "warnings": [],
            "errors": [message],
        }

    uploaded_files[file_id] = {
        "filename": original_filename,
        "saved_filename": saved_filename,
        "path": str(save_path),
        "parsed_sheets": parsed_sheets,
    }

    return {
        "success": True,
        "file_id": file_id,
        "filename": original_filename,
        "sheets": sheets,
        "warnings": warnings,
        "errors": errors,
    }


def get_convert_file_ids(data):
    file_ids = data.get("file_ids")
    if isinstance(file_ids, list):
        return [file_id for file_id in file_ids if file_id]

    file_id = data.get("file_id")
    if file_id:
        return [file_id]

    return []


def process_convert_item(file_id):
    upload_record = uploaded_files.get(file_id)
    if not upload_record:
        return {
            "success": False,
            "file_id": file_id,
            "filename": "",
            "warnings": [],
            "errors": ["file_id 不存在"],
        }

    export_sheets = []
    warnings = []

    for sheet in upload_record.get("parsed_sheets", []):
        if not sheet.get("valid"):
            continue

        sheet_warnings = []
        all_rows = build_all_rows(
            sheet.get("source_rows", []),
            sheet.get("matched_columns", {}),
            warnings=sheet_warnings,
        )
        warnings.extend(f"Sheet {sheet['sheet_name']}：{warning}" for warning in sheet_warnings)

        export_sheets.append({
            "sheet_name": sheet["sheet_name"],
            "rows": all_rows,
        })

    if not export_sheets:
        return {
            "success": False,
            "file_id": file_id,
            "filename": upload_record["filename"],
            "warnings": warnings,
            "errors": ["未识别到可导出的有效 Sheet"],
        }

    filename = upload_record["filename"]
    output_file_id = f"output_{uuid4().hex}"
    output_filename = build_output_filename(filename)
    output_path = OUTPUT_DIR / f"{output_file_id}_{output_filename}"

    try:
        write_converted_workbook(output_path, export_sheets)
    except Exception as error:
        print(f"[process_convert_item] Excel 写入失败: {output_path}")
        traceback.print_exc()
        return {
            "success": False,
            "file_id": file_id,
            "filename": filename,
            "warnings": warnings,
            "errors": [f"Excel 文件写入失败: {error}"],
        }

    converted_files[output_file_id] = {
        "file_id": file_id,
        "output_filename": output_filename,
        "path": str(output_path),
    }

    return {
        "success": True,
        "file_id": file_id,
        "filename": filename,
        "output_file_id": output_file_id,
        "output_filename": output_filename,
        "warnings": warnings,
        "errors": [],
    }


def build_zip_filename():
    return f"converted_batch_{uuid4().hex[:8]}.zip"


def get_output_record(output_file_id):
    output_record = converted_files.get(output_file_id)
    if not output_record:
        return None

    output_path = Path(output_record["path"])
    if not output_path.exists():
        return None

    return {
        "output_file_id": output_file_id,
        "output_filename": output_record["output_filename"],
        "path": str(output_path),
    }


def create_zip_path(output_file_ids, zip_filename=None):
    zip_name = zip_filename or build_zip_filename()
    zip_path = OUTPUT_DIR / zip_name

    with ZipFile(zip_path, "w", compression=ZIP_DEFLATED) as zip_file:
        for output_file_id in output_file_ids:
            output_record = get_output_record(output_file_id)
            if not output_record:
                continue
            zip_file.write(output_record["path"], arcname=output_record["output_filename"])

    return zip_path


def copy_output_file(output_file_id, target_path):
    output_record = get_output_record(output_file_id)
    if not output_record:
        raise FileNotFoundError("导出文件不存在或已过期")

    destination = Path(target_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(output_record["path"], destination)
    return destination


def copy_output_zip(output_file_ids, target_path):
    zip_path = create_zip_path(output_file_ids)
    destination = Path(target_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(zip_path, destination)
    return destination


def create_zip_bytes(output_file_ids):
    zip_buffer = BytesIO()
    with ZipFile(zip_buffer, "w", compression=ZIP_DEFLATED) as zip_file:
        for output_file_id in output_file_ids:
            output_record = converted_files.get(output_file_id)
            if not output_record:
                continue

            output_path = Path(output_record["path"])
            if not output_path.exists():
                continue

            zip_file.write(output_path, arcname=output_record["output_filename"])

    zip_buffer.seek(0)
    return zip_buffer


def get_server_port():
    env_port = os.getenv("DIANLAN_PORT", "").strip()
    if env_port:
        try:
            return int(env_port)
        except ValueError as error:
            raise RuntimeError("环境变量 DIANLAN_PORT 不是有效端口") from error

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as temp_socket:
        temp_socket.bind(("127.0.0.1", 0))
        temp_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        return temp_socket.getsockname()[1]


def should_open_browser():
    return os.getenv("DIANLAN_OPEN_BROWSER", "1") != "0"


def get_frontend_index_path():
    return FRONTEND_DIST_DIR / "index.html"


def start_flask_server(port):
    app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False)


def run_server(open_browser=True):
    port = get_server_port()
    url = f"http://127.0.0.1:{port}"

    print(f"[dianlan] upload dir: {UPLOAD_DIR}")
    print(f"[dianlan] output dir: {OUTPUT_DIR}")
    print(f"[dianlan] frontend dist: {FRONTEND_DIST_DIR}")
    print(f"[dianlan] listening on {url}")

    if open_browser and should_open_browser():
        Timer(1, open_browser_url, args=(url,)).start()

    start_flask_server(port)


def open_browser_url(url):
    webbrowser.open(url)


def has_frontend_build():
    return get_frontend_index_path().exists()


def serve_spa_entry():
    index_path = get_frontend_index_path()
    if not index_path.exists():
        return jsonify({
            "error": "前端构建文件不存在，请先执行前端打包。",
            "frontend_dist": str(FRONTEND_DIST_DIR),
        }), 503
    return send_from_directory(FRONTEND_DIST_DIR, "index.html")


@app.get("/api/health")
def health_check():
    return jsonify({
        "status": "ok",
        "message": "backend is running",
        "frontend_dist": str(FRONTEND_DIST_DIR),
        "has_frontend_build": has_frontend_build(),
        "upload_dir": str(UPLOAD_DIR),
        "output_dir": str(OUTPUT_DIR),
    })


@app.post("/api/files/upload")
def upload_file():
    files = get_upload_files()
    if not files:
        return jsonify({"error": "未上传文件"}), 400

    items = [process_upload_item(file) for file in files]
    batch_response = build_batch_response(f"upload_{uuid4().hex}", items)

    if batch_response["success_count"] == 0:
        return jsonify({
            **batch_response,
            "error": "全部文件解析失败",
        }), 400

    return jsonify(batch_response)


@app.post("/api/files/convert")
def convert_file():
    data = request.get_json(silent=True) or {}
    file_ids = get_convert_file_ids(data)

    if not file_ids:
        return jsonify({"error": "缺少 file_id 或 file_ids"}), 400

    items = [process_convert_item(file_id) for file_id in file_ids]
    batch_response = build_batch_response(f"convert_{uuid4().hex}", items)

    if batch_response["success_count"] == 0:
        return jsonify({
            **batch_response,
            "error": "全部文件转换失败",
        }), 400

    return jsonify(batch_response)


@app.get("/api/files/download/<output_file_id>")
def download_file(output_file_id):
    if output_file_id not in converted_files:
        return jsonify({"error": "output_file_id 不存在"}), 404

    output_record = converted_files[output_file_id]
    output_path = Path(output_record["path"])
    if not output_path.exists():
        return jsonify({"error": "导出文件不存在或已过期"}), 404

    return send_file(
        output_path,
        as_attachment=True,
        download_name=output_record["output_filename"],
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@app.post("/api/files/download-zip")
def download_zip():
    data = request.get_json(silent=True) or {}
    output_file_ids = data.get("output_file_ids")

    if not isinstance(output_file_ids, list) or not output_file_ids:
        return jsonify({"error": "缺少 output_file_ids"}), 400

    zip_buffer = create_zip_bytes(output_file_ids)
    zip_filename = build_zip_filename()

    return send_file(
        zip_buffer,
        as_attachment=True,
        download_name=zip_filename,
        mimetype="application/zip",
    )


@app.get("/api/files/output/<output_file_id>")
def get_output_file_info(output_file_id):
    output_record = get_output_record(output_file_id)
    if not output_record:
        return jsonify({"error": "output_file_id 不存在"}), 404

    return jsonify(output_record)


@app.post("/api/files/prepare-zip")
def prepare_zip_file():
    data = request.get_json(silent=True) or {}
    output_file_ids = data.get("output_file_ids")

    if not isinstance(output_file_ids, list) or not output_file_ids:
        return jsonify({"error": "缺少 output_file_ids"}), 400

    zip_filename = build_zip_filename()
    zip_path = create_zip_path(output_file_ids, zip_filename)

    return jsonify({
        "output_file_id": f"zip_{uuid4().hex}",
        "zip_filename": zip_path.name,
        "path": str(zip_path),
    })


@app.get("/")
def serve_index():
    return serve_spa_entry()


@app.get("/assets/<path:asset_path>")
def serve_frontend_asset(asset_path):
    asset_file = FRONTEND_ASSETS_DIR / asset_path
    if not asset_file.exists():
        return jsonify({"error": "静态资源不存在"}), 404
    return send_from_directory(FRONTEND_ASSETS_DIR, asset_path)


@app.get("/<path:path>")
def serve_frontend_route(path):
    if path.startswith("api/"):
        return jsonify({"error": "接口不存在"}), 404

    static_file = FRONTEND_DIST_DIR / path
    if static_file.is_file():
        return send_from_directory(FRONTEND_DIST_DIR, path)

    return serve_spa_entry()


if __name__ == "__main__":
    run_server()
