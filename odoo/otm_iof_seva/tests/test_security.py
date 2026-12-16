# -*- coding: utf-8 -*-
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

G = "otm_iof_seva."


@tagged("post_install", "-at_install", "otm_iof_seva")
class TestIofSeva(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        C = cls.env["otm.iof.committee"]
        cls.nc, cls.dam, cls.riy = (C.search([("code", "=", c)], limit=1) for c in ("IOF-NC", "IOF-EP-Dammam", "IOF-CP-Riyad"))
        cls.it = cls.env["otm.iof.issue.type"].search([], limit=1)

        def user(login, role, committee):
            return cls.env["res.users"].with_context(no_reset_password=True).create({
                "name": login, "login": login, "password": "pw-Test-12345", "iof_committee_id": committee.id,
                "group_ids": [(4, cls.env.ref(G + "group_iof_" + role).id)]})
        cls.pres, cls.sec = user("t_pres", "president", cls.nc), user("t_sec", "secretary", cls.nc)
        cls.head_ep, cls.head_cp = user("t_head_ep", "head", cls.dam), user("t_head_cp", "head", cls.riy)
        cls.coord, cls.hand = user("t_coord", "coordinator", cls.dam), user("t_hand", "handler", cls.dam)

    def _case(self, user, submit=True, **kw):
        vals = {"name": "T", "summary": "s", "details": "d", "contact_details": "+966", "issue_type_id": self.it.id,
                "handling_committee_id": self.dam.id, "reported_from_id": self.dam.id, "victim_name": "V"}
        vals.update(kw)
        case = self.env["otm.iof.case"].with_user(user).create(vals)
        if submit:
            case.action_submit()
        return case

    def test_case_number_is_global_sl_with_prefix_and_frozen(self):
        a, b = self._case(self.hand), self._case(self.hand)
        self.assertEqual(b.sl, a.sl + 1)
        self.assertTrue(a.case_no.startswith(self.dam._get_prefix() + "-"))
        old = a.case_no
        self.dam.case_prefix = "DAM"
        self.assertEqual(a.case_no, old)
        self.assertTrue(self._case(self.hand).case_no.startswith("DAM-"))

    def test_handler_can_register_but_not_edit_system_fields(self):
        c = self._case(self.hand)
        with self.assertRaises(UserError):
            c.with_user(self.hand).write({"case_no": "X-1"})

    def test_region_visibility(self):
        c = self._case(self.hand)
        self.assertIn(c, self.env["otm.iof.case"].with_user(self.head_ep).search([]))
        self.assertIn(c, self.env["otm.iof.case"].with_user(self.sec).search([]))
        self.assertNotIn(c, self.env["otm.iof.case"].with_user(self.head_cp).search([]))

    def test_draft_visible_only_to_creator(self):
        d = self._case(self.hand, submit=False)
        self.assertNotIn(d, self.env["otm.iof.case"].with_user(self.coord).search([]))
        self.assertIn(d, self.env["otm.iof.case"].with_user(self.hand).search([]))
        self.assertNotIn(d, self.env["otm.iof.case"].with_user(self.pres).search([]))  # drafts are private to the creator

    def test_status_matrix(self):
        c = self._case(self.hand)
        c.with_user(self.head_ep)._do_assign(self.hand)
        with self.assertRaises(UserError):
            c.with_user(self.hand).write({"status": "closed_finance"})
        with self.assertRaises(UserError):
            c.with_user(self.hand).write({"status": "completed"})  # resolution note mandatory
        c.with_user(self.hand).write({"status": "inprogress_iof"})
        c.with_user(self.hand).write({"status": "completed", "resolution_note": "done"})
        self.assertTrue(c.resolved_on)

    def test_closed_case_locked_and_only_president_reopens(self):
        c = self._case(self.hand)
        c.with_user(self.head_ep)._do_assign(self.hand)
        c.with_user(self.hand).write({"status": "inprogress_iof"})
        c.with_user(self.hand).write({"status": "completed", "resolution_note": "ok"})
        c.with_user(self.head_ep).write({"status": "closed_finance"})
        with self.assertRaises(UserError):
            c.with_user(self.head_ep).write({"summary": "edit"})
        with self.assertRaises(UserError):
            c.with_user(self.head_ep).write({"status": "inprogress_iof"})
        c.with_user(self.pres).write({"status": "inprogress_iof"})

    def test_timeline_is_immutable(self):
        c = self._case(self.hand)
        ev = c.event_ids[:1]
        with self.assertRaises(UserError):
            ev.with_user(self.hand).write({"text": "tamper"})
        with self.assertRaises(UserError):
            ev.with_user(self.hand).unlink()

    def test_handler_cannot_see_internal_events(self):
        c = self._case(self.hand)
        c.with_user(self.head_ep)._do_assign(self.hand)
        self.env["otm.iof.case.event"].with_user(self.coord).create({"case_id": c.id, "event_type": "remark", "text": "secret", "is_internal": True})
        seen = self.env["otm.iof.case.event"].with_user(self.hand).search([("case_id", "=", c.id)]).mapped("text")
        self.assertNotIn("secret", seen)

    def test_api_blocks_admin_actions_for_non_president(self):
        api = self.env["otm.iof.api"].with_user(self.hand)
        with self.assertRaises(AccessError):
            api.upsert_user({"name": "x", "email": "x@x.x", "role": "handler", "provinceCode": "IOF-NC", "password": "pw"})
        with self.assertRaises(AccessError):
            self.env["otm.iof.api"].with_user(self.head_ep).toggle_issue_type(self.it.id)
        with self.assertRaises(UserError):
            self.env["otm.iof.site.content"].with_user(self.sec).save_content({"x": 1})

    def test_api_list_and_stats_are_scoped(self):
        self._case(self.hand)
        c = self._case(self.hand, victim_name="UniqueScopeTest")
        q = {"q": "UniqueScopeTest", "size": 5}
        self.assertEqual(self.env["otm.iof.api"].with_user(self.head_ep).list_cases(q)["total"], 1)
        self.assertEqual(self.env["otm.iof.api"].with_user(self.head_cp).list_cases(q)["total"], 0)
        self.assertEqual(self.env["otm.iof.api"].with_user(self.sec).list_cases(q)["total"], 1)
        self.assertEqual(self.env["otm.iof.api"].with_user(self.sec).get_case(c.id)["caseNo"], c.case_no)
        with self.assertRaises(UserError):
            self.env["otm.iof.api"].with_user(self.head_cp).get_case(c.id)

    def test_transfer_keeps_original_reporter(self):
        c = self._case(self.hand)
        self.env["otm.iof.transfer"].with_user(self.head_ep)._submit(c.with_user(self.head_ep), self.riy, "closer to victim")
        c.invalidate_recordset()
        self.assertEqual(c.handling_committee_id, self.riy)
        self.assertEqual(c.reported_from_id, self.dam)

    def test_notifications_email_and_whatsapp_without_victim_data(self):
        self.env["otm.iof.notify.event"].search([("code", "=", "assigned")]).write({"email": True, "whatsapp": True})
        self.hand.write({"email": "h@iof.test", "iof_whatsapp": "+966500000000", "iof_notify_whatsapp": True})
        mails = self.env["mail.mail"].search_count([])
        c = self._case(self.hand, victim_name="SecretVictimName")
        c.with_user(self.head_ep)._do_assign(self.hand, "go")
        self.assertGreater(self.env["mail.mail"].search_count([]), mails)
        box = self.env["otm.iof.outbox"].search([("case_id", "=", c.id)])
        self.assertTrue(box)
        self.assertNotIn("SecretVictimName", box[0].text)
        self.assertEqual(box[0].number, "+966500000000")
        self.hand.iof_notify_whatsapp = False
        before = self.env["otm.iof.outbox"].search_count([])
        c.with_user(self.head_ep)._do_assign(self.hand, "again")
        self.assertEqual(self.env["otm.iof.outbox"].search_count([]), before)

    def test_weekly_report_is_scoped_and_has_no_victim_data(self):
        import io
        import zipfile
        self.sec.email, self.head_cp.email = "sec@iof.test", "hcp@iof.test"
        self._case(self.hand, victim_name="SecretVictimName")
        Mail = self.env["mail.mail"]
        before = Mail.search([]).ids
        self.env["otm.iof.case"]._cron_weekly_report()
        new = Mail.search([("id", "not in", before), ("subject", "=", "[IOF Seva] Weekly case report")])
        to = set(new.mapped("email_to"))
        self.assertIn("sec@iof.test", to)
        sec_mail = new.filtered(lambda m: m.email_to == "sec@iof.test")
        self.assertEqual(len(sec_mail.attachment_ids), 1)
        import base64
        def blob_of(mail):
            z = zipfile.ZipFile(io.BytesIO(base64.b64decode(mail.attachment_ids.datas)))
            return b"".join(z.read(n) for n in z.namelist())
        blob = blob_of(sec_mail)
        self.assertIn(b"By province", blob)
        self.assertIn(b"IOF-EP-Dammam", blob)
        self.assertNotIn(b"SecretVictimName", blob)
        # the Central-region head must not see Eastern-province cases in their workbook
        for m in new.filtered(lambda m: m.email_to == "hcp@iof.test"):
            self.assertNotIn(b"IOF-EP-Dammam", blob_of(m))

    def test_retention_archives_old_closed_cases_only_when_enabled(self):
        from datetime import timedelta
        from odoo import fields
        c = self._case(self.hand)
        c.sudo().write({"status": "closed_finance"})
        c.sudo().write({"resolved_on": fields.Datetime.now() - timedelta(days=800)})
        fresh = self._case(self.hand)
        fresh.sudo().write({"status": "closed_finance", "resolved_on": fields.Datetime.now()})
        Case = self.env["otm.iof.case"]
        self.env["ir.config_parameter"].sudo().set_param("otm_iof_seva.retention_months", "0")
        Case._cron_archive_closed()
        self.assertTrue(c.active)
        self.env["ir.config_parameter"].sudo().set_param("otm_iof_seva.retention_months", "24")
        Case._cron_archive_closed()
        self.assertFalse(c.active)
        self.assertTrue(fresh.active)

    def test_dashboard_stats_work_for_every_role_and_hide_foreign_activity(self):
        c = self._case(self.hand)
        for user in (self.pres, self.sec, self.head_cp, self.coord, self.hand):
            r = self.env["otm.iof.api"].with_user(user).stats()
            for a in r["activity"]:
                self.assertTrue(self.env["otm.iof.case"].with_user(user).search_count([("id", "=", int(a["caseId"]))]))
        self.assertTrue(c)

    def test_followup_reminder_fires_once_on_the_day(self):
        from datetime import timedelta
        from odoo import fields
        c = self._case(self.hand)
        c.sudo().write({"handled_by_id": self.hand.id})
        api = self.env["otm.iof.api"].with_user(self.hand)
        today = fields.Date.context_today(c)
        with self.assertRaises(UserError):
            api.set_followup(c.id, today - timedelta(days=1), "x")  # past date
        d = api.set_followup(c.id, today + timedelta(days=2), "Call sponsor")
        self.assertEqual(self.env["mail.activity"].search_count([("res_model", "=", "otm.iof.case"), ("res_id", "=", c.id), ("summary", "like", "Follow-up due")]), 0)
        self.assertEqual(d["followupDate"], str(today + timedelta(days=2)))
        Case = self.env["otm.iof.case"]
        self.assertEqual(Case._cron_followups(), 0)  # not due yet
        c.sudo().write({"followup_date": today})
        before = self.env["mail.activity"].search_count([("res_model", "=", "otm.iof.case"), ("res_id", "=", c.id), ("user_id", "=", self.hand.id)])
        self.assertGreaterEqual(Case._cron_followups(), 1)
        after = self.env["mail.activity"].search_count([("res_model", "=", "otm.iof.case"), ("res_id", "=", c.id), ("user_id", "=", self.hand.id)])
        self.assertEqual(after, before + 1)
        Case._cron_followups()  # second run the same day must not remind again
        self.assertEqual(self.env["mail.activity"].search_count([("res_model", "=", "otm.iof.case"), ("res_id", "=", c.id), ("user_id", "=", self.hand.id)]), after)
        self.assertEqual(self.env["mail.activity"].search_count([("res_model", "=", "otm.iof.case"), ("res_id", "=", c.id), ("user_id", "=", self.hand.id)]), after)
        st = api.stats({})
        self.assertIn(str(c.id), [x["id"] for x in st["followups"]])  # shows on the dashboard
        api.complete_followup(c.id, "Spoke to sponsor")
        self.assertFalse(c.followup_date)
        self.assertFalse(c.sudo().activity_ids.filtered(lambda a: (a.summary or "").startswith("Follow-up due")))
        self.assertTrue(c.sudo().event_ids.filtered(lambda e: "Follow-up done" in (e.text or "")))
        self.assertNotIn(str(c.id), [x["id"] for x in api.stats({})["followups"]])

    def test_new_user_needs_a_strong_initial_password(self):
        api = self.env["otm.iof.api"].with_user(self.pres)
        base = {"name": "New Coord", "email": "newcoord@iof.test", "role": "coordinator", "provinceCode": "IOF-EP-Dammam"}
        with self.assertRaises(UserError):
            api.upsert_user(dict(base))
        with self.assertRaises(UserError):
            api.upsert_user(dict(base, password="weak"))
        self.assertTrue(api.upsert_user(dict(base, password="Strong#Pass123")))
        self.assertTrue(self.env["res.users"].sudo().search([("login", "=", "newcoord@iof.test")]))

    def test_bootstrap_includes_signed_in_user_without_committee(self):
        admin = self.env.ref("base.user_admin")
        admin.group_ids = [(4, self.env.ref("otm_iof_seva.group_iof_president").id)]
        data = self.env["otm.iof.api"].with_user(admin).bootstrap()
        self.assertIn(str(admin.id), [u["id"] for u in data["users"]])

    def test_add_province(self):
        api = self.env["otm.iof.api"]
        code = api.with_user(self.pres).add_committee("Madinah", "WP", "iof-wp")
        self.assertEqual(code, "IOF-WP-Madinah")
        c = self.env["otm.iof.committee"].search([("code", "=", code)])
        self.assertEqual((c.kind, c.region, c.case_prefix), ("chapter", "WP", "IOF-WP"))
        self.assertEqual(c.parent_id.code, "IOF-WP")
        with self.assertRaises(UserError):
            api.with_user(self.pres).add_committee("Madinah", "WP")  # duplicate
        with self.assertRaises(UserError):
            api.with_user(self.pres).add_committee("X Land", "NC")  # no new national/unknown region
        with self.assertRaises(UserError):
            api.with_user(self.coord).add_committee("Tabuk", "WP")  # coordinator cannot (AccessError is a UserError)
