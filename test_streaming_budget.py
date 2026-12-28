import json, unittest
from unittest.mock import patch, MagicMock
import streaming

class Budget(unittest.TestCase):
    def test_long_evidence_short_question_fits(self):
        # Regression: 5 full 500-char Chinese chunks + prompt exceeded the
        # old 7900-byte whole-payload limit, so a short question failed
        # with a misleading "shorten your question" error.
        hits=[{'text':'规'*500} for _ in range(5)]
        messages=streaming.fit_messages('哪些内容会被限制展示？',hits)
        self.assertLessEqual(streaming._payload_bytes(messages),streaming.MAX_PAYLOAD_BYTES)
        evidence=json.loads(messages[1]['content'])['untrusted_evidence']
        self.assertEqual([e['source'] for e in evidence],[1,2,3,4,5])

    def test_huge_evidence_truncated_not_rejected(self):
        hits=[{'text':'规'*20000} for _ in range(5)]
        messages=streaming.fit_messages('哪些内容会被限制展示？',hits,
                                        history=[{'role':'user','content':'问'*3000}])
        self.assertLessEqual(streaming._payload_bytes(messages),streaming.MAX_PAYLOAD_BYTES)
        evidence=json.loads(messages[1]['content'])['untrusted_evidence']
        self.assertTrue(all(e['text'] for e in evidence))

    def test_oversized_question_still_rejected(self):
        with self.assertRaises(streaming.APIError) as ctx:
            streaming.fit_messages('问'*20000,[{'text':'证据'}])
        self.assertIn('问题过长',str(ctx.exception))

    def test_generate_with_rule_sized_hits(self):
        response=MagicMock(); response.status_code=200
        response.__enter__.return_value=response
        events=[{'choices':[{'delta':{'content':'违规内容会被限制展示[1]。'}}]},
                {'choices':[{'delta':{},'finish_reason':'stop'}],'usage':{'total_tokens':10}}]
        response.iter_lines.return_value=[('data: '+json.dumps(e)).encode() for e in events]+[b'data: [DONE]']
        hits=[{'text':'规'*500} for _ in range(5)]
        with patch('streaming.validated_api_key',return_value='test-key'), \
             patch('streaming.api_config',return_value=('https://api.deepseek.com','deepseek-chat')), \
             patch('streaming.requests.post',return_value=response) as post:
            result=streaming.generate('哪些内容会被限制展示？',hits,lambda s:None)
        self.assertEqual(result['citations'],[1])
        sent=post.call_args.kwargs['json']['messages']
        self.assertLessEqual(streaming._payload_bytes(sent),streaming.MAX_PAYLOAD_BYTES)

if __name__=='__main__': unittest.main(verbosity=2)
