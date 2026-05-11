<template>
  <div class="preview-page">
    <el-card v-if="!uploadResult" class="section-card" shadow="never">
      <el-empty description="暂无解析结果，请先上传文件">
        <el-button type="primary" @click="goUpload">返回上传页</el-button>
      </el-empty>
    </el-card>

    <template v-else>
      <el-card class="section-card" shadow="never">
        <template #header>
          <div class="card-header top-header">
            <div>
              <h2>解析预览</h2>
              <p class="card-description">支持多文件统一预览，可勾选参与转换的文件后批量生成结果。</p>
            </div>
            <el-radio-group v-model="viewMode" size="small">
              <el-radio-button label="simple">精简</el-radio-button>
              <el-radio-button label="detailed">详细</el-radio-button>
            </el-radio-group>
          </div>
        </template>

        <el-alert
          v-if="errorMessage"
          class="message-alert"
          :title="errorMessage"
          type="error"
          show-icon
          :closable="false"
        />

        <div v-if="loading" class="progress-panel">
          <div class="progress-header">
            <span class="progress-title">正在转换文件</span>
            <el-tag type="warning" effect="plain">处理中</el-tag>
          </div>
          <el-progress :percentage="convertProgress" :show-text="true" :stroke-width="14" />
          <div class="progress-steps">
            <span class="progress-step active">已提交转换请求</span>
            <span class="progress-step active">正在生成导出数据</span>
            <span class="progress-step active">正在写入 Excel</span>
          </div>
          <p class="progress-tip">转换进度会在处理完成后自动进入结果页，请稍候。</p>
        </div>

        <div class="summary-grid batch-summary-grid">
          <div class="summary-item small">
            <span class="summary-label">总文件数</span>
            <strong class="summary-value">{{ totalCount }}</strong>
          </div>
          <div class="summary-item small">
            <span class="summary-label">解析成功</span>
            <strong class="summary-value">{{ successCount }}</strong>
          </div>
          <div class="summary-item small">
            <span class="summary-label">解析失败</span>
            <strong class="summary-value">{{ failureCount }}</strong>
          </div>
          <div class="summary-item small">
            <span class="summary-label">总警告数</span>
            <strong class="summary-value">{{ totalWarningCount }}</strong>
          </div>
        </div>

        <div class="file-panel">
          <div class="file-panel-header">
            <h3>文件列表</h3>
            <p>勾选需要参与转换的文件，并切换查看当前文件的 Sheet 预览。</p>
          </div>

          <el-table :data="items" border empty-text="暂无解析文件">
            <el-table-column width="70" align="center">
              <template #header>
                <span>转换</span>
              </template>
              <template #default="scope">
                <el-checkbox
                  :model-value="selectedFileIds.includes(scope.row.file_id)"
                  :disabled="!scope.row.success || !scope.row.file_id || loading"
                  @change="toggleSelectedFile(scope.row.file_id, $event)"
                />
              </template>
            </el-table-column>
            <el-table-column label="文件名" min-width="220">
              <template #default="scope">
                <el-button
                  link
                  type="primary"
                  :disabled="!scope.row.success"
                  @click="setCurrentFile(scope.row.file_id)"
                >
                  {{ scope.row.filename || '未命名文件' }}
                </el-button>
              </template>
            </el-table-column>
            <el-table-column label="状态" width="100">
              <template #default="scope">
                <el-tag :type="scope.row.success ? 'success' : 'danger'">{{ scope.row.success ? '成功' : '失败' }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="有效 Sheet" width="120">
              <template #default="scope">{{ getValidSheetCount(scope.row) }}</template>
            </el-table-column>
            <el-table-column label="警告数" width="100">
              <template #default="scope">{{ scope.row.warnings?.length || 0 }}</template>
            </el-table-column>
            <el-table-column label="错误信息" min-width="220">
              <template #default="scope">
                <span>{{ (scope.row.errors || []).join('；') || '-' }}</span>
              </template>
            </el-table-column>
          </el-table>
        </div>

        <template v-if="currentFile">
          <template v-if="viewMode === 'simple'">
            <div class="summary-grid current-file-summary">
              <div class="summary-item">
                <span class="summary-label">当前文件</span>
                <strong class="summary-value">{{ currentFile.filename }}</strong>
              </div>
              <div class="summary-item small">
                <span class="summary-label">有效 Sheet</span>
                <strong class="summary-value">{{ validSheetCount }}</strong>
              </div>
              <div class="summary-item small">
                <span class="summary-label">警告数量</span>
                <strong class="summary-value">{{ warningCount }}</strong>
              </div>
            </div>

            <div class="sheet-switcher">
              <span class="switcher-label">当前 Sheet</span>
              <el-select
                v-model="currentSheetName"
                class="sheet-select"
                placeholder="请选择 Sheet"
                :disabled="validSheets.length === 0 || loading"
              >
                <el-option
                  v-for="sheet in validSheets"
                  :key="sheet.sheet_name"
                  :label="sheet.sheet_name"
                  :value="sheet.sheet_name"
                />
              </el-select>
            </div>

            <div v-if="currentSheet" class="sheet-preview">
              <div class="sheet-preview-header">
                <div>
                  <h3>{{ currentSheet.sheet_name }}</h3>
                  <p>仅展示转换后的预览结果，方便快速核对导出内容。</p>
                </div>
              </div>

              <el-table
                :data="currentSheet.converted_preview_rows || []"
                border
                height="420"
                empty-text="当前 Sheet 暂无转换结果预览"
              >
                <el-table-column prop="net" label="Net" width="120" />
                <el-table-column prop="sub" label="Sub" width="120" />
                <el-table-column prop="start" label="Start" min-width="220" />
                <el-table-column label="End" min-width="220">
                  <template #default="scope">{{ formatEnd(scope.row) }}</template>
                </el-table-column>
                <el-table-column prop="remark" label="Remark" min-width="160" />
              </el-table>
            </div>

            <el-empty
              v-else
              class="sheet-empty"
              description="暂无可预览的有效 Sheet，请切换到详细模式查看解析信息"
            />

            <el-alert
              v-if="warningCount > 0"
              class="inline-tip"
              :title="`当前文件共有 ${warningCount} 条警告，可切换到详细模式查看全部内容。`"
              type="warning"
              show-icon
              :closable="false"
            />
          </template>

          <template v-else>
            <el-card class="section-card inner-card" shadow="never">
              <template #header>
                <div class="card-header">
                  <div>
                    <h3>{{ currentFile.filename }}</h3>
                    <p class="card-description">file_id：{{ currentFile.file_id || '-' }}</p>
                  </div>
                </div>
              </template>

              <el-card v-for="sheet in sheets" :key="sheet.sheet_name" class="section-card inner-sheet-card" shadow="never">
                <template #header>
                  <div class="card-header">
                    <h3>{{ sheet.sheet_name }}</h3>
                    <el-tag :type="sheet.valid ? 'success' : 'info'">{{ sheet.valid ? '有效' : '未识别' }}</el-tag>
                  </div>
                </template>

                <el-descriptions class="sheet-info" :column="2" border>
                  <el-descriptions-item label="表头行">{{ sheet.header_row }}</el-descriptions-item>
                  <el-descriptions-item label="行数">{{ sheet.row_count }}</el-descriptions-item>
                </el-descriptions>

                <div class="detail-section">
                  <h4>字段识别结果</h4>
                  <el-table
                    :data="matchedColumnRows(sheet.matched_columns)"
                    border
                    size="small"
                    empty-text="暂无字段识别结果"
                  >
                    <el-table-column prop="field" label="字段" />
                    <el-table-column prop="column" label="列" width="120" />
                  </el-table>
                </div>

                <div class="detail-section">
                  <h4>原始数据预览</h4>
                  <el-table
                    :data="sheet.source_preview_rows || []"
                    border
                    size="small"
                    height="320"
                    empty-text="暂无原始数据预览"
                  >
                    <el-table-column prop="start_connector" label="起点插件" min-width="160" />
                    <el-table-column prop="start_pin" label="起点针脚" width="100" />
                    <el-table-column prop="start_content" label="起点内容" min-width="160" />
                    <el-table-column prop="end_connector" label="终点插件" min-width="160" />
                    <el-table-column prop="end_pin" label="终点针脚" width="100" />
                    <el-table-column prop="end_content" label="终点内容" min-width="160" />
                    <el-table-column prop="signal_type" label="信号性质" width="100" />
                    <el-table-column prop="remark" label="备注" min-width="120" />
                  </el-table>
                </div>

                <div class="detail-section">
                  <h4>转换结果预览</h4>
                  <el-table
                    :data="sheet.converted_preview_rows || []"
                    border
                    size="small"
                    height="320"
                    empty-text="暂无转换结果预览"
                  >
                    <el-table-column prop="net" label="Net" width="120" />
                    <el-table-column prop="sub" label="Sub" width="120" />
                    <el-table-column prop="start" label="Start" min-width="180" />
                    <el-table-column label="End" min-width="220">
                      <template #default="scope">{{ formatEnd(scope.row) }}</template>
                    </el-table-column>
                    <el-table-column prop="remark" label="Remark" min-width="140" />
                  </el-table>
                </div>
              </el-card>

              <el-card class="section-card inner-sheet-card" shadow="never">
                <template #header>
                  <h3>提示信息</h3>
                </template>

                <el-alert
                  v-for="warning in warnings"
                  :key="warning"
                  class="message-alert"
                  :title="warning"
                  type="warning"
                  show-icon
                  :closable="false"
                />
                <el-alert
                  v-for="error in errors"
                  :key="error"
                  class="message-alert"
                  :title="error"
                  type="error"
                  show-icon
                  :closable="false"
                />
                <el-empty v-if="warnings.length === 0 && errors.length === 0" description="暂无警告或错误" />
              </el-card>
            </el-card>
          </template>
        </template>

        <el-empty
          v-else
          class="sheet-empty"
          description="暂无可预览的成功文件，请返回上传页重新选择 Excel"
        />
      </el-card>

      <div class="actions">
        <el-button size="large" :disabled="loading" @click="goUpload">返回重新上传</el-button>
        <el-button type="primary" size="large" :loading="loading" @click="handleConfirmConvert">确认转换</el-button>
      </div>
    </template>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { convertFiles } from '../api/fileApi'

const router = useRouter()
const loading = ref(false)
const errorMessage = ref('')
const uploadResult = ref(readUploadResult())
const viewMode = ref('simple')
const convertProgress = ref(0)
const currentFileId = ref('')
const selectedFileIds = ref([])
let convertTimer = null

const items = computed(() => uploadResult.value?.items || [])
const successItems = computed(() => items.value.filter((item) => item.success && item.file_id))
const totalCount = computed(() => uploadResult.value?.total_count || items.value.length)
const successCount = computed(() => uploadResult.value?.success_count || successItems.value.length)
const failureCount = computed(() => uploadResult.value?.failure_count || Math.max(0, totalCount.value - successCount.value))
const totalWarningCount = computed(() => items.value.reduce((count, item) => count + (item.warnings?.length || 0), 0))
const currentFile = computed(() => {
  if (!currentFileId.value) {
    return successItems.value[0] || null
  }

  return successItems.value.find((item) => item.file_id === currentFileId.value) || successItems.value[0] || null
})
const sheets = computed(() => currentFile.value?.sheets || [])
const warnings = computed(() => currentFile.value?.warnings || [])
const errors = computed(() => currentFile.value?.errors || [])
const validSheets = computed(() => sheets.value.filter((sheet) => sheet.valid))
const validSheetCount = computed(() => validSheets.value.length)
const warningCount = computed(() => warnings.value.length)
const currentSheetName = ref('')

const currentSheet = computed(() => {
  if (!currentSheetName.value) {
    return validSheets.value[0] || null
  }

  return validSheets.value.find((sheet) => sheet.sheet_name === currentSheetName.value) || validSheets.value[0] || null
})

watch(
  successItems,
  (nextItems) => {
    if (!nextItems.length) {
      currentFileId.value = ''
      selectedFileIds.value = []
      return
    }

    if (!nextItems.some((item) => item.file_id === currentFileId.value)) {
      currentFileId.value = nextItems[0].file_id
    }

    const nextIds = nextItems.map((item) => item.file_id)
    const keptSelectedIds = selectedFileIds.value.filter((fileId) => nextIds.includes(fileId))
    selectedFileIds.value = keptSelectedIds.length ? keptSelectedIds : nextIds
  },
  { immediate: true },
)

watch(
  validSheets,
  (nextSheets) => {
    if (!nextSheets.length) {
      currentSheetName.value = ''
      return
    }

    if (!nextSheets.some((sheet) => sheet.sheet_name === currentSheetName.value)) {
      currentSheetName.value = nextSheets[0].sheet_name
    }
  },
  { immediate: true },
)

const fieldLabels = {
  start_connector: '起点插件',
  start_pin: '起点针脚',
  start_content: '起点内容',
  end_connector: '终点插件',
  end_pin: '终点针脚',
  end_content: '终点内容',
  signal_type: '信号性质',
  remark: '备注',
}

function normalizeUploadResult(data) {
  if (!data) {
    return null
  }

  if (Array.isArray(data.items)) {
    return data
  }

  if (data.file_id || data.filename || Array.isArray(data.sheets)) {
    return {
      batch_id: `upload_${Date.now()}`,
      total_count: 1,
      success_count: data.file_id ? 1 : 0,
      failure_count: data.file_id ? 0 : 1,
      items: [
        {
          success: Boolean(data.file_id),
          file_id: data.file_id,
          filename: data.filename || '',
          sheets: data.sheets || [],
          warnings: data.warnings || [],
          errors: data.errors || [],
        },
      ],
    }
  }

  return null
}

function readUploadResult() {
  const raw = sessionStorage.getItem('upload_result')
  if (!raw) {
    return null
  }

  try {
    return normalizeUploadResult(JSON.parse(raw))
  } catch {
    return null
  }
}

function matchedColumnRows(matchedColumns = {}) {
  return Object.entries(matchedColumns).map(([field, column]) => ({
    field: fieldLabels[field] || field,
    column,
  }))
}

function getValidSheetCount(item) {
  return (item.sheets || []).filter((sheet) => sheet.valid).length
}

function formatEnd(row) {
  if (Array.isArray(row?.ends) && row.ends.length > 0) {
    return row.ends.join('；')
  }

  return row?.end || ''
}

function setCurrentFile(fileId) {
  currentFileId.value = fileId
}

function toggleSelectedFile(fileId, checked) {
  if (!fileId) {
    return
  }

  if (checked) {
    if (!selectedFileIds.value.includes(fileId)) {
      selectedFileIds.value = [...selectedFileIds.value, fileId]
    }
    return
  }

  selectedFileIds.value = selectedFileIds.value.filter((id) => id !== fileId)
}

function stopConvertProgress() {
  if (convertTimer) {
    clearInterval(convertTimer)
    convertTimer = null
  }
}

function startConvertProgress() {
  stopConvertProgress()
  convertProgress.value = 8
  convertTimer = window.setInterval(() => {
    if (convertProgress.value >= 95) {
      stopConvertProgress()
      return
    }

    const nextStep = convertProgress.value >= 85 ? 1 : 3
    convertProgress.value = Math.min(95, convertProgress.value + nextStep)
  }, 260)
}

function resetConvertProgress() {
  stopConvertProgress()
  convertProgress.value = 0
}

function goUpload() {
  router.push('/upload')
}

async function handleConfirmConvert() {
  if (!selectedFileIds.value.length) {
    errorMessage.value = '请至少勾选一个解析成功的文件后再转换'
    return
  }

  loading.value = true
  errorMessage.value = ''
  resetConvertProgress()
  startConvertProgress()

  try {
    const response = await convertFiles(selectedFileIds.value)
    stopConvertProgress()
    convertProgress.value = 100
    sessionStorage.setItem('convert_result', JSON.stringify(response.data))
    router.push('/result')
  } catch (error) {
    const responseData = error.response?.data
    if (responseData?.total_count > 0) {
      sessionStorage.setItem('convert_result', JSON.stringify(responseData))
      router.push('/result')
      return
    }

    errorMessage.value = responseData?.error || '转换失败，请检查后端服务是否正常运行'
  } finally {
    loading.value = false
    resetConvertProgress()
  }
}

onBeforeUnmount(() => {
  stopConvertProgress()
})
</script>

<style scoped>
.preview-page {
  width: 100%;
}

.section-card {
  margin-bottom: 20px;
  border: none;
  border-radius: 18px;
}

.inner-card,
.inner-sheet-card {
  margin-bottom: 0;
  background: #fafafa;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.top-header {
  flex-wrap: wrap;
}

.card-header h2,
.card-header h3,
.detail-section h4,
.file-panel-header h3 {
  margin: 0;
}

.card-description,
.file-panel-header p {
  margin: 8px 0 0;
  font-size: 14px;
  line-height: 1.6;
  color: #606266;
}

.message-alert {
  margin-bottom: 12px;
}

.progress-panel {
  margin-bottom: 20px;
  padding: 18px 20px;
  border-radius: 14px;
  background: #f8fafc;
  border: 1px solid #e5e7eb;
}

.progress-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}

