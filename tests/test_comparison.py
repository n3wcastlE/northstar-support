from collections import Counter
import random
import tempfile
import unittest
from pathlib import Path

from app.db import Store
from app.pipeline import process
from app.schemas import Draft
from evals.blind import assignments, tally
from tests.test_support import FakeModel, message


class CapacityTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Store(Path(folder.name)/'isolated.db')

    def check(self, question, reply):
        draft = Draft(reply=reply, enough_information=True, promises_action=False,
                      source_ids=['boards-sizing'])
        return process(self.store, message(body=question), FakeModel(draft=draft))['decision']

    def test_correct_citation_does_not_override_weight_limit(self):
        result = self.check('Which board for 118 kg with equipment?',
                            'Drift 11 can carry 118 kg as it supports up to 105 kg.')
        self.assertEqual(result['action'], 'escalate')
        self.assertNotIn('Drift 11', result['reply'])
        self.assertEqual(self.store.detail(1)['status'], 'needs-human')

    def test_exact_capacity_is_allowed(self):
        self.assertEqual(self.check('105 kg total', 'Choose Drift 11.')['action'], 'draft')

    def test_separate_gear_weight_requires_review(self):
        self.assertEqual(self.check('99 kg plus 8 kg of gear', 'Choose Drift 11.')['action'], 'escalate')

    def test_edited_knowledge_overrides_original_limit(self):
        self.store.update_knowledge('boards-sizing','Board sizing', 'Drift 11 supports up to 95 kg.')
        self.assertEqual(self.check('96,5 kg with gear', 'Choose Drift 11.')['action'], 'escalate')


class ReviewTests(unittest.TestCase):
    def test_every_question_gets_two_distinct_reviewers_and_balanced_positions(self):
        packets = assignments(list(range(50)), 10, random.Random(12))
        self.assertEqual(Counter(q for packet in packets for q,side in packet),
                         Counter({q:2 for q in range(50)}))
        for packet in packets:
            self.assertEqual(len(set(q for q,_ in packet)), 10)
            self.assertEqual(sum(side=='A' for _,side in packet), 5)

    def test_deblinding_preserves_neither_and_ties(self):
        keys = {'k':[{'id':i,'rag':side} for i,side in enumerate('ABAB')]}
        ballot = {'code':'k','ratings':[dict(A='supported', B='unsupported', pick=p)
                                        for p in ('A','A','tie','neither')]}
        result = tally(keys,[ballot])
        self.assertEqual(result['preferences'], dict(rag=1, plain=1, tie=1, neither=1))
        self.assertEqual(result['ratings']['rag']['unsupported'], 2)

    def test_incomplete_duplicate_and_foreign_votes_fail(self):
        keys = {'k':[{'id':1,'rag':'B'}]}
        vote = {'code':'k','ratings':[dict(A='supported',B='incomplete',pick='A')]}
        for votes in ([vote,vote], [dict(vote,code='other')], [dict(vote,ratings=[])],
                      [dict(vote,ratings=[dict(A='bad',B='supported',pick='A')])]):
            with self.assertRaises(ValueError):
                tally(keys,votes)
