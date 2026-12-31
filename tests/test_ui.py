"""
tests/test_ui.py - 界面层离屏回归测试（Qt offscreen，不弹真实窗口）

运行方式同 test_core：python -m unittest discover -s tests -v
覆盖：真太阳时输入字段（城市可搜索下拉/条件显隐/手填经度）、校正解析逻辑、
      QimenWorker 透传校正说明、五种术数视图离屏绘制。
"""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import datetime
import os
import sys
import tempfile
import unittest
from unittest import mock

from PySide6.QtWidgets import QApplication, QMessageBox, QLineEdit, QComboBox

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import ui.main_window as mw
from ui.main_window import MainWindow, QimenWorker
from ui.input_dialog import InputDialog
from ui.archive_dialog import ArchiveDialog
from core.archive import build_archive, save_archive, read_archive, list_archives
from ui.bazi_view import BaziView
from ui.qimen_view import QimenView
from ui.meihua_view import MeihuaView
from ui.tarot_view import TarotView
from ui.liuren_view import LiurenView
from core.cities import MANUAL_CITY
from core.qimen.paipan import pai_pan
from core.meihua.paipan import build_full_gua
from core.tarot.draw import draw_spread
from core.liuren.xiaoliuren import qike_by_numbers
from core.bazi.bazi import paipan as bazi_paipan
from core.solar_time import true_solar_time, describe_true_solar


def _app():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