.progress-title {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
}

.progress-steps {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 14px;
}

.progress-step {
  padding: 6px 12px;
  border-radius: 999px;
  background: #f2f6fc;
  color: #909399;
  font-size: 12px;
}

.progress-step.active {
  background: #ecf5ff;
  color: #409eff;
}

.progress-tip {
  margin: 12px 0 0;
  font-size: 13px;
  line-height: 1.6;
  color: #6b7280;
}

.summary-grid {
  display: grid;
  gap: 16px;
  margin-bottom: 20px;
}

.batch-summary-grid {
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

.current-file-summary {
  grid-template-columns: minmax(0, 2fr) repeat(2, minmax(160px, 1fr));
}

.summary-item {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 18px 20px;
  border-radius: 14px;
  background: #f8fafc;
  border: 1px solid #ebeef5;
}

.summary-item.small {
  justify-content: center;
}

.summary-label,
.switcher-label {
  font-size: 13px;
  color: #909399;
}

.summary-value {
  font-size: 18px;
  line-height: 1.5;
  color: #303133;
  word-break: break-all;
}

.file-panel {
  margin-bottom: 20px;
}

.file-panel-header {
  margin-bottom: 12px;
}

.sheet-switcher {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 20px;
}

.sheet-select {
  width: 320px;
  max-width: 100%;
}

.sheet-preview {
  padding: 20px;
  border-radius: 16px;
  border: 1px solid #ebeef5;
  background: #ffffff;
}

.sheet-preview-header {
  margin-bottom: 16px;
}

.sheet-preview-header h3 {
  margin: 0;
  font-size: 20px;
  color: #303133;
}

.sheet-preview-header p {
  margin: 8px 0 0;
  font-size: 14px;
  color: #606266;
}

.sheet-empty,
.inline-tip {
  margin-top: 20px;
}

.sheet-info {
  margin-bottom: 16px;
}

.detail-section + .detail-section {
  margin-top: 20px;
}

.detail-section h4 {
  margin-bottom: 12px;
  font-size: 16px;
  color: #303133;
}

.actions {
  display: flex;
  justify-content: center;
  gap: 12px;
  margin-top: 28px;
}

@media (max-width: 900px) {
  .batch-summary-grid,
  .current-file-summary {
    grid-template-columns: 1fr;
  }

  .sheet-switcher {
    flex-direction: column;
    align-items: flex-start;
  }

  .sheet-select {
    width: 100%;
  }
}
</style>
