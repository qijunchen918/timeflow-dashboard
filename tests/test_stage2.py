import re
import subprocess
import unittest

import test_stage1


class DemoRouteTests(unittest.TestCase):
    def test_demo_query_returns_complete_dashboard(self):
        handler_test = test_stage1.HTTPTests()
        handler_test.setUp()
        for query in ("demo=1", "demo=true"):
            with self.subTest(query=query):
                status, content_type, body = handler_test.request("GET", "/?" + query)
                self.assertEqual(status, 200)
                self.assertIn("text/html", content_type)
                self.assertEqual(body, test_stage1.dashboard.PAGE.read_bytes())
                self.assertTrue(body.startswith(b"<!doctype html>"))
                self.assertTrue(body.rstrip().endswith(b"</html>"))


class DashboardScriptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        html = test_stage1.dashboard.PAGE.read_text(encoding="utf-8")
        cls.script, = re.findall(r"<script>(.*?)</script>", html, re.DOTALL)
        cls.core = cls.script.split("const state = byId('state');", 1)[0]
        cls.html = html

    def run_node(self, source, *args):
        result = subprocess.run(
            ["node", *args, "-"], input=source, encoding="utf-8",
            capture_output=True, timeout=15, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def assert_js(self, assertions):
        preamble = """
const assert = require('node:assert/strict');
const location = {search:'?demo=1'};
"""
        self.run_node(preamble + self.core + "\n" + assertions)

    def test_javascript_syntax(self):
        self.run_node(self.script, "--check")

    def test_recovery_clips_daytime_and_counts_twenty_minutes(self):
        self.assert_js("""
const start = Date.UTC(2026,0,1)/1000 - 8*hour;
const at = (h,m=0) => start+h*hour+m*60;
const rows = [
  [at(-1),at(8)],
  [at(8,19),at(9)],           // 19 minutes: ignored
  [at(9,20),at(10)],          // exactly 20 minutes: counted
  [at(10,20),at(15)]          // after now: clipped
];
assert.deepEqual(recoveryGaps(rows,start,1,at(10,19)), {
  seconds:1200, count:1, activeDays:1, longest:[at(9),at(9,20)]
});
assert.deepEqual(recoveryGaps(rows,start,1,at(10,20)), {
  seconds:2400, count:2, activeDays:1, longest:[at(9),at(9,20)]
});
assert.deepEqual(recoveryGaps([],start,2,at(30)), {
  seconds:16*hour, count:1, activeDays:1, longest:[at(7),at(23)]
});
const acrossMidnight = [[at(22),at(32)]];
assert.deepEqual(recoveryGaps(acrossMidnight,start,2,at(33)), {
  seconds:16*hour, count:2, activeDays:2, longest:[at(7),at(22)]
});
dataset = {groups:{desktop:[[at(7),at(9),'VS Code'],[at(10),at(11),'loginwindow']], afk:[], web:[]}};
devices = [{id:'desktop',kind:'desktop'}];
desktop = devices[0];
preferences.enabled = true;
const view = collectView(start,at(11));
assert.equal(sum(view.combined),2*hour);
assert.equal(sum(view.original),3*hour);
assert.equal(recoveryGaps(view.original,start,1,at(11)).seconds,hour);
""")

    def test_demo_structure_and_metrics(self):
        self.assert_js("""
dataset = generateDemo();
assert.deepEqual(dataset,generateDemo());
devices = dataset.meta.devices;
desktop = devices[0];
assert.deepEqual(devices.map(({label}) => label),['Desktop','Pixel 9']);
assert.deepEqual(Object.keys(dataset.groups).sort(),['afk','desktop','pixel_9','web']);
const now = Date.parse(dataset.now)/1000;
const last = dateStart(dateOf(now));
for (const rows of Object.values(dataset.groups)) {
  assert.ok(rows.length > 30);
  rows.forEach(([a,b,name],i) => {
    assert.ok(a < b && b <= now && typeof name === 'string');
    if (i) assert.ok(rows[i-1][1] <= a);
  });
}
const totals = new Set();
for (let i = 0; i < 30; i++) {
  const start = last-i*day;
  const view = collectView(start,start+day);
  const attention = attentionMetrics(view.raw);
  const recovery = recoveryGaps(view.original,start,1,now);
  assert.ok(sum(view.original) > 3*hour);
  assert.ok(view.web.length && attention.longest && attention.pickups.length);
  assert.ok(attention.brief && attention.interruptions.length && attention.interruptApps.length);
  const lunchtime = intersect([[start+12.5*hour,start+13.4*hour]],view.original);
  assert.equal(sum(lunchtime),0);
  assert.ok(recovery.count >= 2 && recovery.longest[1]-recovery.longest[0] >= 1200);
  totals.add(sum(view.original));
}
assert.ok(totals.size >= 25);
""")

    def test_diagnosis_uses_current_metrics_and_redacts_unknown_labels(self):
        self.assert_js(r"""
dataset = generateDemo();
devices = dataset.meta.devices;
desktop = devices[0];
const now = Date.parse(dataset.now)/1000;
const endDate = dateOf(now);
const start = dateStart(endDate)-6*day;
const view = collectView(start,dateStart(endDate)+day);
view.attention = attentionMetrics(view.raw);
view.recovery = recoveryGaps(view.original,start,7,now);
const summary = reportSummary(view,7,dateOf(start),endDate);
summary.topSites.push(['office.internal.example',60]);
summary.topApps.push({name:'Private Workstation',seconds:120});
const markdown = buildDiagnosisMarkdown(summary);
for (const phrase of [
  '不评判','不说教','多窗口 AI','编码中的高频切换','微信','视频网站','一刀切',
  '只给出 **1 个下周最容易落地的最小微调动作**','Week',endDate,
  '跨设备去重总时长','各设备用时','Top 应用','Top 网站','摸手机总次数','<1 分钟短看占比',
  '用电脑时被手机打断次数','Top 5 打断 App','最长连续专注','白天零屏幕恢复空档',
  '07:00–23:00','≥20 分钟','7/7 天有恢复空档','网站 #','应用 #','示例数据'
]) assert.ok(markdown.includes(phrase),phrase);
assert.ok(!/Pixel 9|Desktop|office\.internal\.example|Private Workstation/.test(markdown));
""")

    def test_report_canvas_and_privacy_toggle(self):
        self.assertIn('id="report-canvas" width="1080" height="1440"', self.html)
        self.assert_js("""
const labels = [];
const context = {
  fillRect(){}, beginPath(){}, roundRect(){}, fill(){},
  measureText(text){ return {width:text.length*15}; },
  fillText(text){ labels.push(text); }
};
const canvas = {getContext:() => context};
const summary = {
  title:'本周时间流战报', range:'2026-09-24 至 2026-09-30', total:'30 小时',
  focus:'90 分', pickups:'19 次', interruptions:'8 次',
  recovery:['日均 75 分','共 18 段 · 7/7 天有恢复空档'],
  topApps:['VS Code','Notes','Figma','Terminal'].map(name => ({name,ratio:.2}))
};
drawReport(canvas,summary,false);
assert.ok(labels.includes('VS Code') && labels.includes('Figma'));
assert.ok(!labels.includes('Terminal'));
labels.length = 0;
drawReport(canvas,summary,true);
assert.deepEqual(labels.filter(text => text.startsWith('App #')),['App #1','App #2','App #3']);
assert.ok(!labels.includes('VS Code'));
assert.ok(labels.includes('TimeFlow Dashboard · 100% Local'));
""")
