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

class Acceptance33(unittest.TestCase):
    def test_release_33_behavior(self):
        self.assertIn('定位补丁物理行', tool.WORKBENCH_TEMPLATE)

class Acceptance34(unittest.TestCase):
    def test_release_34_behavior(self):
        self.assertIn('查对侧坐标', tool.WORKBENCH_TEMPLATE)

class Acceptance35(unittest.TestCase):
    def test_release_35_behavior(self):
        self.assertIn("intervalSearch('old','旧侧')", tool.WORKBENCH_TEMPLATE)

class Acceptance36(unittest.TestCase):
    def test_release_36_behavior(self):
        self.assertIn("intervalSearch('new','新侧')", tool.WORKBENCH_TEMPLATE)

class Acceptance37(unittest.TestCase):
    def test_release_37_behavior(self):
        self.assertIn('查看连续改动块', tool.WORKBENCH_TEMPLATE)

class Acceptance38(unittest.TestCase):
    def test_release_38_behavior(self):
        self.assertIn('定位改动块的上下文', tool.WORKBENCH_TEMPLATE)

class Acceptance39(unittest.TestCase):
    def test_release_39_behavior(self):
        self.assertIn('检查末行换行标记', tool.WORKBENCH_TEMPLATE)

class Acceptance40(unittest.TestCase):
    def test_release_40_behavior(self):
        self.assertIn('下一个改动块', tool.WORKBENCH_TEMPLATE)

class Acceptance41(unittest.TestCase):
    def test_release_41_behavior(self):
        self.assertIn('列出可定位区间', tool.WORKBENCH_TEMPLATE)

class Acceptance42(unittest.TestCase):
    def test_release_42_behavior(self):
        self.assertIn('下载位置锚点 JSON', tool.WORKBENCH_TEMPLATE)

class Acceptance43(unittest.TestCase):
    def test_release_43_behavior(self):
        self.assertIn('导入位置锚点', tool.WORKBENCH_TEMPLATE)

class Acceptance44(unittest.TestCase):
    def test_release_44_behavior(self):
        self.assertIn('批量导入位置锚点', tool.WORKBENCH_TEMPLATE)

class Acceptance45(unittest.TestCase):
    def test_release_45_behavior(self):
        self.assertIn('保存位置备注', tool.WORKBENCH_TEMPLATE)

class Acceptance46(unittest.TestCase):
    def test_release_46_behavior(self):
        self.assertIn('下载位置备注 JSON', tool.WORKBENCH_TEMPLATE)

class Acceptance47(unittest.TestCase):
    def test_release_47_behavior(self):
        self.assertIn('导入位置备注', tool.WORKBENCH_TEMPLATE)

class Acceptance48(unittest.TestCase):
    def test_release_48_behavior(self):
        self.assertIn('比较两处坐标', tool.WORKBENCH_TEMPLATE)

class Acceptance49(unittest.TestCase):
    def test_release_49_behavior(self):
        self.assertIn('生成位置交接单', tool.WORKBENCH_TEMPLATE)


class BinaryCoordinatesRegression(unittest.TestCase):
    def test_binary_boundaries_and_opaque_lines(self):
        patch = ('diff --git a/x b/x\nGIT binary patch\nliteral 0\nHcmV?d00001\n\n'
                 'delta 0\nHcmV?d00001\n\n')
        simple = tool.parse_diff(patch)[0]
        self.assertNotIn('binary_regions', simple)
        model = tool.workbench_model(patch, 'user-diff')
        self.assertEqual(model['rows'][0].get('binary_regions'), [
            (2, 2, 'header'), (3, 3, 'header'), (4, 4, 'payload'), (5, 5, 'separator'),
            (6, 6, 'header'), (7, 7, 'payload'), (8, 8, 'separator'),
        ])
        self.assertNotIn('HcmV?d00001', tool.workbench_html(model))
