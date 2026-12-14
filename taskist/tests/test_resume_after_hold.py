"""Resuming a job that was on hold (taskist.delay.validate_task_sla_transition) against a stub frappe.

Techy keeps a held job as Pending Review with custom_review_requested = 0. Moving it back to Working is a
resume, not work returned from review, so no correction reason is asked for.

Run from the repo root: python -m unittest discover -s taskist/tests -t .
"""
import importlib
import sys
import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock


class Throw(Exception):
	pass


def task(status, review=None, techy=True):
	fields = {"status": status}
	if techy:
		fields["custom_review_requested"] = review
	return SimpleNamespace(
		name="TASK-1",
		status=status,
		exp_end_date=None,
		meta=SimpleNamespace(has_field=lambda f: techy and f == "custom_review_requested"),
		get=fields.get,
	)


class ResumeAfterHoldTests(unittest.TestCase):
	def setUp(self):
		frappe = ModuleType("frappe")
		frappe._ = lambda text: text
		frappe.flags = SimpleNamespace()
		frappe.db = MagicMock()
		frappe.db.get_value = MagicMock(return_value=None)  # no SLA tracker

		def throw(message, *args, **kwargs):
			raise Throw(message)

		frappe.throw = throw
		utils = ModuleType("frappe.utils")
		utils.cint = lambda v: int(v or 0)
		for name in ("add_to_date", "get_datetime", "get_time", "now_datetime"):
			setattr(utils, name, MagicMock())
		frappe.utils = utils
		sys.modules["frappe"] = frappe
		sys.modules["frappe.utils"] = utils
		for name in ("taskist.access", "taskist.delay"):
			sys.modules.pop(name, None)
		self.addCleanup(sys.modules.pop, "frappe", None)
		self.addCleanup(sys.modules.pop, "frappe.utils", None)
		self.delay = importlib.import_module("taskist.delay")

	def move(self, before, after):
		after.is_new = lambda: False
		after.get_doc_before_save = lambda: before
		return self.delay.validate_task_sla_transition(after)

	def test_a_held_job_resumes_without_a_reason(self):
		self.move(task("Pending Review", review=0), task("Working", review=0))
		self.move(task("Pending Review", review=0), task("Open", review=0))

	def test_work_back_from_review_still_needs_a_reason(self):
		with self.assertRaises(Throw):
			self.move(task("Pending Review", review=1), task("Working", review=0))

	def test_sites_without_techy_keep_the_rule(self):
		with self.assertRaises(Throw):
			self.move(task("Pending Review", techy=False), task("Working", techy=False))


if __name__ == "__main__":
	unittest.main()
