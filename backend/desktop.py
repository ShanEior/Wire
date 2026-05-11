from pathlib import Path
from threading import Thread
import time

import requests
import webview

from app import app, copy_output_file, copy_output_zip, get_output_record, get_server_port, start_flask_server


class DesktopBridge:
    def save_output_file(self, output_file_id):
        output_record = get_output_record(output_file_id)
        if not output_record:
            return {"success": False, "error": "导出文件不存在或已过期"}

        window = webview.windows[0]
        target_path = window.create_file_dialog(
            webview.SAVE_DIALOG,
            save_filename=output_record["output_filename"],
            file_types=("Excel 文件 (*.xlsx)",),
        )
        if not target_path:
            return {"success": False, "cancelled": True}

        saved_path = copy_output_file(output_file_id, target_path)
        return {"success": True, "saved_path": str(saved_path)}

    def save_output_zip(self, output_file_ids):
        window = webview.windows[0]
        target_path = window.create_file_dialog(
            webview.SAVE_DIALOG,
            save_filename="converted_batch.zip",
            file_types=("Zip 文件 (*.zip)",),
        )
        if not target_path:
            return {"success": False, "cancelled": True}

        saved_path = copy_output_zip(output_file_ids, target_path)
        return {"success": True, "saved_path": str(saved_path)}


def wait_for_server(url, timeout=15):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            response = requests.get(f"{url}/api/health", timeout=1)
            if response.ok:
                return
        except requests.RequestException:
            time.sleep(0.2)
    raise RuntimeError("本地服务启动超时")


def run_desktop():
    port = get_server_port()
    url = f"http://127.0.0.1:{port}"

    server_thread = Thread(target=start_flask_server, args=(port,), daemon=True)
    server_thread.start()
    wait_for_server(url)

    webview.create_window("线缆点位测试表转换软件", url, js_api=DesktopBridge(), width=1200, height=780)
    webview.start()


if __name__ == "__main__":
    run_desktop()
