import axios from 'axios'

function resolveApiBaseUrl() {
  const envBaseUrl = (import.meta.env.VITE_API_BASE_URL || '').trim()

  if (!envBaseUrl) {
    return ''
  }

  return envBaseUrl.replace(/\/+$/, '')
}

const apiClient = axios.create({
  baseURL: resolveApiBaseUrl(),
})

export function healthCheck() {
  return apiClient.get('/api/health')
}

export function uploadFiles(files, options = {}) {
  const formData = new FormData()
  files.forEach((file) => {
    formData.append('files', file)
  })

  return apiClient.post('/api/files/upload', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
    onUploadProgress: options.onUploadProgress,
  })
}

export function convertFiles(fileIds) {
  return apiClient.post('/api/files/convert', { file_ids: fileIds })
}

export function downloadFile(outputFileId) {
  return apiClient.get(`/api/files/download/${outputFileId}`, {
    responseType: 'blob',
  })
}

export function downloadZip(outputFileIds) {
  return apiClient.post(
    '/api/files/download-zip',
    { output_file_ids: outputFileIds },
    {
      responseType: 'blob',
    },
  )
}

export function getOutputFileInfo(outputFileId) {
  return apiClient.get(`/api/files/output/${outputFileId}`)
}

export function prepareZipFile(outputFileIds) {
  return apiClient.post('/api/files/prepare-zip', {
    output_file_ids: outputFileIds,
  })
}
