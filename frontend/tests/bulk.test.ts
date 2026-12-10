import { describe, expect, it } from "vitest"

import { splitItems } from "@/lib/bulk"

describe("splitItems", () => {
	it("splits a numbered, comma separated list", () => {
		expect(splitItems("1.task 1, 2.task 3, 3.task 5")).toEqual(["task 1", "task 3", "task 5"])
	})

	it("keeps commas that are inside a numbered item", () => {
		expect(splitItems("1. Call Ravi, ask about fees 2. Book hall,3) Print forms")).toEqual([
			"Call Ravi, ask about fees 2. Book hall",
			"Print forms",
		])
		expect(splitItems("1. Call Ravi, ask about fees, 2. Book hall")).toEqual(["Call Ravi, ask about fees", "Book hall"])
	})

	it("handles numbered lines and items that wrap onto the next line", () => {
		expect(splitItems("1) Clean lab\n2) Order chalk\n   and dusters\n(3) Fix fan")).toEqual([
			"Clean lab",
			"Order chalk and dusters",
			"Fix fan",
		])
	})

	it("does not treat decimals as numbers of a list", () => {
		expect(splitItems("1. Pay 2.5 lakh to vendor, 2. Collect 3.75 kg")).toEqual(["Pay 2.5 lakh to vendor", "Collect 3.75 kg"])
	})

	it("splits plain lines and strips bullets", () => {
		expect(splitItems("- Clean lab\n\n• Order chalk\n* Fix fan\n")).toEqual(["Clean lab", "Order chalk", "Fix fan"])
	})

	it("splits plain comma / semicolon lists", () => {
		expect(splitItems("Clean lab, Order chalk; Fix fan,")).toEqual(["Clean lab", "Order chalk", "Fix fan"])
	})

	it("returns one item or nothing", () => {
		expect(splitItems("Clean lab")).toEqual(["Clean lab"])
		expect(splitItems("1. Clean lab")).toEqual(["Clean lab"])
		expect(splitItems("  , ; \n ")).toEqual([])
	})
})
