import unittest
from helpdesk import core as c
from tests.test_core import CoreTests, actor
from tests.test_web import WebTests


class UpdateCoreTests(CoreTests):
    def test_012_staff_edit_subject_open_and_closed(self):
        for a in (self.tech, self.admin):
            self.assertTrue(c.edit_ticket(self.db, a, self.tid, 'Edited by ' + a.id, 1, 2))
            self.assertEqual(c.ticket(self.db, a, self.tid)['subject'], 'Edited by ' + a.id)
        self.closed()
        c.edit_ticket(self.db, self.admin, self.tid, 'Edited while closed', 1, 2)
        t = c.ticket(self.db, self.admin, self.tid)
        self.assertEqual((t['status'], t['subject']), ('closed', 'Edited while closed'))

    def test_012_only_staff_can_edit(self):
        for a in (self.owner, self.supervisor, self.other):
            self.assert_problem(403, c.edit_ticket, self.db, a, self.tid, 'Nope', 1, 2)
        self.assertEqual(c.ticket(self.db, self.owner, self.tid)['subject'], 'A test ticket')

    def test_012_requester_reassignment_moves_access(self):
        c.touch_user(self.db, self.other)
        c.edit_ticket(self.db, self.tech, self.tid, 'A test ticket', 1, 2, 'other')
        self.assertEqual(c.ticket(self.db, self.other, self.tid)['requester_id'], 'other')
        self.assertEqual(c.ticket(self.db, self.owner, self.tid)['id'], self.tid)  # now CC'd
        self.closed()
        c.set_reopen(self.db, self.admin, True)
        self.assert_problem(403, c.change_status, self.db, self.owner, self.tid, 'open')
        c.change_status(self.db, self.other, self.tid, 'open')

    def test_012_requester_can_be_changed_on_closed_ticket(self):
        c.touch_user(self.db, self.other)
        self.closed()
        c.edit_ticket(self.db, self.admin, self.tid, 'A test ticket', 1, 2, 'other')
        t = c.ticket(self.db, self.admin, self.tid)
        self.assertEqual((t['status'], t['requester_id']), ('closed', 'other'))

    def test_012_edit_validation(self):
        for subject, requester in [('', None), ('X' * 201, None), ('Valid', 'ghost'), ('Valid', 'x' * 300)]:
            with self.subTest(subject=subject[:5], requester=(requester or '')[:5]):
                self.assert_problem(400, c.edit_ticket, self.db, self.tech, self.tid, subject, 1, 2, requester)
        self.assert_problem(404, c.edit_ticket, self.db, self.tech, 9999, 'Valid', 1, 2)
        self.assertEqual(c.ticket(self.db, self.owner, self.tid)['subject'], 'A test ticket')

    def test_012_noop_edit_creates_no_event(self):
        self.assertFalse(c.edit_ticket(self.db, self.tech, self.tid, 'A test ticket', 1, 2, 'owner'))
        count = self.db.execute("SELECT count(*) FROM ticket_events WHERE action='edited'").fetchone()[0]
        self.assertEqual(count, 0)

    def test_012_edit_is_audited(self):
        c.touch_user(self.db, self.other)
        c.edit_ticket(self.db, self.tech, self.tid, 'Renamed', 2, 3, 'other')
        row = self.db.execute("SELECT * FROM ticket_events WHERE action='edited'").fetchone()
        self.assertEqual(row['actor_id'], self.tech.id)
        for text in ('Renamed', 'A test ticket', 'Hardware', 'High', 'other'):
            self.assertIn(text, row['details'])

    def test_012_inactive_existing_classification_does_not_block_edit(self):
        c.save_taxonomy(self.db, self.admin, 'categories', 1, 'General', False)
        c.edit_ticket(self.db, self.tech, self.tid, 'Still editable', 1, 2)
        c.save_taxonomy(self.db, self.admin, 'categories', 2, 'Hardware', False)
        self.assert_problem(400, c.edit_ticket, self.db, self.tech, self.tid, 'Still editable', 2, 2)

    def test_012_staff_create_for_another_requester(self):
        for creator in (self.tech, self.admin):
            tid = c.create_ticket(self.db, creator, 'Phone call', 'Details', 1, 2, requester_id='owner')
            t = c.ticket(self.db, self.owner, tid)
            self.assertEqual(t['requester_id'], 'owner')
            self.assert_problem(404, c.ticket, self.db, self.other, tid)
            row = self.db.execute("SELECT * FROM ticket_events WHERE ticket_id=? AND action='created'", (tid,)).fetchone()
            self.assertEqual(row['actor_id'], creator.id)
            self.assertIn('owner', row['details'])

    def test_012_staff_default_and_explicit_self_requester(self):
        for requester in (None, '', self.tech.id):
            tid = c.create_ticket(self.db, self.tech, 'Mine', 'Body', 1, 2, requester_id=requester)
            self.assertEqual(c.ticket(self.db, self.tech, tid)['requester_id'], self.tech.id)

    def test_012_non_staff_cannot_create_for_others(self):
        before = self.db.execute('SELECT count(*) FROM tickets').fetchone()[0]
        c.touch_user(self.db, self.other)
        for a in (self.owner, self.supervisor):
            self.assert_problem(403, c.create_ticket, self.db, a, 'Forged', 'Body', 1, 2, (), 'other')
            tid = c.create_ticket(self.db, a, 'Self', 'Body', 1, 2, requester_id=a.id)
            self.assertEqual(c.ticket(self.db, a, tid)['requester_id'], a.id)
        after = self.db.execute('SELECT count(*) FROM tickets').fetchone()[0]
        self.assertEqual(after, before + 2)

    def test_012_unknown_requester_creates_nothing(self):
        before = self.db.execute('SELECT count(*) FROM tickets').fetchone()[0]
        self.assert_problem(400, c.create_ticket, self.db, self.tech, 'Ghost', 'Body', 1, 2, (), 'ghost')
        self.assertEqual(self.db.execute('SELECT count(*) FROM tickets').fetchone()[0], before)

    def test_012_requester_choices_and_touch_user(self):
        self.assertEqual(c.requester_choices(self.db, self.owner), [])
        c.touch_user(self.db, self.tech)
        ids = [r['id'] for r in c.requester_choices(self.db, self.tech)]
        self.assertIn('owner', ids)
        self.assertIn('technician', ids)
        c.touch_user(self.db, c.Actor('technician', 'Renamed Tech', c.ROLES['technician']))
        self.assertIn('Renamed Tech', [r['name'] for r in c.requester_choices(self.db, self.admin)])
        self.assertEqual(self.db.execute('SELECT count(*) FROM ticket_events').fetchone()[0], 1)

    def test_012_duplicate_display_names_are_disambiguated(self):
        for uid in ('abcdef123456', 'zyxwvu987654'):
            c.touch_user(self.db, c.Actor(uid, 'Same Name', c.ROLES['requester']))
        labels = [r['label'] for r in c.requester_choices(self.db, self.admin) if r['name'] == 'Same Name']
        self.assertEqual(len(set(labels)), 2)
        self.assertTrue(all('(' in label for label in labels))


