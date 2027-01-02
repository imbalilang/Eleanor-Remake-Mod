using System;
using UnityEngine;

namespace EleanorRomance
{
    /// <summary>
    /// F9 debug-panel tools.  These are test shortcuts only; they change story
    /// state directly and do not represent a normal playthrough.
    /// </summary>
    public static class DebugTools
    {
        private static float resetArmedUntil = -1f;

        public static void Register()
        {
            Add("重置埃莉诺剧情线 / Reset Eleanor story", ResetStory, tall: true);
            Add("测试：准备资源（+10000 信用点，全声望满）", PrepareResources, tall: true);
            Add("测试：打印当前剧情状态", PrintState);
            Add("测试：打印原版世界观联动状态", PrintWorldContext);
            Add("测试：世界观联动·街坊递信", TestWorldTipoff);
            Add("测试：重置并跳到第 1 章", ResetAndChapter1, tall: true);
            Add("测试：立刻进入下一章", QueueNextChapter, tall: true);

            Add("测试：第 4 章 假叔叔", TestUncle);
            Add("测试：第 5 章 警告", TestWarning);
            Add("测试：第 5 章 救援", TestRescue);
            Add("测试：第 7 章 拾荒", TestScavenger);
            Add("测试：第 10 章 莉迪亚", TestLydia);
            Add("测试：后宫线入口（手镯）", TestD01, tall: true);
            Add("测试：后宫线 v2 第一幕（怀表）", () => TestDualScene(1), true);
            Add("测试：后宫线 v2 血袋", () => TestDualScene(2), true);
            Add("测试：后宫线 v2 矿石交易", () => TestDualScene(3), true);
            Add("测试：后宫线 v2 问路", () => TestDualScene(4), true);
            Add("测试：后宫线 v2 傍晚", () => TestDualScene(5), true);
            Add("测试：后宫线 v2 保护（关门前）", () => TestDualScene(6), true);
            Add("测试：后宫线 v2 扫玻璃", () => TestDualScene(7), true);
            Add("测试：后宫线 v2 搬货", () => TestDualScene(8), true);
            Add("测试：后宫线 v2 开价", () => TestDualScene(9), true);
            Add("测试：后宫线 v2 黑幕（开门）", () => TestDualScene(10), true);
            Add("测试：后宫线 v2 停下", () => TestDualScene(11), true);
            Add("测试：后宫线 v2 祝福", () => TestDualScene(12), true);
            Add("测试：后宫线 v2 三人确认 / E4（点头）", () => TestDualScene(13), true);
            Add("测试：多人演出 POC / Multi presentation", TestPresentation, true);
            Add("测试：第 12 章 调查款（正常）", TestSavingsNormal);
            Add("测试：第 12 章 调查款（逾期补款）", TestSavingsLate);
            Add("测试：第 13 章 数据盘", TestDrive);
            Add("测试：第 14 章 威胁", TestThreat);
            Add("测试：第 15 章 方向选择", TestDecision);
            Add("测试：第 16 章 准备（研究保留）", TestPreparationB);
            Add("测试：第 17 章 团聚（研究归还）", TestReunionA);
            Add("测试：第 17 章 团聚（研究保留）", TestReunionB);
            Add("测试：第 20 章 表白", TestConfession);
            Add("测试：第 21 章 合作买家", TestCooperation);
            Add("测试：第 24 章 恋爱收束", TestConclusionRomance);
            Add("测试：第 24 章 朋友收束", TestConclusionFriends);
            Add("测试：恋爱线 第一幕A（日用品）", () => TestLoveVisit(1), true);
            Add("测试：恋爱线 第一幕B（营养果）", () => TestLoveVisit(2), true);
            Add("测试：恋爱线 第一幕C（关门前）", () => TestLoveVisit(3), true);
            Add("测试：恋爱线 第二幕A（停水）", () => TestLoveVisit(4), true);
            Add("测试：恋爱线 第二幕B（价签）", () => TestLoveVisit(5), true);
            Add("测试：恋爱线 第二幕C（家常衣服）", () => TestLoveVisit(6), true);
            Add("测试：恋爱线 第三幕A（旧友）", () => TestLoveVisit(7), true);
            Add("测试：恋爱线 第三幕B（求婚）", () => TestLoveVisit(8), true);
            Add("测试：恋爱线 第三幕C（名单）", () => TestLoveVisit(9), true);
            Add("测试：恋爱线 第三幕D（婚礼）", () => TestLoveVisit(10), true);
            Add("测试：打印恋爱线状态 / Print love state", PrintLoveState);
            Add("测试：重置恋爱线 / Reset love", ResetLove, true);
            Add("测试：革命军线第 1 段", () => TestRevolutionChapter(RevolutionV2Story.ChR01));
            Add("测试：革命军线 药先拿", () => TestRevolutionChapter(RevolutionV2Story.ChR02), true);
            Add("测试：革命军线 短了一行", () => TestRevolutionChapter(RevolutionV2Story.ChR03), true);
            Add("测试：革命军线 空着手", () => TestRevolutionChapter(RevolutionV2Story.ChR04), true);
            Add("测试：革命军线 第七行", () => TestRevolutionChapter(RevolutionV2Story.ChR05), true);
            Add("测试：革命军线 门还没开", () => TestRevolutionChapter(RevolutionV2Story.ChR06), true);
            Add("测试：革命军线 不用等", () => TestRevolutionChapter(RevolutionV2Story.ChR07), true);
            Add("测试：革命军线 折价", () => TestRevolutionChapter(RevolutionV2Story.ChR08), true);
            Add("测试：革命军线 带话", () => TestRevolutionChapter(RevolutionV2Story.ChR09), true);
            Add("测试：革命军线 快到了", () => TestRevolutionChapter(RevolutionV2Story.ChR10), true);
            Add("测试：革命军线 门外", () => TestRevolutionChapter(RevolutionV2Story.ChR11), true);
            Add("测试：后日谈", TestEpilogue);
            Add("测试：旧档档案员", TestOldSavePrompt);
            Add("测试：通关后重置档案员", TestRouteResetPrompt, true);
            Add("测试：好感 +5", AddAffection);
            Add("标记完整恋爱线（测试）", MarkRomanceComplete);
            RegisterMaidTests();
            RegisterCgChapterTests();
            Add("测试：打印后宫状态 / Print harem state", PrintDualState);
            Add("测试：重置后宫 / Reset harem", () =>
            {
                DualState.Reset();
                StoryDirector.Notify("后宫状态已重置。");
            }, true);
        }

