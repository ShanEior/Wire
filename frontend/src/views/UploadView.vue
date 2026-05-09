<template>
  <el-card class="upload-card" shadow="never">
    <template #header>
      <div class="card-header">
        <div>
          <h2>上传 Excel 文件</h2>
          <p class="card-description">支持批量选择线缆测试表文件，解析后统一进入预览页面核对转换结果。</p>
        </div>
      </div>
    </template>

    <el-alert
      v-if="errorMessage"
      class="upload-alert"
      :title="errorMessage"
      type="error"
      show-icon
      :closable="false"
    />

    <div class="upload-section">
      <el-upload
        drag
        multiple
        action="#"
        accept=".xlsx,.xls"
        :auto-upload="false"
        :file-list="fileList"
        :on-change="handleFileChange"
        :on-remove="handleFileRemove"
      >
        <div class="upload-icon">
          <i class="el-icon-upload" />
        </div>
        <div class="upload-text">拖拽 Excel 文件到此处，或<em>点击选择</em></div>
        <template #tip>
          <div class="upload-tip">仅支持 .xlsx 和 .xls 文件，可一次选择多个文件</div>
        </template>
      </el-upload>
    </div>

    <div class="file-summary">
      <span class="file-summary-label">已选择文件</span>
      <span class="file-summary-name">{{ selectedFiles.length ? `共 ${selectedFiles.length} 个文件` : '尚未选择文件' }}</span>
      <ul v-if="selectedFiles.length" class="file-name-list">
        <li v-for="file in selectedFiles" :key="`${file.name}-${file.size}`">{{ file.name }}</li>
      </ul>
    </div>

    <div v-if="loading" class="progress-panel">
      <div class="progress-header">
        <span class="progress-title">{{ progressText }}</span>
        <span v-if="showUploadPercent" class="progress-percent">{{ uploadProgress }}%</span>
      </div>
      <el-progress :percentage="progressPercentage" :show-text="showUploadPercent" :stroke-width="14" status="success" />
      <p class="progress-tip">{{ progressTip }}</p>
    </div>

    <div class="actions">
      <el-button
        type="primary"
        size="large"
        :loading="loading"
        :disabled="!selectedFiles.length || loading"
        @click="handleStartParse"
      >
        开始解析
      </el-button>
    </div>
  </el-card>
</template>

<script setup>
import { computed, onBeforeUnmount, ref } from 'vue'
import { useRouter } from 'vue-router'
import { uploadFiles } from '../api/fileApi'

const router = useRouter()
const selectedFiles = ref([])
const fileList = ref([])
const loading = ref(false)
const errorMessage = ref('')
const uploadProgress = ref(0)
const isParsing = ref(false)
let parsingTimer = null

const showUploadPercent = computed(() => loading.value)
const progressPercentage = computed(() => uploadProgress.value)
const progressText = computed(() => (isParsing.value ? '正在解析文件' : '正在上传文件'))
const progressTip = computed(() => {
  if (isParsing.value) {
    return '文件已上传完成，正在批量解析 Excel 内容，请稍候。'
  }

  return '上传进度会根据文件传输情况实时更新。'
})

function isExcelFile(fileName) {
  return /\.(xlsx|xls)$/i.test(fileName)
}

function stopParsingProgress() {
  if (parsingTimer) {
    clearInterval(parsingTimer)
    parsingTimer = null
  }
}

function startParsingProgress() {
  if (parsingTimer) {
    return
  }

  isParsing.value = true
  parsingTimer = window.setInterval(() => {
    if (uploadProgress.value >= 99) {
      stopParsingProgress()
      return
    }

    const nextStep = uploadProgress.value >= 95 ? 1 : 2
    uploadProgress.value = Math.min(99, uploadProgress.value + nextStep)
  }, 240)
}

function resetProgress() {
  stopParsingProgress()
  uploadProgress.value = 0
  isParsing.value = false
}

function syncSelectedFiles() {
  selectedFiles.value = fileList.value.map((item) => item.raw).filter(Boolean)
}

function handleFileChange(uploadFile, nextFileList) {
  errorMessage.value = ''
  resetProgress()

  if (!isExcelFile(uploadFile.name)) {
    fileList.value = nextFileList.filter((item) => item.uid !== uploadFile.uid)
    syncSelectedFiles()
    errorMessage.value = `文件 ${uploadFile.name} 格式不支持，仅支持 .xlsx 和 .xls`
    return
  }

  fileList.value = nextFileList.filter((item) => isExcelFile(item.name))
  syncSelectedFiles()
}

