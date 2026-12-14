import copy
import hashlib
import unittest
from check_rpx import build
from compile_group import compile_group, plan_closure

def inputs():
    raw=build(chain=True)
    return raw,{"target":{"entry_point":"0x00001020","sha256":hashlib.sha256(raw).hexdigest()},
                "functions":[{"start":"0x00001020","end":"0x00001034","callees":["0x00001040"]},
                             {"start":"0x00001040","end":"0x00001048","callees":[]}]}

class GroupTests(unittest.TestCase):
    def test_select_only_group(self):
        raw,m=inputs()
        code,summary=compile_group(raw,m)
        self.assertEqual(summary,{"entry":"0x1020","functions":2,"bytes":28,
                                  "applied_selected_relocations":1})
        self.assertIn("f_00001040(s, depth)",code)
        self.assertNotIn("dispatch_known",code)

    def test_bad_sha(self):
        raw,m=inputs()
        m["target"]["sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"SHA-256"):
            compile_group(raw,m)

    def test_missing_and_inaccurate_callee(self):
        raw,m=inputs()
        t=copy.deepcopy(m)
        t["functions"].pop()
        with self.assertRaisesRegex(ValueError,"missing callee"):
            compile_group(raw,t)
        m["functions"][0]["callees"]=[]
        with self.assertRaisesRegex(ValueError,"call edges"):
            compile_group(raw,m)

    def test_unresolved_in_selected_code(self):
        raw,m=inputs()
        m["functions"].append({"start":"0x1000","end":"0x1020","callees":[]})
        with self.assertRaisesRegex(ValueError,"remains unresolved"):
            compile_group(raw,m,entry=0x1000)

    def test_reject_invalid_addresses(self):
        _,m=inputs()
        m["functions"][0]["end"]="0x1_034"
        with self.assertRaisesRegex(ValueError,"invalid hex"):
            plan_closure(m)

if __name__=="__main__":
    unittest.main()