class TestUITrueSolar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _app()
        cls.win = MainWindow()

    def test_meihua_style_visibility(self):
        """梅花式：city/solar_mode 仅在「时间起卦」显示；手填经度随城市联动"""
        fields = [
            {'name': 'method', 'label': '起卦方式', 'type': 'select', 'default': '数字起卦',
             'options': ['数字起卦', '时间起卦', '汉字起卦']},
            *MainWindow._solar_fields('所在地'),
        ]
        for f in fields:
            if f.get('name') in ('city', 'solar_mode'):
                f['visible_if'] = {'field': 'method', 'value': '时间起卦'}
        dlg = InputDialog("test", fields, None, method='meihua')
        self.assertTrue(dlg.rows['city'][2].isHidden())
        self.assertTrue(dlg.rows['solar_mode'][2].isHidden())
        self.assertTrue(dlg.rows['manual_lon'][2].isHidden())
        dlg.inputs['method'].setCurrentText('时间起卦')
        self.assertFalse(dlg.rows['city'][2].isHidden())
        self.assertFalse(dlg.rows['solar_mode'][2].isHidden())
        dlg.inputs['city'].setCurrentText(MANUAL_CITY)
        self.assertFalse(dlg.rows['manual_lon'][2].isHidden())
        dlg.inputs['manual_lon'].setText('104.07')
        vals = dlg.get_values()
        self.assertEqual(vals['city'], MANUAL_CITY)
        self.assertEqual(vals['manual_lon'], '104.07')

    def test_liuren_style_visibility(self):
        """小六壬式：city/solar_mode 仅在「时间起课」显示"""
        fields = [
            {'name': 'method', 'label': '起课方式', 'type': 'select', 'default': '时间起课',
             'options': ['时间起课', '数字起课']},
            *MainWindow._solar_fields('所在地'),
        ]
        for f in fields:
            if f.get('name') in ('city', 'solar_mode'):
                f['visible_if'] = {'field': 'method', 'value': '时间起课'}
        dlg = InputDialog("test", fields, None, method='liuren')
        self.assertFalse(dlg.rows['city'][2].isHidden())
        dlg.inputs['method'].setCurrentText('数字起课')
        self.assertTrue(dlg.rows['city'][2].isHidden())
        self.assertTrue(dlg.rows['solar_mode'][2].isHidden())

    def test_resolve_solar_time(self):
        dt = datetime.datetime(1995, 8, 15, 10, 30)
        t, note, err = self.win._resolve_solar_time(dt, {'city': '成都', 'solar_mode': '开启'})
        self.assertIsNone(err)
        self.assertIn('真太阳时校正：成都 104.07°E', note)
        self.assertEqual(t, datetime.datetime(1995, 8, 15, 9, 21))

        t, note, err = self.win._resolve_solar_time(dt, {'city': '四川', 'solar_mode': '开启'})
        self.assertIsNone(err)
        self.assertIn('近似地点', note)

        t, note, err = self.win._resolve_solar_time(dt, {'city': '北京', 'solar_mode': '关闭'})
        self.assertEqual(t, dt)
        self.assertIsNone(err)
        self.assertIn('未启用', note)

        _, _, err = self.win._resolve_solar_time(dt, {'city': '', 'solar_mode': '开启'})
        self.assertIsNotNone(err)
        _, _, err = self.win._resolve_solar_time(dt, {'city': '乱写', 'solar_mode': '开启'})
        self.assertIsNotNone(err)
        _, _, err = self.win._resolve_solar_time(
            dt, {'city': MANUAL_CITY, 'solar_mode': '开启', 'manual_lon': 'abc'})
        self.assertIsNotNone(err)
        _, _, err = self.win._resolve_solar_time(
            dt, {'city': MANUAL_CITY, 'solar_mode': '开启', 'manual_lon': '20'})
        self.assertIsNotNone(err)

        t, note, err = self.win._resolve_solar_time(
            dt, {'city': MANUAL_CITY, 'solar_mode': '开启', 'manual_lon': '104.07'})
        self.assertIsNone(err)
        self.assertEqual(t, datetime.datetime(1995, 8, 15, 9, 21))

    def test_city_field_editable_and_smart_fill(self):
        fields = [*MainWindow._solar_fields('出生地')]
        dlg = InputDialog("test", fields, None, method='bazi')
        self.assertEqual(dlg.get_values()['city'], '')
        dlg._apply_extracted({'city': '深圳'})
        self.assertEqual(dlg.get_values()['city'], '深圳')

    def test_qimen_worker_attaches_note(self):
        captured = []
        worker = QimenWorker(datetime.datetime(2024, 6, 21, 10, 0), "面试", "北京",
                             solar_note="真太阳时校正：测试", input_datetime="2024-06-21 10:14")
        worker.pan_ready.connect(lambda r: captured.append(r))
        worker.run()
        self.assertEqual(len(captured), 1)
        self.assertEqual(captured[0].get("solar_note"), "真太阳时校正：测试")
        self.assertEqual(captured[0].get("input_datetime"), "2024-06-21 10:14")

    def test_views_render(self):
        dt_in = datetime.datetime(1995, 8, 15, 13, 0)
        info = true_solar_time(dt_in, 104.07)
        note = describe_true_solar(info, {"name": "成都"})
        bazi = bazi_paipan(info["corrected"], "男")
        bazi.update({"birthplace": "成都", "input_datetime": "1995-08-15 13:00", "solar_note": note})
        qimen = pai_pan(info["corrected"], "求财", "成都")
        qimen.update({"solar_note": note, "input_datetime": "1995-08-15 13:00"})
        meihua = build_full_gua(8, 6, 2)
        meihua["solar_note"] = note
        liuren = qike_by_numbers(4, 12, 9)
        liuren["solar_note"] = note
        tarot = draw_spread("凯尔特十字")

        views = [QimenView(qimen), MeihuaView(meihua), TarotView(tarot),
                 LiurenView(liuren), BaziView(bazi)]
        for v in views:
            v.resize(520, 520)
            v.grab()  # paintEvent 不应抛异常
        self.assertIn("真太阳时校正", views[-1].toPlainText())


