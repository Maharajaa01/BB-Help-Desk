import { describe, expect, it } from "vitest"

import { clock, humanDuration, initials, parseDate, timeAgo } from "../src/lib/format"

describe("format", () => {
	it("parses Frappe datetimes as local time", () => {
		const d = parseDate("2026-11-08 09:05:03.123456")!
		expect([d.getFullYear(), d.getMonth(), d.getDate(), d.getHours(), d.getMinutes()]).toEqual([2026, 10, 8, 9, 5])
		// date-only values (due dates) are local midnight, not UTC
		const day = parseDate("2026-11-10")!
		expect([day.getFullYear(), day.getMonth(), day.getDate(), day.getHours()]).toEqual([2026, 10, 10, 0])
		expect(parseDate("")).toBeNull()
		expect(parseDate("nonsense")).toBeNull()
	})

	it("formats durations", () => {
		expect(humanDuration(42)).toBe("42s")
		expect(humanDuration(3725)).toBe("1h 2m")
		expect(humanDuration(2 * 86400 + 3600)).toBe("2d 1h")
		expect(humanDuration(null)).toBe("")
		expect(clock(65)).toBe("1:05")
		expect(clock(120)).toBe("2:00")
	})

	it("relative time", () => {
		const now = new Date(2026, 10, 8, 12, 0, 0)
		expect(timeAgo("2026-11-08 11:59:40", now)).toBe("just now")
		expect(timeAgo("2026-11-08 11:30:00", now)).toBe("30 min ago")
		expect(timeAgo("2026-11-08 09:00:00", now)).toBe("3 hrs ago")
		expect(timeAgo("2026-11-07 10:00:00", now)).toBe("yesterday")
	})

	it("initials", () => {
		expect(initials("S PREETHI")).toBe("SP")
		expect(initials("M  MADHU MIDHA")).toBe("MM")
		expect(initials("Ravi")).toBe("R")
		expect(initials("")).toBe("?")
	})
})
