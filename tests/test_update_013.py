import unittest
from helpdesk import core as c
from tests.test_core import CoreTests, actor
from tests.test_web import WebTests


class UpdateCoreTests(CoreTests):
    def setUp(self):
        super().setUp()
        for a in (self.other, self.supervisor, self.tech, self.admin):
            c.touch_user(self.db, a)

    def cc(self, who='other', by=None):
        return c.add_cc(self.db, by or self.tech, self.tid, who)

    def test_013_schema_has_cc_table_with_foreign_keys(self):
        self.assertIsNotNone(self.db.execute("SELECT 1 FROM sqlite_master WHERE name='ticket_cc'").fetchone())
        import sqlite3
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO ticket_cc VALUES(9999,'other','technician','now')")

    def test_013_cc_can_view_and_comment_while_open(self):
        self.assert_problem(404, c.ticket, self.db, self.other, self.tid)
        self.assertTrue(self.cc())
        self.assertEqual(c.ticket(self.db, self.other, self.tid)['id'], self.tid)
        c.add_comment(self.db, self.other, self.tid, 'I am CC\'d')
        self.assertEqual(self.db.execute('SELECT count(*) FROM comments').fetchone()[0], 1)

    def test_013_cc_cannot_comment_on_closed_or_reopen(self):
        self.cc()
        self.closed()
        self.assert_problem(403, c.add_comment, self.db, self.other, self.tid, 'Too late')
        c.set_reopen(self.db, self.admin, True)
        self.assert_problem(403, c.change_status, self.db, self.other, self.tid, 'open')

    def test_013_cc_is_per_ticket(self):
        self.cc()
        second = c.create_ticket(self.db, self.owner, 'Second', 'Body', 1, 2)
        self.assert_problem(404, c.ticket, self.db, self.other, second)

    def test_013_cc_cannot_edit_or_manage_cc(self):
        self.cc()
        self.assert_problem(403, c.edit_ticket, self.db, self.other, self.tid, 'Nope', 1, 2)
        self.assert_problem(403, c.add_cc, self.db, self.other, self.tid, 'supervisor')
        self.assert_problem(403, c.remove_cc, self.db, self.other, self.tid, 'other')

    def test_013_requester_and_supervisor_cannot_manage_cc(self):
        for a in (self.owner, self.supervisor):
            self.assert_problem(403, c.add_cc, self.db, a, self.tid, 'other')
            self.assert_problem(403, c.remove_cc, self.db, a, self.tid, 'other')

    def test_013_supervisor_cc_can_comment_like_requester(self):
        self.cc('supervisor')
        c.add_comment(self.db, self.supervisor, self.tid, 'Supervisor reply')

    def test_013_cc_validation_and_duplicates(self):
        self.assert_problem(400, c.add_cc, self.db, self.tech, self.tid, 'ghost')
        self.assert_problem(400, c.add_cc, self.db, self.tech, self.tid, 'owner')
        self.assert_problem(400, c.add_cc, self.db, self.tech, self.tid, '')
        self.assert_problem(400, c.add_cc, self.db, self.tech, self.tid, None)
        self.assert_problem(404, c.add_cc, self.db, self.tech, 9999, 'other')
        self.assertTrue(self.cc())
        self.assertFalse(self.cc())
        self.assertEqual(self.db.execute('SELECT count(*) FROM ticket_cc').fetchone()[0], 1)

    def test_013_remove_cc_revokes_access(self):
        self.cc()
        self.assertTrue(c.remove_cc(self.db, self.admin, self.tid, 'other'))
        self.assert_problem(404, c.ticket, self.db, self.other, self.tid)
        self.assertFalse(c.remove_cc(self.db, self.admin, self.tid, 'other'))

    def test_013_cc_changes_work_on_closed_tickets_and_are_audited(self):
        self.closed()
        self.cc()
        c.remove_cc(self.db, self.tech, self.tid, 'other')
        actions = [r[0] for r in self.db.execute('SELECT action FROM ticket_events WHERE ticket_id=? ORDER BY id', (self.tid,))]
        self.assertIn('cc_added', actions)
        self.assertIn('cc_removed', actions)

    def test_013_requester_change_keeps_original_requester_as_cc(self):
        c.edit_ticket(self.db, self.tech, self.tid, 'A test ticket', 1, 2, 'other')
        self.assertEqual(c.ticket(self.db, self.other, self.tid)['requester_id'], 'other')
        old = c.ticket(self.db, self.owner, self.tid)
        self.assertTrue(old['is_cc'])
        c.add_comment(self.db, self.owner, self.tid, 'Still involved')
        self.assertEqual([r['id'] for r in c.list_cc(self.db, old)], ['owner'])
        row = self.db.execute("SELECT details FROM ticket_events WHERE action='edited'").fetchone()
        self.assertIn('cc', row['details'])

    def test_013_new_requester_is_removed_from_cc_and_swap_back_works(self):
        self.cc()
        c.edit_ticket(self.db, self.tech, self.tid, 'A test ticket', 1, 2, 'other')
        t = c.ticket(self.db, self.other, self.tid)
        self.assertFalse(t['is_cc'])
        self.assertEqual([r['id'] for r in c.list_cc(self.db, t)], ['owner'])
        c.edit_ticket(self.db, self.tech, self.tid, 'A test ticket', 1, 2, 'owner')
        t = c.ticket(self.db, self.owner, self.tid)
        self.assertEqual([r['id'] for r in c.list_cc(self.db, t)], ['other'])
        self.assertFalse(t['is_cc'])

    def test_013_requester_change_on_closed_ticket_keeps_cc(self):
        self.closed()
        c.edit_ticket(self.db, self.admin, self.tid, 'A test ticket', 1, 2, 'other')
        self.assertTrue(c.ticket(self.db, self.owner, self.tid)['is_cc'])

    def test_013_failed_requester_change_adds_no_cc(self):
        self.assert_problem(400, c.edit_ticket, self.db, self.tech, self.tid, 'A test ticket', 1, 2, 'ghost')
        self.assertEqual(self.db.execute('SELECT count(*) FROM ticket_cc').fetchone()[0], 0)

    def test_013_cc_candidates_exclude_requester_and_existing_cc(self):
        t = c.ticket(self.db, self.tech, self.tid)
        self.assertNotIn('owner', [r['id'] for r in c.cc_candidates(self.db, self.tech, t)])
        self.cc()
        self.assertNotIn('other', [r['id'] for r in c.cc_candidates(self.db, self.tech, c.ticket(self.db, self.tech, self.tid))])
        self.assertEqual(c.cc_candidates(self.db, self.owner, t), [])

    def test_013_staff_visibility_and_owner_access_unchanged(self):
        for a in (self.supervisor, self.tech, self.admin):
            self.assertEqual(c.ticket(self.db, a, self.tid)['id'], self.tid)
        self.assert_problem(404, c.ticket, self.db, self.other, self.tid)