        private static void TestLoveVisit(int visit)
        {
            SetupCommon();
            RomanceState.MotherState = 1;
            RomanceState.Route = 2;
            RomanceState.Chapter = 21;
            RomanceState.NextVisitDay = 0;
            RomanceState.UncleReported = true;
            StoryCoreFacts.Confess(1);
            LoveState.Reset();
            bool queued = LoveDirector.ForceQueue(visit);
            StoryDirector.Notify(queued
                ? "已排队恋爱线场景 " + visit
                : "恋爱线场景 " + visit + " 排队失败。");
        }

        private static void PrintLoveState()
        {
            StoryDirector.Notify("Love started=" + LoveState.Started
                + " active=" + LoveState.Active
                + " a1=" + LoveState.T1Done + "/" + LoveState.T2Done + "/" + LoveState.ClosingDone
                + " act1=" + LoveState.Act1Done
                + " a2=" + LoveState.A2T1Done + "/" + LoveState.A2T2Done + "/" + LoveState.A2T3Done
                + " act2=" + LoveState.Act2Done
                + " a3=" + LoveState.A3T1Done + "/" + LoveState.A3T2Done + "/" + LoveState.A3T3Done
                + " wedding=" + LoveState.WeddingDone
                + " act3=" + LoveState.Act3Done
                + " next=" + LoveState.NextVisitDay);
        }

