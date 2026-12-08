import unittest
import hunkparcel as tool


class Acceptance30(unittest.TestCase):
    def test_release_30_behavior(self):
        patch = '--- x\n+++ x\n@@ -2,2 +3,2 @@\n context\n-secret\n+private\n'
        model = tool.workbench_model(patch, 'user-diff')
        found = model['rows'][0]['hunks'][0].get('coordinates')
        self.assertIsNotNone(found)
        self.assertEqual(found, [dict(kind='context', physical=4, old='2', new='3'),
                                 dict(kind='delete', physical=5, old='3', new=None),
                                 dict(kind='add', physical=6, old=None, new='4')])
        self.assertNotIn('secret', tool.workbench_html(model))
        self.assertNotIn('private', str(found))

class Acceptance31(unittest.TestCase):
    def test_release_31_behavior(self):
        self.assertIn("sideSearch('old', '旧侧')", tool.WORKBENCH_TEMPLATE)

class Acceptance32(unittest.TestCase):
    def test_release_32_behavior(self):
        self.assertIn("sideSearch('new', '新侧')", tool.WORKBENCH_TEMPLATE)
