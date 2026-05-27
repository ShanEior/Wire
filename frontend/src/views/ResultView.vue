<template>
  <div class="result-page">
    <el-card v-if="!convertResult" class="result-card" shadow="never">
      <el-empty description="暂无转换结果，请先上传并转换文件">
        <el-button type="primary" @click="goUpload">返回上传页</el-button>
      </el-empty>
    </el-card>

    <el-card v-else class="result-card" shadow="never">
      <template #header>
        <div class="card-header">
          <div>
            <h2>转换完成</h2>
            <p class="card-description">支持逐个下载结果文件，也可一键批量下载全部成功的 Excel 文件。</p>
          </div>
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
      <el-alert
        v-if="downloadMessage"
        class="message-alert"
        :title="downloadMessage"
        type="success"
        show-icon
        :closable="false"
      />

      <el-result
        :icon="successItems.length ? 'success' : 'warning'"
        :title="successItems.length ? '批量转换完成' : '暂无成功结果'"
        :sub-title="successItems.length ? '已生成可下载的 Excel 文件' : '本次转换没有可下载文件，请返回上一步检查'"
      />

      <div class="summary-grid">
        <div class="summary-item small">
          <span class="summary-label">总文件数</span>
          <strong class="summary-value">{{ totalCount }}</strong>
        </div>
        <div class="summary-item small">
          <span class="summary-label">转换成功</span>
          <strong class="summary-value">{{ successCount }}</strong>
        </div>
        <div class="summary-item small">
          <span class="summary-label">转换失败</span>
          <strong class="summary-value">{{ failureCount }}</strong>
        </div>
      </div>

      <el-table :data="items" border empty-text="暂无转换结果">
        <el-table-column prop="filename" label="原文件名" min-width="220" />
        <el-table-column label="状态" width="100">
          <template #default="scope">
            <el-tag :type="scope.row.success ? 'success' : 'danger'">{{ scope.row.success ? '成功' : '失败' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="output_filename" label="输出文件名" min-width="220">
          <template #default="scope">
            <span>{{ scope.row.output_filename || '-' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="警告数" width="100">
          <template #default="scope">{{ scope.row.warnings?.length || 0 }}</template>
        </el-table-column>
        <el-table-column label="错误信息" min-width="220">
          <template #default="scope">
            <span>{{ (scope.row.errors || []).join('；') || '-' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="140" fixed="right">
          <template #default="scope">
            <el-button
              link
              type="primary"
              :disabled="loading || !scope.row.output_file_id"
              @click="handleDownload(scope.row)"
            >
              下载文件
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="actions">
        <el-button
          type="primary"
          size="large"
          :loading="batchLoading"
          :disabled="loading || !successItems.length"
          @click="handleBatchDownload"
        >
          批量下载
        </el-button>
        <el-button size="large" :disabled="loading || batchLoading" @click="resetAndUpload">重新上传</el-button>
        <el-button size="large" :disabled="loading || batchLoading" @click="goPreview">返回上一步</el-button>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { downloadFile } from '../api/fileApi'

const router = useRouter()
const convertResult = ref(readConvertResult())
const loading = ref(false)
const batchLoading = ref(false)
const errorMessage = ref('')
const downloadMessage = ref('')

const items = computed(() => convertResult.value?.items || [])
const totalCount = computed(() => convertResult.value?.total_count || items.value.length)
const successItems = computed(() => items.value.filter((item) => item.success && item.output_file_id))
const successCount = computed(() => convertResult.value?.success_count || successItems.value.length)
const failureCount = computed(() => convertResult.value?.failure_count || Math.max(0, totalCount.value - successCount.value))

function normalizeConvertResult(data) {
  if (!data) {
    return null
  }

  if (Array.isArray(data.items)) {
    return data
  }

  if (data.output_file_id || data.output_filename) {
    return {
      batch_id: `convert_${Date.now()}`,
      total_count: 1,
      success_count: data.output_file_id ? 1 : 0,
      failure_count: data.output_file_id ? 0 : 1,
      items: [
        {
          success: Boolean(data.output_file_id),
          file_id: data.file_id,
          filename: data.filename || '',
          output_file_id: data.output_file_id,
          output_filename: data.output_filename || '',
          warnings: data.warnings || [],
          errors: data.errors || [],
        },
      ],
    }
  }

  return null
}

function readConvertResult() {
  const raw = sessionStorage.getItem('convert_result')
  if (!raw) {
    return null
  }

  try {
    return normalizeConvertResult(JSON.parse(raw))
  } catch {
    return null
  }
}

function goUpload() {
  router.push('/upload')
}

function resetAndUpload() {
  sessionStorage.removeItem('upload_result')
  sessionStorage.removeItem('convert_result')
  router.push('/upload')
}

function goPreview() {
  if (sessionStorage.getItem('upload_result')) {
    router.push('/preview')
    return
  }

  router.push('/upload')
}

function triggerBrowserDownload(blob, fileName) {
  const downloadUrl = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = downloadUrl
  link.download = fileName
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(downloadUrl)
}

function getDesktopApi() {
  return window.pywebview?.api || null
}

async function saveByDesktop(item) {
  const desktopApi = getDesktopApi()
  if (!desktopApi?.save_output_file) {
    return false
  }

  const result = await desktopApi.save_output_file(item.output_file_id)
  if (result?.success) {
    downloadMessage.value = `文件已保存到 ${result.saved_path}`
    return true
  }

  if (result?.cancelled) {
    downloadMessage.value = '已取消保存'
    return true
  }

  errorMessage.value = result?.error || '保存失败，请稍后重试'
  return true
}

async function handleDownload(item) {
  if (!item.output_file_id) {
    errorMessage.value = '缺少 output_file_id，无法下载结果'
    return
  }

  loading.value = true
  errorMessage.value = ''
  downloadMessage.value = ''

  try {
    const savedByDesktop = await saveByDesktop(item)
    if (savedByDesktop) {
      return
    }

    const response = await downloadFile(item.output_file_id)
    const blob = new Blob([response.data], {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    })
    triggerBrowserDownload(blob, item.output_filename || 'converted.xlsx')
    downloadMessage.value = `文件 ${item.output_filename || item.filename} 已开始下载`
  } catch {
    errorMessage.value = '下载失败，请检查后端服务是否正常运行'
  } finally {
    loading.value = false
  }
}

function delay(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

async function handleBatchDownload() {
  if (!successItems.value.length) {
    errorMessage.value = '暂无可批量下载的成功结果'
    return
  }

  batchLoading.value = true
  errorMessage.value = ''
  downloadMessage.value = ''

  const desktopApi = getDesktopApi()
  const useDesktop = Boolean(desktopApi?.save_output_file)

  try {
    for (let index = 0; index < successItems.value.length; index++) {
      const item = successItems.value[index]

      if (useDesktop) {
        const result = await desktopApi.save_output_file(item.output_file_id)
        if (result?.cancelled) {
          downloadMessage.value = `已取消批量保存（已完成 ${index} 个）`
          return
        }
        downloadMessage.value = `正在保存 ${index + 1}/${successItems.value.length}：${item.output_filename || item.filename}`
      } else {
        const response = await downloadFile(item.output_file_id)
        const blob = new Blob([response.data], {
          type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        })
        triggerBrowserDownload(blob, item.output_filename || 'converted.xlsx')
        downloadMessage.value = `正在下载 ${index + 1}/${successItems.value.length}：${item.output_filename || item.filename}`
      }

      if (index < successItems.value.length - 1) {
        await delay(500)
      }
    }
    downloadMessage.value = useDesktop
      ? `已保存 ${successItems.value.length} 个 Excel 文件`
      : `已开始下载 ${successItems.value.length} 个 Excel 文件`
  } catch {
    errorMessage.value = '批量下载失败，请检查后端服务是否正常运行'
  } finally {
    batchLoading.value = false
  }
}
</script>

<style scoped>
.result-page {
  width: 100%;
}

.result-card {
  width: 100%;
  border: none;
  border-radius: 18px;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.card-header h2 {
  margin: 0;
  font-size: 24px;
  color: #303133;
}

.card-description {
  margin: 8px 0 0;
  font-size: 14px;
  line-height: 1.6;
  color: #606266;
}

.message-alert {
  margin-bottom: 16px;
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
  margin: 8px 0 20px;
}

.summary-item {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 18px 20px;
  border-radius: 12px;
  background: #f8fafc;
  border: 1px solid #ebeef5;
}

.summary-item.small {
  justify-content: center;
}

.summary-label {
  font-size: 13px;
  color: #909399;
}

.summary-value {
  font-size: 18px;
  color: #303133;
  word-break: break-all;
}

.actions {
  display: flex;
  justify-content: center;
  gap: 12px;
  margin-top: 28px;
}

@media (max-width: 900px) {
  .summary-grid {
    grid-template-columns: 1fr;
  }
}
</style>