        private static void ResetLove()
        {
            LoveState.Reset();
            StoryDirector.Notify("恋爱线状态已重置。");
        }

        private static void PrintDualState()
        {
            StoryDirector.Notify("Dual entry=" + DualState.Entry
                + " rel=" + DualState.Relation
                + " plaque=" + DualState.PlaqueReceived + "/" + DualBusiness.PlaquePlaced()
                + " core=" + DualState.CoreCommitted
                + " pending=" + DualState.PendingScene);
        }

        private static void Add(string label, Action action, bool tall = false)
        {
            ModHelper.AddDebugFunction(
                ModConstants.ModId,
                ModHelper.DEBUG_CATEGORY_COMMAND,
                label,
                action,
                tall);
        }

        public static void Unregister()
        {
            try
            {
                ModHelper.RemoveDebugFunctions(ModConstants.ModId);
            }
            catch (Exception ex)
            {
                ModEntry.LogError("Failed to remove debug functions: " + ex);
            }
        }

        private static void ResetStory()
        {
            if (Time.realtimeSinceStartup < resetArmedUntil)
            {
                resetArmedUntil = -1f;
                RomanceState.ManualResetOldSave();
            }
            else
            {
                resetArmedUntil = Time.realtimeSinceStartup + 10f;
                StoryDirector.Notify(L.Get("er_notice_reset_arm"));
            }
        }

        private static void PrepareResources()
        {
            try
            {
                DebugPanel.Add10000Credits();
                DebugPanel.SetRepToMax();
                StoryDirector.Notify("测试资源：+10000 信用点，全部声望拉满。");
            }
            catch (Exception ex)
            {
                StoryDirector.LogError("PrepareResources failed: " + ex);
            }
        }

        private static void PrintState()
        {
            StoryDirector.Notify("Ch=" + RomanceState.Chapter
                + " Pending=" + RomanceState.PendingChapter
                + " Route=" + RomanceState.Route
                + " Mother=" + RomanceState.MotherState
                + " Drive=" + RomanceState.DriveState
                + " Romance=" + RomanceState.Romance
                + " Savings=" + RomanceState.Savings
                + " ScavAssist=" + RomanceState.ScavAssist
                + " PerfumeGiven=" + RomanceState.PerfumeGiven
                + " UncleReported=" + RomanceState.UncleReported
                + " Arrested=" + RomanceState.Arrested
                + " Rescued=" + RomanceState.Rescued);
        }

        private static void PrintWorldContext()
        {
            StoryDirector.Notify(WorldContext.Summary());
        }

        private static void TestWorldTipoff()
        {
            StoreClientManager manager = PlayerStore.Instance?.storeClientManager;
            if (manager == null) return;
            StoreClient tipoff = EleanorStory.CreatePreThreatTipoffClient();
            if (tipoff == null) return;
            ModHelper.SetClientSource(tipoff, ModConstants.ModId);
            manager.AddNextClient(tipoff);
            StoryDirector.Notify("已排队：下层熟客街坊递信。");
        }

        private static void ResetAndChapter1()
        {
            SetupCommon();
            QueueTestChapter(1);
        }

        private static void TestUncle()
        {
            SetupCommon();
            QueueTestChapter(4);
        }

        private static void TestWarning()
        {
            SetupCommon();
            RomanceState.UncleAccepted = true;
            RomanceState.UncleInspected = true;
            RomanceState.CrateKept = true;
            QueueTestChapter(5);
        }

        private static void TestRescue()
        {
            SetupCommon();
            RomanceState.UncleAccepted = true;
            RomanceState.UncleInspected = true;
            RomanceState.TrapSprung = true;
            VanillaEleanorBridge.RecordArrest(6);
            PlayerStore.Instance.storeClientData.eleanorArrestDay = StoreStation.Instance.dayCounter - 2;
            RomanceState.LastQueuedDay = -1;
            PlayerStore.Instance.storeClientManager.clientStack.RemoveAll(VanillaEleanorBridge.IsOurClient);
            PlayerStore.Instance.storeClientManager.CheckStoryLineEleanor();
        }

