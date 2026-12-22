"""Local regression tests with no network and no key."""
from contextlib import nullcontext, redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock

import run
import score


class WriterTest(unittest.TestCase):
    def test_prompt_and_existing_output(self):
        with tempfile.TemporaryDirectory() as td, redirect_stdout(StringIO()):
            target = Path(td)/"example"
            system, user = run.prepare(target)
            self.assertIn("窗口戏 · v5.4", system)
            self.assertIn("全屏剧场 · v6.1", system)
            self.assertIn("旧约结清之后", user)
            self.assertIn("兔耳发箍都还戴在头上", user)
            self.assertNotIn("P4_dlg", system + user)
            self.assertNotIn("我新住处门后", system + user)
            with self.assertRaises(FileExistsError):
                run.prepare(target)

    def test_one_send_per_slot_even_on_failure(self):
        with tempfile.TemporaryDirectory() as td, redirect_stdout(StringIO()):
            out = Path(td)
            run.save(out/"request.json", "{}")
            factory = MagicMock()
            client = factory.return_value.with_options.return_value.__enter__.return_value
            client.base_url = run.writer.DEFAULT_BASE_URL
            model = SimpleNamespace(model_dump=lambda: {"status": "completed", "usage": {"cost": 0}})
            events = [SimpleNamespace(type="response.output_text.delta", delta="A 正文"),
                      SimpleNamespace(type="response.completed", response=model)]
            create = client.responses.create
            create.side_effect = [nullcontext(events), TimeoutError()]
            self.assertTrue(run.draw(out, "A", ("system", "user"), factory))
            self.assertFalse(run.draw(out, "B", ("system", "user"), factory))
            with self.assertRaises(FileExistsError):
                run.draw(out, "B", ("system", "user"), factory)
            self.assertEqual(create.call_count, 2)
            self.assertEqual(create.call_args_list[0], create.call_args_list[1])
            factory.return_value.with_options.assert_called_with(max_retries=0)
            self.assertEqual(run.read(out/"A/raw.txt"), "A 正文")

    def setUp(self):
        self.cfg, _ = run.chapter()
        _, self.second, self.third = [f["key"] for f in self.cfg["frames"]]
        self.text = "\n".join([
            self.cfg["sleep"], "埃莉诺　开窗。", self.cfg["caption"], "**CG后**", "旁白　她抬手。",
            "**选1**　进来。", "埃莉诺　好。", "**选2**　等等。", "旁白　她摘下兔耳。",
            "**合流**", "**切图**　" + self.second, "旁白　她转身。",
            "**切图**　" + self.third, "埃莉诺　好了。"])

    def test_no_branch_leakage(self):
        text, scene = score.normalize(self.text, self.cfg)
        views = score.views(text, self.cfg)
        self.assertIn("店主　进来。", views["pathA"])
        self.assertNotIn("她摘下兔耳。", views["pathA"])
        self.assertNotIn("进来。", views["pathB"])
        self.assertIn("她摘下兔耳。", views["pathB"])
        self.assertEqual(views["pathB"].count(scene["caption"]), 1)
        self.assertEqual(score.review(scene, self.cfg)["look_again"],
                         ["选2在图二之前疑似摘除配件，核对兔耳是否仍在"])

    def test_reject_loss_or_reordering(self):
        for bad in [self.text.replace(self.third, self.second), self.text.replace("**选2**", "**选1**"),
                    self.text.replace("她转身。", "她转身。\n> 不应被静默丢弃"),
                    self.text.replace(self.cfg["caption"], "错误配文")]:
            with self.assertRaises(ValueError):
                score.normalize(bad, self.cfg)

    def test_threshold_inclusive(self):
        old = {v: {"p4_dlg": .6, "passed_gate": True} for v in score.VIEWS}
        new = {v: {"p4_dlg": .501, "passed_gate": True} for v in score.VIEWS}
        new["pathB"]["p4_dlg"] = .5
        self.assertEqual(score.compare(new, old)["p4_veto"], ["pathB"])

    def test_reduced_prompts_only_differ_by_frame_two(self):
        with tempfile.TemporaryDirectory() as td, redirect_stdout(StringIO()):
            ref = Path(td) / "ref"
            run.prepare(ref)
            cfg1, system1, user1 = run.reduced_inputs(ref, 1)
            cfg2, system2, user2 = run.reduced_inputs(ref, 2)
            self.assertEqual(cfg1["frames"], cfg2["frames"][:1])
            self.assertEqual(user2, user1 + "\n图2　" + cfg2["frames"][1]["description"])
            self.assertEqual(system1, system2.replace("合流首行切到图二。", "")
                             .replace("**切图**　" + self.second + "\n", ""))
            self.assertNotIn("兔尾", user1)
            self.assertNotIn("屈膝", user2)
            run.save(ref/"user.md", "Changed")
            with self.assertRaises(ValueError):
                run.reduced_inputs(ref, 2)

    def test_day58_replaces_only_the_cast_of_the_two_frame_trial(self):
        with tempfile.TemporaryDirectory() as td, redirect_stdout(StringIO()):
            ref, pair = Path(td)/"reference", Path(td)/"two"
            run.prepare(ref)
            old_cfg, old_system, old_user = run.reduced_inputs(ref, 2)
            run.store_request(pair, old_cfg, old_system, old_user)
            cfg, system, user = run.current_cast_inputs(pair)
            self.assertEqual(system, old_system)
            self.assertEqual(cfg["frames"], old_cfg["frames"])
            boundary = "【第四幕 · 旧约结清之后，侍从恋人】"
            cast, other = user.split(boundary)
            self.assertEqual(other, old_user.split(boundary)[1])
            self.assertIn("第 58 晚", cast)
            for stale in ("室友", "配给站", "请侦探", "假叔叔", "好感光谱", "拾荒"):
                self.assertNotIn(stale, cast)
            with self.assertRaises(ValueError):
                run.current_cast_inputs(ref)

    def test_one_two_three_frame_scripts(self):
        for count in (1, 2, 3):
            cfg = dict(self.cfg, frames=self.cfg["frames"][:count])
            script = self.text
            for frame in self.cfg["frames"][count:]:
                script = script.replace("**切图**　" + frame["key"] + "\n", "")
            _, scene = score.normalize(script, cfg)
            checks = score.review(scene, cfg)
            self.assertEqual(checks["counts"]["merge"], 2)
            self.assertEqual("cg2" in checks["counts"], count > 1)
            self.assertEqual("cg3" in checks["counts"], count == 3)
            if count < 3:
                with self.assertRaises(ValueError):
                    score.normalize(self.text, cfg)

    def test_wrap_only_the_game_copy(self):
        speech = "一" * 20 + "，" + "二" * 12 + "。"
        source = self.text.replace("旁白　她转身。", "旁白　" + speech)
        wrapped, changes = score.game_lines(source)
        self.assertEqual(changes[0]["parts"], [21, 13])
        self.assertIn(speech, score.views(source, self.cfg)["theatre"])
        _, scene = score.normalize(wrapped, self.cfg)
        self.assertEqual("".join(l[3:] for l in scene["post_merge"][1:3]), speech)
        with self.assertRaises(ValueError):
            score.game_lines("旁白　" + "三"*33)

    def test_decoupled_two_track_prompts_and_cut_injector(self):
        import run_decoupled
        import insert_cg_cuts

        for name, track in [("maid_night_encore_decoupled", "continuous_mode_d"),
                            ("maid_night_costume_decoupled", "showcase_mode_c")]:
            cfg = run_decoupled.json.loads(run_decoupled.read(run_decoupled.HERE / "chapters" / (name + ".json")))
            self.assertEqual(cfg["multi_cg_track"], track)
            with tempfile.TemporaryDirectory() as td, redirect_stdout(StringIO()):
                sys_w, usr_w = run_decoupled.prepare_stage(Path(td), cfg, "window")
                sys_t, usr_t = run_decoupled.prepare_stage(Path(td), cfg, "theatre")
                # Window & theatre prompts must stay strictly decoupled (no mixed rules, no **切图** in writer)
                self.assertIn("游戏窗口对白主笔指南", sys_w)
                self.assertNotIn("全屏 CG 剧场主笔指南", sys_w)
                self.assertIn("全屏 CG 剧场主笔指南", sys_t)
                self.assertNotIn("窗口戏 · v5.4", sys_t)
                self.assertNotIn("好感光谱", usr_t)
                self.assertNotIn("er_event_", usr_t)

        sample = "**CG后**\n埃莉诺　测试。\n**合流**\n旁白　吻上去。\n旁白　你把她翻身按进软床里。"
        injected = insert_cg_cuts.apply_cuts(
            sample,
            after_rules=[("**合流**", "er_event_maid_encore_cg_2")],
            before_rules=[("翻身按进软床里", "er_event_maid_encore_cg_3")],
        )
        self.assertIn("**合流**\n\n**切图**　er_event_maid_encore_cg_2", injected)
        self.assertIn("**切图**　er_event_maid_encore_cg_3\n\n旁白　你把她翻身按进软床里。", injected)
        with self.assertRaises(ValueError):
            insert_cg_cuts.apply_cuts(
                "**CG后**\n埃莉诺　测试。\n**选1**　转过去。\n埃莉诺　好吧。\n**合流**\n旁白　继续。",
                after_rules=[("好吧。", "er_event_maid_costume_cg_3")],
                before_rules=[],
            )


if __name__ == "__main__":
    unittest.main()
