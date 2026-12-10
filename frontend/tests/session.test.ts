import { describe, expect, it } from "vitest"

import { greetingName } from "../src/stores/session"

describe("greetingName", () => {
	it("skips leading initials and title-cases", () => {
		expect(greetingName("S PREETHI")).toBe("Preethi")
		expect(greetingName("M  MADHU MIDHA")).toBe("Madhu")
		expect(greetingName("Priya Raman")).toBe("Priya")
		expect(greetingName("K.S. Ravi")).toBe("Ravi")
		expect(greetingName("Al")).toBe("Al")
		expect(greetingName("")).toBe("")
	})
})