        private static void TestScavenger()
        {
            SetupCommon();
            QueueTestChapter(7);
        }

        private static void TestLydia()
        {
            SetupCommon();
            QueueTestChapter(10);
        }

        private static void TestD01()
        {
            SetupCommon();
            DualState.Reset();
            RomanceState.DPreludeState = 4;
            RomanceState.DPreludeStep = 0;
            RomanceState.DPreludeOriginalPrice = 140;
            RomanceState.MotherState = 1;
            RomanceState.MotherVisited = true;
            RomanceState.Route = 1;
            if (!DualDirector.ForceQueue("entry"))
                StoryDirector.Notify("后宫线第一幕排队失败。");
        }

        private static void SetupDAct2Test()
        {
            SetupCommon();
            DualState.Reset();
            RomanceState.DPreludeState = 4;
            RomanceState.DPreludeStep = 0;
            RomanceState.DPreludeOriginalPrice = 140;
            RomanceState.MotherState = 1;
            RomanceState.MotherVisited = true;
            RomanceState.Route = 1;
            DualState.Accept();
            DualState.Flag("d.act1", true);
        }

        private static void MarkDvDone(int through)
        {
            for (int i = 1; i <= through; i++)
                DualState.Flag("scene.dv" + i.ToString("00"), true);
        }

        private static void TestDualScene(int scene)
        {
            SetupDAct2Test();
            MarkDvDone(scene - 1);
            if (scene >= 10) DualState.Relation = 1;
            string id = "dv" + scene.ToString("00");
            if (!DualDirector.ForceQueue(id))
                StoryDirector.Notify("后宫线 v2 场景 " + id + " 排队失败。");
        }

        private static void TestPresentation()
        {
            SetupCommon();
            if (PlayerStore.Instance == null || PlayerStore.Instance.storeClientManager == null)
            {
                StoryDirector.Notify("当前不在可测试的经营场景。");
                return;
            }
            QueueTestClient(CreatePresentationPocClient);
        }

        private static StoreClient CreatePresentationPocClient()
        {
            StoreClient client = EleanorStory.NewNpcClient(
                "presentation_poc", "黑市掮客", "maleBM5", EleanorStory.FactionKind.BlackMarket);
            Dialogue root = StoryEngine.Text(client.displayName, "……");
            Dialogue backup = StoryEngine.Text("SEC", "……");
            Dialogue end = StoryEngine.Text(L.Get("er_name_narrator"), "……");
            root.SetStartAction(() =>
                StoryPresentation.ShowBackups("maleBM5", "maleLower1", "immediate", "掮客", "打手"));
            root.SetNextDialogue(backup);
            backup.SetNextDialogue(end);
            end.SetEndAction(StoryPresentation.Clear);
            client.mainDialogue = root;
            client.OnDismiss += StoryPresentation.Clear;
            client.CompleteClientCreation();
            return client;
        }

        private static void TestSavingsNormal()
        {
            SetupCommon();
            RomanceState.Savings = 800;
            RomanceState.SavingsAutoFilled = false;
            QueueTestChapter(12);
        }

        private static void TestSavingsLate()
        {
            SetupCommon();
            RomanceState.Savings = 0;
            RomanceState.SavingsAutoFilled = true;
            QueueTestChapter(12);
        }

        private static void TestDrive()
        {
            SetupCommon();
            QueueTestChapter(13);
        }

        private static void TestThreat()
        {
            SetupCommon();
            RomanceState.DriveState = 1;
            RomanceState.UncleReported = true;
            QueueTestChapter(14);
        }

        private static void TestDecision()
        {
            SetupCommon();
            RomanceState.DriveState = 1;
            RomanceState.UncleReported = true;
            RomanceState.ThreatRecorded = true;
            RomanceState.Savings = 800;
            QueueTestChapter(15);
        }