class _FakeDialog:
    """
    替代真实 InputDialog：exec 直接 Accepted，get_values 返回测试指定值。
    同时用真实 InputDialog 构造一次并回填测试值，以校验各处理器传入的字段定义本身合法、
    条件显隐（如梅花/小六壬按方式隐藏城市字段）真实生效。
    """
    DialogCode = InputDialog.DialogCode
    values = {}
    last_real = None

    def __init__(self, title, fields, parent=None, method=""):
        real = InputDialog(title, fields, None, method=method)
        for k, v in type(self).values.items():
            w = real.inputs.get(k)
            if w is None:
                continue
            if isinstance(w, QLineEdit):
                w.setText(str(v) if v is not None else "")
            elif isinstance(w, QComboBox):
                w.setCurrentText(str(v) if v is not None else "")
        type(self).last_real = real

    def exec(self):
        return InputDialog.DialogCode.Accepted

    def get_values(self):
        return dict(self.values)


class TestUIHandlers(unittest.TestCase):
    """端到端：用假弹窗驱动真实的 on_*_start 处理器（含视图构建）"""

    @classmethod
    def setUpClass(cls):
        cls.app = _app()
        cls.win = MainWindow()

    def setUp(self):
        self.win._show_welcome()

    def _run(self, handler, values):
        _FakeDialog.values = values
        with mock.patch.object(mw, "InputDialog", _FakeDialog), \
                mock.patch.object(QMessageBox, "warning", return_value=None) as warn, \
                mock.patch.object(QMessageBox, "critical", return_value=None) as crit:
            handler()
            self.app.processEvents()
        self.assertFalse(crit.called, "不应触发 critical 弹窗")
        return warn

    def test_qimen_handler_with_city(self):
        self._run(self.win.on_qimen_start, {
            'matter': '面试', 'location': '北京', 'time_mode': '指定时间',
            'dt': datetime.datetime(1995, 8, 15, 13, 0),
            'city': '成都', 'solar_mode': '开启', 'manual_lon': '',
        })
        self.win.worker.wait(3000)
        self.app.processEvents()
        r = self.win.current_result
        self.assertIsNotNone(r)
        self.assertEqual(r['hour_gz'], '戊午')           # 校正后 11:51 为午时
        self.assertEqual(r['input_datetime'], '1995-08-15 13:00')
        self.assertIn('真太阳时校正：成都', r['solar_note'])
        self.assertEqual(type(self.win.result_view).__name__, 'QimenView')
        self.assertFalse(_FakeDialog.last_real.rows['city'][2].isHidden())
        self.assertTrue(_FakeDialog.last_real.rows['manual_lon'][2].isHidden())

    def test_qimen_handler_missing_city_warns(self):
        warn = self._run(self.win.on_qimen_start, {
            'matter': '面试', 'location': '北京', 'time_mode': '当前时间',
            'dt': datetime.datetime.now(), 'city': '', 'solar_mode': '开启', 'manual_lon': '',
        })
        self.assertTrue(warn.called)
        self.assertIsNone(self.win.current_result)

    def test_meihua_time_handler(self):
        self._run(self.win.on_meihua_start, {
            'method': '时间起卦', 'num1': '', 'num2': '', 'num3': '',
            'char_text': '', 'char_mode': '笔画数法',
            'city': '成都', 'solar_mode': '开启', 'manual_lon': '',
            'question': '测试', 'background': '', 'waiying': '',
        })
        r = self.win.current_result
        self.assertIn('真太阳时校正：成都', r['solar_note'])
        self.assertIn('input_datetime', r)
        self.assertEqual(type(self.win.result_view).__name__, 'MeihuaView')
        self.assertFalse(_FakeDialog.last_real.rows['city'][2].isHidden())

    def test_meihua_number_skips_city(self):
        warn = self._run(self.win.on_meihua_start, {
            'method': '数字起卦', 'num1': '4', 'num2': '12', 'num3': '9',
            'char_text': '', 'char_mode': '笔画数法',
            'city': '', 'solar_mode': '开启', 'manual_lon': '',
            'question': '', 'background': '', 'waiying': '',
        })
        self.assertFalse(warn.called)
        self.assertNotIn('solar_note', self.win.current_result)
        self.assertEqual(type(self.win.result_view).__name__, 'MeihuaView')
        self.assertTrue(_FakeDialog.last_real.rows['city'][2].isHidden())

    def test_liuren_time_handler(self):
        self._run(self.win.on_liuren_start, {
            'method': '时间起课', 'num1': '', 'num2': '', 'num3': '',
            'city': '成都', 'solar_mode': '开启', 'manual_lon': '',
            'question': '', 'background': '',
        })
        r = self.win.current_result
        self.assertIn('真太阳时校正：成都', r['solar_note'])
        self.assertIn('input_datetime', r)
        self.assertEqual(type(self.win.result_view).__name__, 'LiurenView')
        self.assertFalse(_FakeDialog.last_real.rows['city'][2].isHidden())

    def test_liuren_numbers_skip_city(self):
        warn = self._run(self.win.on_liuren_start, {
            'method': '数字起课', 'num1': '4', 'num2': '12', 'num3': '9',
            'city': '', 'solar_mode': '开启', 'manual_lon': '',
            'question': '', 'background': '',
        })
        self.assertFalse(warn.called)
        self.assertEqual(self.win.current_result['name'], '小吉')
        self.assertNotIn('solar_note', self.win.current_result)
        self.assertTrue(_FakeDialog.last_real.rows['city'][2].isHidden())

    def test_bazi_handler_solar_on(self):
        self._run(self.win.on_bazi_start, {
            'gender': '男', 'birthday': datetime.datetime(1995, 8, 15, 13, 0),
            'city': '成都', 'solar_mode': '开启', 'manual_lon': '', 'question': '',
        })
        r = self.win.current_result
        self.assertEqual(r['datetime'], '1995-08-15 11:51')
        self.assertEqual(r['pillars']['time']['ganzhi'], '戊午')
        self.assertEqual(r['input_datetime'], '1995-08-15 13:00')
        self.assertIn('真太阳时校正：成都', r['solar_note'])
        self.assertEqual(r['birthplace'], '成都')
        self.assertEqual(type(self.win.result_view).__name__, 'BaziView')

    def test_bazi_handler_solar_off(self):
        self._run(self.win.on_bazi_start, {
            'gender': '男', 'birthday': datetime.datetime(1995, 8, 15, 13, 0),
            'city': '', 'solar_mode': '关闭', 'manual_lon': '', 'question': '',
        })
        r = self.win.current_result
        self.assertEqual(r['datetime'], '1995-08-15 13:00')
        self.assertIn('未启用', r['solar_note'])

    def test_bazi_handler_missing_city_warns(self):
        warn = self._run(self.win.on_bazi_start, {
            'gender': '男', 'birthday': datetime.datetime(1995, 8, 15, 13, 0),
            'city': '', 'solar_mode': '开启', 'manual_lon': '', 'question': '',
        })
        self.assertTrue(warn.called)
        self.assertIsNone(self.win.current_result)


