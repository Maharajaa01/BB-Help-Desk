"""Staff Task: a piece of work one person does, shown designation-wise in the /bbhelp app.

The app reaches tasks only through bbhelp_desk.services.tasks (who may assign, see and
update is decided there); no helpdesk role has DocType access.
"""

from frappe.model.document import Document
from frappe.utils import now_datetime

from bbhelp_desk.utils import employee_for_user, full_name

AWAITING, COMPLETED = "Awaiting Closure", "Completed"


class StaffTask(Document):
	def validate(self):
		self.title = (self.title or "").strip()
		self.assigned_to_name = full_name(self.assigned_to)
		# department and designation always follow the person doing the work
		emp = employee_for_user(self.assigned_to)
		self.department = emp.department if emp else None
		self.designation = emp.designation if emp else None
		if self.status == COMPLETED:
			self.completed_at = self.completed_at or now_datetime()
		else:
			self.completed_at = None
		# when the worker said "done" (a manager's task then waits for the manager to close it)
		if self.status in (AWAITING, COMPLETED):
			self.submitted_at = self.submitted_at or now_datetime()
		else:
			self.submitted_at = None