        private static void TestPreparationB()
        {
            SetupMaidFixture(false);
            RomanceState.Route = 2;
            RomanceState.DriveState = 1;
            RomanceState.UncleReported = true;
            RomanceState.ThreatRecorded = true;
            RomanceState.Savings = 800;
            QueueTestChapter(16);
        }

        private static void TestReunionA()
        {
            SetupMaidFixture(false);
            RomanceState.Route = 1;
            RomanceState.DriveState = 1;
            QueueTestChapter(17);
        }

        private static void TestReunionB()
        {
            SetupMaidFixture(false);
            RomanceState.Route = 2;
            RomanceState.DriveState = 1;
            RomanceState.ProtectionReady = true;
            QueueTestChapter(17);
        }

        private static void TestConfession()
        {
            SetupCommon();
            RomanceState.Route = 1;
            RomanceState.MotherState = 1;
            RomanceState.Romance = 0;
            RomanceState.FairDeals = 3;
            RomanceState.UncleReported = true;
            RomanceState.Savings = 800;
            QueueTestChapter(20);
        }

        private static void TestCooperation()
        {
            SetupCommon();
            RomanceState.Route = 1;
            RomanceState.MotherState = 1;
            RomanceState.Romance = 1;
            QueueTestChapter(21);
        }

        private static void TestConclusionRomance()
        {
            SetupCommon();
            RomanceState.Route = 1;
            RomanceState.MotherState = 1;
            RomanceState.Romance = 1;
            QueueTestChapter(24);
        }

        private static void TestConclusionFriends()
        {
            SetupCommon();
            RomanceState.Route = 1;
            RomanceState.MotherState = 1;
            RomanceState.Romance = 3;
            QueueTestChapter(24);
        }

        private static void TestRevolutionChapter(int chapter)
        {
            SetupCommon();
            RomanceState.Route = 3;
            RomanceState.MotherState = 2;
            RomanceState.DriveState = 5;
            RomanceState.RevVersion = 2;
            if (chapter > RevolutionV2Story.ChR01) RevolutionV2State.Progress = chapter - 1;
            QueueTestChapter(chapter);
        }

        private static void TestEpilogue()
        {
            SetupCommon();
            RomanceState.Route = 1;
            RomanceState.MotherState = 1;
            RomanceState.Romance = 1;
            RomanceState.Chapter = RomanceState.ChapterComplete;
            RomanceState.EpilogueDone = true;
            RomanceState.EpilogueIndex = 0;
            RomanceState.LastEpilogueDay = StoreStation.Instance.dayCounter;
            QueueTestEpilogue();
        }

        private static void TestOldSavePrompt()
        {
            try
            {
                RomanceState.OldBlocked = true;
                RomanceState.OldPromptDone = false;
                StoreClient client = EleanorStory.CreateOldSavePromptClient();
                if (client != null)
                {
                    ModHelper.SetClientSource(client, ModConstants.ModId);
                    PlayerStore.Instance.storeClientManager.AddNextClient(client);
                    StoryDirector.Notify("已排队旧档档案员。");
                }
            }
            catch (Exception ex)
            {
                StoryDirector.LogError("TestOldSavePrompt failed: " + ex);
            }
        }

        private static void TestRouteResetPrompt()
        {
            try
            {
                RomanceState.RouteResetSuppressed = false;
                RomanceState.RouteResetNextOfferDay = -1;
                StoreClient client = EleanorStory.CreateRouteResetPromptClient();
                if (client != null)
                {
                    ModHelper.SetClientSource(client, ModConstants.ModId);
                    PlayerStore.Instance.storeClientManager.AddNextClient(client);
                    StoryDirector.Notify("已排队通关后重置档案员。");
                }
            }
            catch (Exception ex)
            {
                StoryDirector.LogError("TestRouteResetPrompt failed: " + ex);
            }
        }