function handleFileRemove(_, nextFileList) {
  fileList.value = nextFileList
  syncSelectedFiles()
  errorMessage.value = ''
  resetProgress()
}

async function handleStartParse() {
  if (!selectedFiles.value.length) {
    errorMessage.value = '请先选择至少一个 Excel 文件'
    return
  }

  loading.value = true
  errorMessage.value = ''
  resetProgress()

  try {
    const response = await uploadFiles(selectedFiles.value, {
      onUploadProgress(progressEvent) {
        if (!progressEvent.total) {
          return
        }

        const percent = Math.round((progressEvent.loaded / progressEvent.total) * 100)

        if (percent >= 100) {
          uploadProgress.value = Math.max(uploadProgress.value, 92)
          startParsingProgress()
          return
        }

        uploadProgress.value = Math.min(92, percent)
      },
    })
    stopParsingProgress()
    uploadProgress.value = 100
    sessionStorage.setItem('upload_result', JSON.stringify(response.data))
    sessionStorage.removeItem('convert_result')
    router.push('/preview')
  } catch (error) {
    const responseData = error.response?.data
    const requestUrl = error.config?.url || '/api/files/upload'

    console.error('Upload request failed', {
      message: error.message,
      requestUrl,
      status: error.response?.status,
      data: responseData,
    })

    if (responseData) {
      sessionStorage.setItem('upload_result', JSON.stringify(responseData))
      if (responseData.total_count > 0) {
        router.push('/preview')
        return
      }

      const detailMessage = responseData.error || responseData.errors?.join('；')
      errorMessage.value = error.response?.status
        ? `上传失败（HTTP ${error.response.status}）：${detailMessage || '请检查后端返回结果'}`
        : detailMessage || '上传失败，请检查后端返回结果'
      return
    }

    if (error.request) {
      errorMessage.value = '无法连接后端上传接口，请检查 API 地址、反向代理、端口或防火墙配置'
      return
    }

    errorMessage.value = error.message || '上传失败，请检查前端请求配置'
  } finally {
    loading.value = false
    resetProgress()
  }
}

onBeforeUnmount(() => {
  stopParsingProgress()
})
</script>

<style scoped>
.upload-card {
  width: 100%;
  min-height: 550px;
  margin: 0 auto;
  border: none;
  border-radius: 18px;
  display: flex;
  flex-direction: column;
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.06);
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.card-header h2 {
  margin: 0;
  font-size: 24px;
  color: #1f2937;
  font-weight: 600;
}

.card-description {
  margin: 8px 0 0;
  font-size: 14px;
  line-height: 1.6;
  color: #6b7280;
}

.upload-alert {
  margin-bottom: 20px;
  border-radius: 12px;
}

.upload-section {
  margin-bottom: 20px;
}

:deep(.el-upload-dragger) {
  border-radius: 14px;
  transition: all 0.3s ease;
}

:deep(.el-upload-dragger:hover) {
  border-color: #409eff;
  background-color: #f5faff;
}

.upload-icon {
  font-size: 44px;
  color: #409eff;
  margin-bottom: 12px;
}

.upload-text {
  font-size: 15px;
  color: #374151;
  font-weight: 500;
}

.upload-text em {
  color: #409eff;
  font-style: normal;
}

.upload-tip {
  margin-top: 8px;
  color: #909399;
}

.file-summary {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 16px 18px;
  border-radius: 12px;
  background: #f9fafb;
  border: 1px solid #e5e7eb;
}

.file-summary-label {
  font-size: 13px;
  color: #6b7280;
}

.file-summary-name {
  font-size: 15px;
  color: #303133;
  word-break: break-all;
  font-weight: 500;
}

.file-name-list {
  margin: 6px 0 0;
  padding-left: 18px;
  color: #606266;
}

.file-name-list li + li {
  margin-top: 4px;
}

.progress-panel {
  margin-top: 20px;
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

.progress-percent {
  font-size: 14px;
  color: #409eff;
  font-weight: 600;
}

.progress-tip {
  margin: 12px 0 0;
  font-size: 13px;
  line-height: 1.6;
  color: #6b7280;
}

.actions {
  display: flex;
  justify-content: center;
  margin-top: 28px;
}

:deep(.el-button--primary) {
  border-radius: 10px;
  font-weight: 500;
}
</style>