class UpdateWebTests(WebTests):
    def test_012_edit_form_replaces_classification(self):
        self.post(f'/tickets/{self.tid}/status', self.tech, {'status': 'closed'})
        page = self.client.get(f'/tickets/{self.tid}', headers=self.tech)
        self.assertIn(b'Edit ticket', page.data)
        self.assertNotIn(b'Update classification', page.data)
        self.assertIn(b'name="requester"', page.data)
        owner_page = self.client.get(f'/tickets/{self.tid}', headers=self.owner)
        self.assertNotIn(b'Edit ticket', owner_page.data)

    def test_012_staff_edit_post_on_closed_ticket(self):
        self.client.get('/tickets', headers=self.other)
        self.post(f'/tickets/{self.tid}/status', self.tech, {'status': 'closed'})
        response = self.post(f'/tickets/{self.tid}/edit', self.tech,
                             {'subject': 'Moved', 'category': '1', 'priority': '2', 'requester': 'other'})
        self.assertEqual(response.status_code, 303)
        self.assertEqual(self.client.get(f'/tickets/{self.tid}', headers=self.owner).status_code, 200)
        page = self.client.get(f'/tickets/{self.tid}', headers=self.other)
        self.assertEqual(page.status_code, 200)
        self.assertIn(b'Moved', page.data)

    def test_012_non_staff_edit_forbidden_and_csrf_required(self):
        data = {'subject': 'Forged', 'category': '1', 'priority': '2'}
        self.assertEqual(self.post(f'/tickets/{self.tid}/edit', self.owner, data).status_code, 403)
        self.assertEqual(self.post(f'/tickets/{self.tid}/edit', self.headers('supervisor', 'boss'), data).status_code, 403)
        self.csrf(self.tech)
        self.assertEqual(self.client.post(f'/tickets/{self.tid}/edit', headers=self.tech, data=data).status_code, 400)

    def test_012_new_ticket_requester_field_staff_only(self):
        self.assertIn(b'name="requester"', self.client.get('/tickets/new', headers=self.tech).data)
        self.assertNotIn(b'name="requester"', self.client.get('/tickets/new', headers=self.owner).data)

    def test_012_staff_create_ticket_for_requester(self):
        response = self.post('/tickets/new', self.tech, {'subject': 'Walk-up', 'body': 'Body', 'category': '1',
                                                         'priority': '2', 'requester': 'owner'})
        self.assertEqual(response.status_code, 303)
        self.assertEqual(self.client.get(response.location, headers=self.owner).status_code, 200)
        self.assertEqual(self.client.get(response.location, headers=self.other).status_code, 404)

    def test_012_forged_requester_field_forbidden(self):
        self.client.get('/tickets', headers=self.other)
        response = self.post('/tickets/new', self.owner, {'subject': 'Forged', 'body': 'Body', 'category': '1',
                                                         'priority': '2', 'requester': 'other'})
        self.assertEqual(response.status_code, 403)

    def test_012_visitors_become_selectable(self):
        self.client.get('/tickets', headers=self.other)
        self.assertIn(b'value="other"', self.client.get('/tickets/new', headers=self.tech).data)


def load_tests(loader, tests, pattern):
    suite = unittest.TestSuite()
    for cls in (UpdateCoreTests, UpdateWebTests):
        for name in sorted(cls.__dict__):
            if name.startswith('test_012_'):
                suite.addTest(cls(name))
    return suite
