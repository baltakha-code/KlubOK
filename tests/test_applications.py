import tempfile
import unittest
from unittest.mock import Mock
from bot.__main__ import handle, handle_callback
from bot.agent import Agent
from bot.journal import Journal


class ApplicationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.journal = Journal(tmp.name)
        self.agent = Agent(self.journal)
        self.api = Mock()

    def cb(self, data, user, chat=None):
        handle_callback({'id': '1', 'data': data, 'from': {'id': user}, 'message': {'chat': {'id': chat or user}}}, self.api, self.agent, '99')

    def sent_to(self, chat):
        return [c.args[1] for c in self.api.send.call_args_list if str(c.args[0]) == str(chat)]

    def test_full_cycle(self):
        handle({'chat': {'id': 5, 'type': 'private'}, 'text': 'Подать заявку'}, self.api, self.agent, '99')
        kb = self.api.send.call_args.kwargs['inline']
        self.assertEqual(len(kb), 3)
        self.cb('ev:movie', 5); self.cb('ok:movie', 5)
        text = self.sent_to(5)[-1]
        self.assertIn('Ожидает рассмотрения', text)
        case_id = next(iter(self.agent.apps.open_items()))
        self.assertIn(case_id, self.sent_to(99)[-1])
        self.cb('ok:movie', 5)  # duplicate
        self.assertEqual(len(self.agent.apps.open_items()), 1)
        self.cb(f'a:issue:{case_id}', 5, 5)  # non-admin
        self.assertEqual(self.agent.apps.get(case_id)['status'], 'pending')
        self.cb(f'a:issue:{case_id}', 99)
        ticket = self.sent_to(5)[-1]
        for part in ('KO-', 'Киновечер', '2 декабря', '18:00', 'зал А'):
            self.assertIn(part, ticket)
        n = len(self.sent_to(5))
        self.cb(f'a:issue:{case_id}', 99)  # no second ticket
        self.assertEqual(len(self.sent_to(5)), n)
        self.cb(f'a:close:{case_id}', 99)
        self.assertIn('закрыто', self.sent_to(5)[-1])
        self.assertEqual(self.journal.read()[-1]['activity'], 'resolved')
        raw = self.journal.path.read_text(encoding='utf-8')
        self.assertNotIn('"chat', raw)

    def test_reject_and_queue(self):
        self.cb('ok:mic', 7)
        case_id = next(iter(self.agent.apps.open_items()))
        handle({'chat': {'id': 99, 'type': 'private'}, 'text': '/queue'}, self.api, self.agent, '99')
        self.assertIn('Открытый микрофон', self.sent_to(99)[-1])
        self.cb(f'a:reject:{case_id}', 99)
        self.assertIn('отклонена', self.sent_to(7)[-1])
        self.cb(f'a:issue:{case_id}', 99)
        self.assertIsNone(self.agent.apps.get(case_id)['ticket'])