        private static void QueueNextChapter()
        {
            if (!RomanceState.StoryActive)
            {
                StoryDirector.Notify(L.Get("er_notice_story_inactive"));
                return;
            }

            if (VanillaEleanorBridge.RescuePending)
            {
                PlayerStore.Instance.storeClientManager.CheckStoryLineEleanor();
                return;
            }
            int maidEvent=MaidStory.EventForDay(MaidState.Today);
            if(maidEvent>0){QueueMaidEvent(maidEvent);return;}

            int chapter = RomanceState.Chapter == 0 ? 1 : RomanceState.Chapter;
            if (chapter >= RomanceState.ChapterComplete)
            {
                if (RomanceState.Route == 3)
                {
                    StoryDirector.Notify("该路线没有后日谈。");
                    return;
                }
                QueueTestEpilogue();
                return;
            }

            QueueTestChapter(chapter);
        }

        private static void QueueTestEpilogue()
        {
            QueueTestClient(() => EleanorStory.CreateEpilogueClient(0));
        }

        private static void QueueTestChapter(int chapter)
        {
            QueueTestClient(() => EleanorStory.CreateClient(chapter), chapter);
        }

        private static void QueueTestClient(Func<StoreClient> factory, int chapter = 0)
        {
            try
            {
                if (PlayerStore.Instance == null || PlayerStore.Instance.storeClientManager == null)
                {
                    StoryDirector.Notify("当前不在可测试的经营场景。");
                    return;
                }

                if (PlayerStore.Instance.currentClientInstance != null)
                {
                    StoryDirector.Notify("请先结束当前客人，再跳转测试章节。");
                    return;
                }

                StoreClientManager manager = PlayerStore.Instance.storeClientManager;
                if (manager.clientStack != null)
                {
                    manager.clientStack.RemoveAll(VanillaEleanorBridge.IsOurClient);
                }

                StoreClient client = factory();
                if (client == null)
                {
                    StoryDirector.Notify("测试章节创建失败。");
                    return;
                }

                int day = StoreStation.Instance.dayCounter;
                if (chapter > 0)
                {
                    RomanceState.Chapter = chapter;
                    RomanceState.PendingChapter = chapter;
                    RomanceState.NextVisitDay = day;
                }
                RomanceState.LastQueuedDay = day;

                ModHelper.SetClientSource(client, ModConstants.ModId);
                manager.AddNextClient(client);
                StoryDirector.Notify(chapter > 0
                    ? "已排队第 " + chapter + " 章测试场景。"
                    : "已排队测试后日谈。");
            }
            catch (Exception ex)
            {
                StoryDirector.LogError("QueueTestClient failed: " + ex);
            }
        }

        private static void SetupCommon()
        {
            RomanceState.ResetForNewGame(false);
            RomanceState.Affection = 10;
            RomanceState.FairDeals = 3;
            RomanceState.Savings = 0;
            RomanceState.MotherState = 0;
            RomanceState.Route = 0;
            RomanceState.Romance = 0;
            RomanceState.DriveState = 0;
            RomanceState.ProtectionReady = false;
            RomanceState.ProtectionChannel = 0;
            RomanceState.ProtectionFailed = false;
            RomanceState.UncleAccepted = false;
            RomanceState.UncleInspected = false;
            RomanceState.UncleReported = false;
            RomanceState.UncleWarned = false;
            RomanceState.CrateKept = false;
            RomanceState.CrateSold = false;
            RomanceState.TrapSprung = false;
            RomanceState.Arrested = false;
            RomanceState.Rescued = false;
            RomanceState.ThreatRecorded = false;
            RomanceState.LydiaVisited = false;
            RomanceState.LydiaFairBracelet = false;
            RomanceState.DPreludeStep = 0;
            RomanceState.DPreludeState = 0;
            RomanceState.DPreludeOriginalPrice = 0;
            RomanceState.DPreludeBuybackMode = 0;
            RomanceState.PreludeBraceletId = 0;
            RomanceState.PreludeBraceletCount = 0;
            RomanceState.PreludeBraceletCountInitialized = true;
        }

