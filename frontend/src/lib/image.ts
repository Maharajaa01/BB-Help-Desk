/**
 * Shrink phone photos before upload (a 12 MP photo becomes ~300 KB) and normalise to JPEG.
 * Falls back to the original file if the browser cannot decode it.
 */
export async function compressImage(file: File, maxSide = 1600, quality = 0.82): Promise<Blob> {
	if (!file.type.startsWith("image/") || file.type === "image/gif") return file
	try {
		const bitmap = await createImageBitmap(file)
		const scale = Math.min(1, maxSide / Math.max(bitmap.width, bitmap.height))
		const canvas = document.createElement("canvas")
		canvas.width = Math.round(bitmap.width * scale)
		canvas.height = Math.round(bitmap.height * scale)
		const ctx = canvas.getContext("2d")
		if (!ctx) return file
		ctx.drawImage(bitmap, 0, 0, canvas.width, canvas.height)
		bitmap.close?.()
		const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/jpeg", quality))
		return blob && blob.size < file.size ? blob : file
	} catch {
		return file
	}
}
