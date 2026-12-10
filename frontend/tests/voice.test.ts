import { describe, expect, it } from "vitest"

import { extensionFor } from "../src/composables/useVoiceRecorder"

describe("voice recorder", () => {
	it("maps recorder MIME types to extensions the server accepts", () => {
		expect(extensionFor("audio/webm;codecs=opus")).toBe("webm")
		expect(extensionFor("audio/mp4")).toBe("m4a")
		expect(extensionFor("audio/ogg;codecs=opus")).toBe("ogg")
		expect(extensionFor("audio/mpeg")).toBe("mp3")
	})
})