class UpdateWebTests(WebTests):
    def setUp(self):
        super().setUp()
        for h in (self.other, self.tech, self.admin):
            self.client.get('/tickets', headers=h)

    def add_cc(self, user='other'):
        return self.post(f'/tickets/{self.tid}/cc', self.tech, {'user': user})

    def test_013_cc_sees_ticket_in_my_tickets_and_can_comment(self):
        self.assertNotIn(b'Web ticket', self.client.get('/tickets?scope=mine', headers=self.other).data)
        self.assertEqual(self.add_cc().status_code, 303)
        self.assertIn(b'Web ticket', self.client.get('/tickets?scope=mine', headers=self.other).data)
        self.assertIn(b'Web ticket', self.client.get('/tickets', headers=self.other).data)
        self.assertEqual(self.post(f'/tickets/{self.tid}/comments', self.other, {'body': 'Hello'}).status_code, 303)

    def test_013_cc_can_view_attachment(self):
        self.assertEqual(self.client.get(f'/attachments/{self.aid}', headers=self.other).status_code, 404)
        self.add_cc()
        self.assertEqual(self.client.get(f'/attachments/{self.aid}', headers=self.other).status_code, 200)

    def test_013_non_staff_cannot_manage_cc(self):
        for h in (self.owner, self.other, self.headers('supervisor', 'boss')):
            self.assertEqual(self.post(f'/tickets/{self.tid}/cc', h, {'user': 'other'}).status_code, 403)
            self.assertEqual(self.post(f'/tickets/{self.tid}/cc/remove', h, {'user': 'other'}).status_code, 403)

    def test_013_cc_forms_visible_to_staff_only(self):
        page = self.client.get(f'/tickets/{self.tid}', headers=self.tech)
        self.assertIn(b'Add to CC', page.data)
        self.assertNotIn(b'Add to CC', self.client.get(f'/tickets/{self.tid}', headers=self.owner).data)

    def test_013_remove_cc_post(self):
        self.add_cc()
        self.assertEqual(self.post(f'/tickets/{self.tid}/cc/remove', self.tech, {'user': 'other'}).status_code, 303)
        self.assertEqual(self.client.get(f'/tickets/{self.tid}', headers=self.other).status_code, 404)

    def test_013_requester_change_through_form_keeps_old_requester(self):
        response = self.post(f'/tickets/{self.tid}/edit', self.tech,
                             {'subject': 'Moved', 'category': '1', 'priority': '2', 'requester': 'other'})
        self.assertEqual(response.status_code, 303)
        page = self.client.get(f'/tickets/{self.tid}', headers=self.owner)
        self.assertEqual(page.status_code, 200)
        self.assertIn(b'Moved', page.data)
        self.assertIn(b'Moved', self.client.get('/tickets?scope=mine', headers=self.owner).data)

    def test_013_csrf_required_for_cc(self):
        self.csrf(self.tech)
        self.assertEqual(self.client.post(f'/tickets/{self.tid}/cc', headers=self.tech, data={'user': 'other'}).status_code, 400)


def load_tests(loader, tests, pattern):
    suite = unittest.TestSuite()
    for cls in (UpdateCoreTests, UpdateWebTests):
        for name in sorted(cls.__dict__):
            if name.startswith('test_013_'):
                suite.addTest(cls(name))
    return suite