        private static void AddAffection()
        {
            if (!RomanceState.StoryActive)
            {
                StoryDirector.Notify(L.Get("er_notice_story_inactive"));
                return;
            }

            RomanceState.AddAffection(5);
            StoryDirector.Notify("Affection: " + RomanceState.Affection);
        }

        private static void MarkRomanceComplete()
        {
            MetaProgress.UnlockTrueEnding();
            StoryDirector.Notify(L.Get("er_notice_true_unlock"));
        }

        private static void RegisterMaidTests()
        {
            Add("测试：侍从入口 / Attendant entry",()=>{SetupCommon();RomanceState.Savings=800;MaidV2State.GapPaid=true;QueueTestChapter(12);},true);
            Add("测试：侍从 v2 还差一截", () => TestMaidChapter(8), true);
            Add("测试：侍从 v2 夹层里的盘", () => TestMaidChapter(13), true);
            Add("测试：侍从 v2 跑腿钱", () => TestMaidChapter(14), true);
            Add("测试：侍从 v2 原话", () => TestMaidChapter(15), true);
            Add("测试：侍从 v2 换了地方", () => TestMaidChapter(16), true);
            Add("测试：侍从 v2 日用品", () => TestMaidChapter(17), true);
            Add("测试：女仆首秀 / Maid debut",()=>{SetupMaidFixture(false);QueueTestChapter(18);},true);
            Add("测试：侍从告白 / Attendant confession",()=>{SetupMaidFixture(false);QueueTestChapter(19);},true);
            Add("测试：侍从 v2 想试一次", () => TestMaidChapter(20), true);
            Add("测试：侍从 v2 唱快了", () => TestMaidChapter(21), true);
            Add("测试：侍从基础结局 / Base conclusion",()=>{SetupMaidFixture(true);QueueTestChapter(22);},true);
            Add("测试：侍从 v2 王尔德的门路", () => TestMaidChapter(23), true);
            Add("测试：侍从 v2 楼上的风声", () => TestMaidChapter(24), true);
            Add("测试：侍从 v2 改裙与围裙", () => TestMaidChapter(29), true);
            Add("测试：侍从 v2 安顿新住处", () => TestMaidChapter(30), true);
            Add("测试：王尔德P1 / Wilde housing",()=>{SetupMaidFixture(false);MaidProjects.OnLoaded();ModHelper.OpenWildNetwork();},true);
            Add("测试：23章后未付P1 / Late housing",()=>
            {SetupMaidFixture(true);StoryDirector.CompleteCore();MaidState.BasicComplete=true;MaidState.ProgressDay=MaidState.Today;MaidProjects.OnLoaded();ModHelper.OpenWildNetwork();},true);
            foreach(int value in new[]{25,26,27,28})
            {
                int chapter=value;
                Add("测试：归来"+chapter+" / Return "+chapter,()=>
                {
                    SetupMaidFixture(true);StoryDirector.CompleteCore();MaidState.BasicComplete=true;
                    MaidState.Progress=chapter-1;MaidState.ProgressDay=MaidState.Today-3;
                    // Explicit debug-only paid fixtures: no actual deduction, not a playthrough.
                    for(int p=1;p<=4;p++)
                    {
                        bool delivered=p==1 || p==2&&chapter>24 || p==3&&chapter>25 || p==4&&chapter>27;
                        MaidState.Flag("p"+p+".paid",true);MaidState.Flag("p"+p+".shown",delivered);
                        MaidState.Text("p"+p+".plan","er_maid_p"+p+"_cash");MaidState.SetInt("p"+p+".day",MaidState.Today-5);
                    }
                    QueueMaidEvent(chapter);
                },true);
            }
            Add("测试：研究保留撤案新闻 / Review news",()=>
            {
                SetupMaidFixture(true);StoryDirector.CompleteCore();MaidWorldEvents.SubmitReceipt();
                MaidState.SetInt("world.due_day",MaidState.Today);MaidWorldEvents.TickNews(StoreStation.Instance?.storeEventManager);
                StoryDirector.Notify("Review state="+MaidWorldEvents.State+" (3=published)");
            },true);
            Add("测试：侍从状态 / Attendant state",()=>StoryDirector.Notify(
                "Maid="+MaidState.Contract+" Entry="+MaidState.EntryKind+" Paid="+MaidState.EntryPaidCash
                +" Love="+MaidState.Confession+" Base="+MaidState.BasicComplete+" Return="+MaidState.Progress
                +" Pending="+MaidState.PendingVisit+" P1="+MaidProjects.Paid(1)+"/"+MaidProjects.ResultShown(1)
                +" Review="+MaidWorldEvents.State+" Due="+MaidState.Int("world.due_day",-1)
                +" Tx="+MaidState.Int("tx.phase")),true);
        }
        private static void SetupMaidFixture(bool lover)
        {
            SetupCommon();MaidV2State.Enter();MaidV2State.Act2Done=true;MaidState.Flag("v2.wilde_intro_done",true);RomanceState.Route=2;RomanceState.MotherState=1;
            RomanceState.ProtectionReady=true;RomanceState.DriveState=4;
            if(lover){MaidState.Confession=1;RomanceState.Romance=1;}
        }
        private static void QueueMaidEvent(int id)
        {
            if(PlayerStore.Instance?.currentClientInstance!=null)
            {StoryDirector.Notify("请先结束当前客人 / Finish the current visitor first.");return;}
            MaidState.PendingVisit=id;MaidState.NextVisitDay=MaidState.Today;
            QueueTestClient(()=>MaidStory.CreateEvent(id));
        }
        private static void TestMaidChapter(int code)
        {
            SetupMaidFixture(false);
            QueueTestChapter(code);
        }
        private static void AddCgChapter(string label, string id)
        {
            Add("测试：CG " + label, () => StoryDirector.Notify(ChapterVisits.DebugPlay(id)), true);
        }
        private static void RegisterCgChapterTests()
        {
            AddCgChapter("恋爱 看书害羞", "love_night_book");
            AddCgChapter("恋爱 壁咚", "love_trade_wall");
            AddCgChapter("恋爱 埃莉诺的初拥", "love_night_supper");
            AddCgChapter("恋爱 公主抱约会", "love_day_promenade");
            AddCgChapter("恋爱 一起醒来", "love_night_stay");
            AddCgChapter("恋爱 红心Kiss", "love_trade_kiss");
            AddCgChapter("恋爱 共浴", "love_night_bathhouse");
            AddCgChapter("侍从 第一场演出", "maid_stage_soundcheck");
            AddCgChapter("侍从 侍从店长", "maid_trade_shopkeeper");
            AddCgChapter("侍从 主从Play", "maid_night_steps");
            AddCgChapter("侍从 打扫高处", "maid_trade_shutters");
            AddCgChapter("侍从 兔女郎Play", "maid_night_costume");
            AddCgChapter("侍从 黄金体验", "maid_night_encore");
            AddCgChapter("后宫 听色情故事", "dual_trade_dice");
            AddCgChapter("后宫 莉迪亚邀请", "dual_night_bath");
            AddCgChapter("后宫 争宠", "dual_trade_brooch");
            AddCgChapter("后宫 恒温水疗池", "dual_night_pool");
            AddCgChapter("后宫 双人接吻", "dual_night_fireworks");
            AddCgChapter("后宫 双人床上邀请", "dual_night_hotel");
            AddCgChapter("革命军 坐在窗沿", "rev_trade_sill");
            AddCgChapter("革命军 皮衣摩托狂飙", "rev_ride");
            AddCgChapter("革命军 旧伤", "rev_trade_wrist");
            AddCgChapter("革命军 出发前夜", "rev_night_departure");
            AddCgChapter("革命军 皮衣Play", "rev_night_jacket");
            AddCgChapter("革命军 按摩Play", "rev_night_barracks");
        }
    }
}