class TestUIArchive(unittest.TestCase):
    """本地存档：保存 → 程序内恢复 → 继续追问更新 → 存档列表对话框"""

    @classmethod
    def setUpClass(cls):
        cls.app = _app()
        cls.win = MainWindow()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="mystic_ui_archive_")
        self._env = mock.patch.dict(os.environ, {"MYSTICISM_ARCHIVE_DIR": self.tmp.name})
        self._env.start()
        self.win._show_welcome()

    def tearDown(self):
        self.win._show_welcome()
        self._env.stop()
        self.tmp.cleanup()

    def test_save_and_restore_roundtrip(self):
        w = self.win
        w.current_method = "qimen"
        w.current_matter = "面试"
        w.current_location = "北京"
        w.on_pan_finished(pai_pan(datetime.datetime(2024, 6, 21, 10, 0), "面试", "北京"))
        w.chat_history = [
            {"role": "assistant", "content": "## 综合评分\n**80 分**\n\n- 用神旺相"},
            {"role": "user", "content": "那应期呢？"},
            {"role": "assistant", "content": "约在 **申日** 前后。"},
        ]
        for m in w.chat_history:
            w.chat_panel.append_message(m["role"], m["content"])
        w.on_save_archive()
        path = w.current_archive_path
        self.assertTrue(path and os.path.exists(path))
        self.assertTrue(os.path.basename(path).startswith("奇门遁甲_"))
        self.assertEqual(w.save_btn.text(), "💾 更新存档")
        self.assertIn("存档已保存", w.status_bar.currentMessage())

        w2 = MainWindow()
        self.assertTrue(w2.load_archive(path))
        self.assertEqual(w2.current_method, "qimen")
        self.assertEqual(w2.current_matter, "面试")
        self.assertEqual(w2.current_location, "北京")
        self.assertEqual(w2.chat_history, w.chat_history)
        self.assertEqual(type(w2.result_view).__name__, "QimenView")
        self.assertEqual(w2.chat_panel.chat_layout.count(), 3)
        self.assertFalse(w2.save_btn.isHidden())
        self.assertEqual(w2.save_btn.text(), "💾 更新存档")
        self.assertIn("已打开存档", w2.status_bar.currentMessage())
        w2._show_welcome()

    def test_chart_only_save_and_update_overwrites(self):
        w = self.win
        w.current_method = "meihua"
        w.current_matter = "考试"
        w.current_location = ""
        res = build_full_gua(8, 6, 2)
        res.update({"question": "考试", "background": ""})
        w.on_pan_finished(res)
        w.on_save_archive()
        p = w.current_archive_path
        self.assertEqual(read_archive(p)["chat"], [])
        with open(p, encoding="utf-8") as f:
            self.assertIn("尚未进行 AI 分析", f.read())

        # 分析/追问后再保存：覆盖同一文件而不是新建
        w.chat_history = [{"role": "assistant", "content": "**分析内容**"}]
        w.on_save_archive()
        self.assertEqual(w.current_archive_path, p)
        self.assertEqual(len(list_archives(self.tmp.name)), 1)
        self.assertEqual(len(read_archive(p)["chat"]), 1)
        with open(p, encoding="utf-8") as f:
            self.assertNotIn("尚未进行 AI 分析", f.read())

    def test_archive_dialog_lists_and_selects(self):
        w = self.win
        w.current_method = "liuren"
        w.current_matter = ""
        w.current_location = ""
        w.on_pan_finished(qike_by_numbers(4, 12, 9))
        w.on_save_archive()
        path = w.current_archive_path

        dlg = ArchiveDialog(None, directory=self.tmp.name)
        self.assertTrue(dlg.has_items)
        self.assertEqual(dlg.list.count(), 1)
        text = dlg.list.item(0).text()
        self.assertIn("小六壬", text)
        self.assertIn("未分析", text)
        dlg._open_selected_in_app()
        self.assertEqual(dlg.selected_path, path)

        dlg2 = ArchiveDialog(None, directory=os.path.join(self.tmp.name, "空目录"))
        self.assertFalse(dlg2.has_items)
        self.assertFalse(dlg2.open_btn.isEnabled())
        self.assertFalse(dlg2.browser_btn.isEnabled())

    def test_load_invalid_archive_warns(self):
        bad = os.path.join(self.tmp.name, "bad.html")
        with open(bad, "w", encoding="utf-8") as f:
            f.write("<html><body>不是存档</body></html>")
        with mock.patch.object(QMessageBox, "warning", return_value=None) as warn:
            self.assertFalse(self.win.load_archive(bad))
        self.assertTrue(warn.called)

    def test_load_unknown_method_warns(self):
        data = build_archive("unknown", {"a": 1}, [], question="x")
        p = save_archive(data, directory=self.tmp.name)
        with mock.patch.object(QMessageBox, "warning", return_value=None) as warn:
            self.assertFalse(self.win.load_archive(p))
        self.assertTrue(warn.called)


if __name__ == "__main__":
    unittest.main(verbosity=2)
