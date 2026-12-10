"""Role names, statuses and other values shared by the backend.

Role names are prefixed with "Helpdesk" so they cannot collide with roles from
ERPNext/HRMS or other apps on the same site.
"""

ROLE_STAFF = "Helpdesk Staff"
ROLE_MANAGER = "Helpdesk Manager"
ROLE_SENIOR_MANAGER = "Helpdesk Senior Manager"
ROLE_MD = "Helpdesk MD"

HELPDESK_ROLES = (ROLE_STAFF, ROLE_MANAGER, ROLE_SENIOR_MANAGER, ROLE_MD)
MANAGEMENT_ROLES = (ROLE_MANAGER, ROLE_SENIOR_MANAGER, ROLE_MD)

ISSUE = "Helpdesk Issue"


class Status:
	RECEIVED = "Received"
	IN_PROGRESS = "In Progress"
	SOLUTION_SUBMITTED = "Solution Submitted"
	RESOLVED = "Resolved"
	REOPENED = "Reopened"

	OPEN = (RECEIVED, IN_PROGRESS, SOLUTION_SUBMITTED, REOPENED)


# Allowed status moves. Who may perform each move is decided in the service layer;
# the controller only guarantees no move outside this graph is ever saved.
TRANSITIONS = {
	Status.RECEIVED: {Status.IN_PROGRESS, Status.SOLUTION_SUBMITTED, Status.RESOLVED},
	Status.IN_PROGRESS: {Status.SOLUTION_SUBMITTED, Status.RESOLVED},
	Status.SOLUTION_SUBMITTED: {Status.RESOLVED, Status.REOPENED},
	Status.REOPENED: {Status.IN_PROGRESS, Status.SOLUTION_SUBMITTED, Status.RESOLVED},
	Status.RESOLVED: {Status.REOPENED},
}

# Moves that skip staff confirmation: only for ideas/feedback, or through the explicit
# "close" action (services/workflow.close), after which the reporter can reopen.
DIRECT_RESOLVE_FROM = {Status.RECEIVED, Status.IN_PROGRESS, Status.REOPENED}


class Priority:
	URGENT = "Urgent"
	NORMAL = "Normal"
	IDEA = "Idea / Feedback"


class Visibility:
	MANAGEMENT = "Management Team"
	MD_ONLY = "MD Only"
	# chosen by the MD only: the MD plus every active employee with DEVELOPER_DESIGNATION
	DEVELOPER = "Software Developer"


DEVELOPER_DESIGNATION = "Software Developer"


class ReviewStatus:
	PENDING = "Pending Review"
	REVIEWED = "Reviewed"
	PLANNED = "Planned"
	IMPLEMENTED = "Implemented"
	NOT_PLANNED = "Not Planned"


VOICE_MAX_SECONDS = 120

# Departments whose Staff Tasks only the MD sees on the task board (matched on the Department's
# name or its department_name, so the company suffix such as " - BBA" does not matter). The
# person doing the task and the person who gave it still see it in their own lists.
MD_ONLY_TASK_DEPARTMENTS = ("IT Team",)

# "Report App Issue": staff report a bug or ask for a feature in one of the academy's apps.
# These issues always go to the Software Developer(s) and the MD (Visibility.DEVELOPER).
APP_NAMES = (
	"Help Desk",
	"Staff Performance Manager",
	"Student Performance Manager",
	"Inventory",
	"Attendance Manager",
	"Student Fee Management",
)


class RequestType:
	ISSUE = "Issue"
	FEATURE = "Feature Request"

	ALL = (ISSUE, FEATURE)
