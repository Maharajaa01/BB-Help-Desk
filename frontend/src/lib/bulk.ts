/**
 * Split pasted text into separate tasks / to-dos.
 *
 *   "1.Call Ravi, 2.Send fees list, 3) Book hall"  -> numbered items (commas inside an item are kept)
 *   "Call Ravi\nSend fees list\n- Book hall"       -> one item per line (bullets / numbers stripped)
 *   "Call Ravi, Send fees list; Book hall"         -> comma / semicolon separated
 */

export const MAX_BULK_ITEMS = 50

/** "1." or "2)" or "(3)" at the start of the text, a line, or after a comma/semicolon (but not "2.5"). */
const NUMBER_MARK = /(?:^|[\n,;])\s*\(?\d{1,3}\s*[.)](?!\d)\s*/g
const LEADING_MARK = /^\s*(?:[-*•·▪►✓✔]+|\(?\d{1,3}\s*[.)](?!\d))\s*/

function clean(item: string): string {
	return item
		.replace(LEADING_MARK, "")
		.replace(/\s+/g, " ")
		.replace(/^[\s,;]+|[\s,;]+$/g, "")
}

export function splitItems(text: string): string[] {
	const src = (text || "").replace(/\r\n?/g, "\n").trim()
	if (!src) return []

	let parts: string[]
	const marks = src.match(NUMBER_MARK) ?? []
	if (marks.length >= 2 && /^\(?\d{1,3}\s*[.)](?!\d)/.test(src)) {
		// numbered list: the numbers are the separators
		parts = src.split(NUMBER_MARK)
	} else if (src.includes("\n")) {
		parts = src.split("\n")
	} else {
		parts = src.split(/[,;]/)
	}
	return parts.map(clean).filter(Boolean)
}
