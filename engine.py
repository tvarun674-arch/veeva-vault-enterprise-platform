def transition(state, target, role):
    allowed={("draft","review"):"author",("review","approved"):"reviewer",("review","draft"):"reviewer",("approved","archived"):"admin"}
    if allowed.get((state,target)) != role or (state,target) not in allowed:
        raise ValueError("Unauthorized transition")
    return target

import unittest

class EngineTests(unittest.TestCase):
  def test_core(self):
    assert transition("draft","review","author")=="review"
    with self.assertRaises(ValueError): transition("draft","approved","author")

if __name__ == '__main__':
    unittest.main()
