/**
 * Image compression and low-bandwidth utility for CrisisMind.
 *
 * Downscales emergency photos on an in-memory HTML canvas to dramatically reduce
 * cellular uplink size and fit within IndexedDB storage budgets.
 */

export function getFileSizeReadable(bytes) {
  if (!bytes || bytes <= 0) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB']
  const i = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1)
  return `${(bytes / Math.pow(1024, i)).toFixed(1)} ${units[i]}`
}

/**
 * Compresses an image File using HTML Canvas.
 *
 * @param {File} file - Source image file
 * @param {Object} options - Compression parameters
 * @param {number} [options.maxWidth=1024] - Maximum dimension
 * @param {number} [options.maxHeight=1024] - Maximum dimension
 * @param {number} [options.quality=0.7] - JPEG quality between 0.1 and 1.0
 * @returns {Promise<{ file: File, dataUrl: string, originalSize: number, compressedSize: number }>}
 */
export async function compressImageFile(file, options = {}) {
  const maxWidth = options.maxWidth || 1024
  const maxHeight = options.maxHeight || 1024
  const quality = options.quality !== undefined ? options.quality : 0.7

  return new Promise((resolve, reject) => {
    if (!file || !file.type.startsWith('image/')) {
      reject(new Error('Selected file is not an image.'))
      return
    }

    const reader = new FileReader()
    reader.onerror = () => reject(new Error('Failed to read image file.'))
    reader.onload = (readerEvent) => {
      const img = new Image()
      img.onerror = () => reject(new Error('Failed to load image into memory for processing.'))
      img.onload = () => {
        let width = img.width
        let height = img.height

        // Calculate aspect-ratio preserved downscaling
        if (width > height) {
          if (width > maxWidth) {
            height = Math.round((height * maxWidth) / width)
            width = maxWidth
          }
        } else {
          if (height > maxHeight) {
            width = Math.round((width * maxHeight) / height)
            height = maxHeight
          }
        }

        const canvas = document.createElement('canvas')
        canvas.width = width
        canvas.height = height

        const ctx = canvas.getContext('2d')
        ctx.fillStyle = '#000000'
        ctx.fillRect(0, 0, width, height)
        ctx.drawImage(img, 0, 0, width, height)

        canvas.toBlob(
          (blob) => {
            if (!blob) {
              reject(new Error('Canvas image compression failed.'))
              return
            }

            const cleanFileName = file.name.replace(/\.[^/.]+$/, '') + '.jpg'
            const compressedFile = new File([blob], cleanFileName, {
              type: 'image/jpeg',
              lastModified: Date.now(),
            })

            const dataUrl = canvas.toDataURL('image/jpeg', quality)

            resolve({
              file: compressedFile,
              dataUrl,
              originalSize: file.size,
              compressedSize: blob.size,
            })
          },
          'image/jpeg',
          quality,
        )
      }
      img.src = readerEvent.target.result
    }
    reader.readAsDataURL(file)
  })
}

/**
 * Converts a Base64 Data URL back into a standard File for multipart/form-data upload.
 */
export function dataURLtoFile(dataUrl, filename = 'compressed_report.jpg') {
  const arr = dataUrl.split(',')
  const mimeMatch = arr[0].match(/:(.*?);/)
  const mime = mimeMatch ? mimeMatch[1] : 'image/jpeg'
  const bstr = atob(arr[1])
  let n = bstr.length
  const u8arr = new Uint8Array(n)
  while (n--) {
    u8arr[n] = bstr.charCodeAt(n)
  }
  return new File([u8arr], filename, { type: mime })
}

