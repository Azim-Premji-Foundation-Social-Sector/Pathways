# Copyright (c) 2026, NLSIU and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class CommitteePoolMember(Document):
	def validate(self):
		if self.member in ("Administrator", "Guest"):
			frappe.throw(_("{0} cannot be added to the pool.").format(self.member))
		user = frappe.db.get_value("User", self.member, ["enabled", "user_type", "full_name"], as_dict=True)
		if not user or user.user_type != "System User":
			frappe.throw(_("{0} is not a staff (System) user.").format(self.member))
		if not user.enabled:
			frappe.throw(_("{0} is disabled.").format(self.member))
		if not self.can_shortlist and not self.can_interview:
			frappe.throw(_("Tick Can Shortlist, Can Interview or both."))
		self.full_name = user.full_name
		self.designation_label = (self.designation_label or "").strip() or None
