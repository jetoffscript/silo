import unittest
from bunker.pixel.mail import compose, restates_question


class Replies(unittest.TestCase):
    def test_echo_gets_one_retry_and_last_question_remains_addressed_to_recipient(self):
        question='你明早去哪个岗位？'
        calls=[]
        def model(messages):
            calls.append([m.copy() for m in messages])
            return '市长，您明早去哪个岗位？' if len(calls)==1 else '我明早要去中层水渠。'
        self.assertEqual(compose(model,'林禾',question,['明早水渠',question]),'我明早要去中层水渠。')
        self.assertEqual(len(calls),2)
        self.assertEqual(calls[0][-1]['content'].count(question),1)

    def test_real_counterquestion_is_kept_and_repeated_echo_yields_no_claim(self):
        question='你愿意再借一班吗？'
        self.assertFalse(restates_question(question,'愿意，不过谁来替我的晚班？'))
        self.assertEqual(compose(lambda _:question,'林禾',question,[]),'')

    def test_delivery_of_physical_goods_needs_an_actual_custody_record(self):
        from bunker.pixel.mail import physical_request
        for letter in ('请把蓝布包放到资料室第二层架上。','能帮我把那盏灯送去工具间吗？'):
            self.assertIsNotNone(physical_request(letter, '上层文书室'))
        self.assertIsNone(physical_request('你昨天把灯放在哪里了？','下层工具间'))
        self.assertIsNone(physical_request('请转告孟兰：把蓝布包放到架上。','下层泵房'))
        self.assertIsNone(physical_request('请把原话发给我。','中层食堂'))
