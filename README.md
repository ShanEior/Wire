# Wire

> 线缆点位测试表转换引擎 — 将人工接线 Excel 表自动转换为测试仪可识别的标准编程表。

## 项目结构

```text
wire/
├── backend/
│   ├── app.py                         # Flask 入口，路由与 API 编排
│   ├── desktop.py                     # PyWebView 桌面壳
│   ├── requirements.txt
│   ├── services/
│   │   ├── excel_reader.py            # Excel 文件读取与 Sheet 解析
│   │   ├── merged_cell_handler.py     # 合并单元格检测与填充
│   │   ├── column_detector.py         # 表头定位与字段列映射
│   │   ├── connector_normalizer.py    # 连接器名称标准化
│   │   ├── pin_parser.py              # 针脚拆分与规范化
│   │   ├── cable_converter.py         # 核心转换管线（接线表 → 编程表）
│   │   └── excel_writer.py            # 编程表 Excel 输出
│   ├── uploads/                       # 上传文件暂存
│   └── outputs/                       # 转换结果输出
├── frontend/
│   ├── src/
│   │   ├── views/
│   │   │   ├── UploadView.vue         # 上传页
│   │   │   ├── PreviewView.vue        # 解析预览页
│   │   │   └── ResultView.vue         # 转换完成页
│   │   ├── api/fileApi.js             # 后端 API 封装
│   │   ├── router/index.js            # 前端路由
│   │   └── App.vue                    # 根组件
│   ├── index.html
│   ├── vite.config.js
│   └── package.json
├── docs/
│   ├── spec.md                        # 产品规格说明书
│   ├── DEV_LOG.md
│   └── TODO.md
├── build_exe.bat                      # PyInstaller 打包脚本
├── dianlan.spec                       # PyInstaller 配置
├── setup.iss                          # Inno Setup 安装包配置
└── dist/Wire.zip                      # 打包产物
```

### 数据流

```text
Excel 上传 → 解析 Sheet → 检测合并单元格 → 识别字段列
    → 标准化连接器 → 拆分针脚 → 生成 Net/Sub 表 → 导出编程表
```

每个阶段由独立的 service 模块承担，管线可组合、可替换。

## 技术栈

| 层       | 技术                           |
| -------- | ------------------------------ |
| 后端引擎 | Python · Flask · pandas · openpyxl |
| 前端界面 | Vue 3 · Element Plus · Vite    |
| 桌面封装 | PyWebView · PyInstaller        |
| 安装打包 | Inno Setup                     |

## 快速启动

### 后端

```bash
cd backend
pip install -r requirements.txt
python app.py
```

健康检查：

```http
GET /api/health
```

### 前端

```bash
cd frontend
npm install
npm run dev
```

## API

| 方法 | 端点                       | 说明                 |
| ---- | -------------------------- | -------------------- |
| GET  | `/api/health`              | 健康检查             |
| POST | `/api/files/upload`        | 上传 Excel 并解析    |
| POST | `/api/files/convert`       | 确认转换             |
| GET  | `/api/files/download/:id`  | 下载转换结果         |

## 转换规则概要

- **合并单元格**：自动检测并向下填充，保证每行数据完整
- **连接器标准化**：去除括号型号 → `-` 替换为 `_` → 清空白字符
- **针脚拆分**：逗号分隔值自动展开（支持中/英文逗号）
- **特殊标记**：散线插孔、接地片、接外壳、短接等自动识别并标记
- **编号生成**：输出按 Sheet 独立编号，`Net1 · *Sub 1` 起始
