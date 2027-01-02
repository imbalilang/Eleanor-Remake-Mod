using System;

namespace EleanorRomance
{
    /// <summary>
    /// Harem-line v2 scene graphs: window (dv01-dv03), protection (dv04-dv07),
    /// double helix (dv08-dv11) and ending (dv12-dv13). Each record is one
    /// client visit; branch and common blocks come from Content/dual_romance_v04.json.
    /// </summary>
    internal static class DualV2Story
    {
        private const string LydiaKey = "Lydia";
        private static string LydiaName => L.Get("er_name_lydia");

        private static Dialogue Build(string companion, params string[] ids)
        {
            if (string.IsNullOrEmpty(companion)) return DualText.Build(ids);
            string name = companion == LydiaKey ? LydiaName : L.Eleanor;
            return DualText.BuildBackup(name, ids);
        }

        private static Dialogue BuildForChoice(string companion, params string[] ids)
        {
            if (string.IsNullOrEmpty(companion)) return DualText.BuildForChoice(ids);
            string name = companion == LydiaKey ? LydiaName : L.Eleanor;
            return DualText.BuildBackupForChoice(name, ids);
        }

        private static void PrepareClosingRewrite(string scene)
        {
            string revision = "closing.revision." + scene;
            if (DualState.Int(revision) >= 1) return;
            if (!DualState.Done(scene))
                for (int block = 1; block <= 4; block++)
                    DualState.SetInt("cursor." + scene + "_b" + block.ToString("000"), 0);
            DualState.SetInt(revision, 1);
        }

        public static StoreClient Create(string id)
        {
            switch (id)
            {
                case "dv01": return CreateDv01();
                case "dv02": return CreateDv02();
                case "dv03": return CreateDv03();
                case "dv04": return CreateDv04();
                case "dv05": return CreateDv05();
                case "dv06": return CreateDv06();
                case "dv07": return CreateDv07();
                case "dv08": return CreateDv08();
                case "dv09": return CreateDv09();
                case "dv10": return CreateDv10();
                case "dv11": return CreateDv11();
                case "dv12": PrepareClosingRewrite("dv12"); return CreateDv12();
                case "dv13": PrepareClosingRewrite("dv13"); return CreateDv13();
                default:
                    ModEntry.LogError("Unknown harem v2 scene: " + id);
                    return null;
            }
        }

        private static StoreClient Lydia(string id) => EleanorStory.NewNpcClient(
            id, L.Get("er_name_lydia"), EleanorStory.LydiaSpriteKey(), EleanorStory.FactionKind.Upper);

        private static StoreClient LydiaDate(string id) => EleanorStory.NewNpcClient(
            id, L.Get("er_name_lydia"), PortraitCompat.ResolveLydiaDate(), EleanorStory.FactionKind.Upper);

        private static StoreClient Eleanor(string id) => EleanorStory.NewEleanorClient(
            id, ModConstants.EleanorPlainCasualPortrait, StoreClient.ClientIntent.DIALOGUE);

        private static StoreClient Thug(string id) => EleanorStory.NewNpcClient(
            id, L.Get("er_name_thug"), "maleBM5", EleanorStory.FactionKind.BlackMarket);

        private static StoreClient Ready(StoreClient client, Dialogue root, string presentationBlock = null)
        {
            var presentation = presentationBlock == null ? null : DualContent.GetPresentation(presentationBlock);
            if (presentation != null) root.SetStartAction(() => StoryPresentation.Apply(presentation));
            client.mainDialogue = root;
            client.CompleteClientCreation();
            return client;
        }

        private static void Finish(StoreClient client, Dialogue root, string scene, Action flags = null)
        {
            DualText.Finish(root, () =>
            {
                flags?.Invoke();
                DualState.SetSceneDay(scene, DualState.Today);
                DualDirector.CompleteScene(scene);
            });
        }

        private static StoreClient Single(StoreClient client, string scene, string companion,
            string block, string presentationBlock = null, Action flags = null)
        {
            Dialogue root = Build(companion, block);
            Finish(client, root, scene, flags);
            return Ready(client, root, presentationBlock);
        }

        /// <summary>
        /// Linear root + one choice point. Non-mainline options map to their branch
        /// blocks in ascending option order; every branch continues through the
        /// common block. The mainline option goes straight to the common block.
        /// </summary>
        private static StoreClient SimpleChoice(StoreClient client, string scene, string companion,
            int choiceNumber, string rootBlock, string commonBlock, int mainline,
            string[] branchBlocks, string presentationBlock = null, Action flags = null)
        {
            Dialogue root = BuildForChoice(companion, rootBlock);
            Dialogue common = string.IsNullOrEmpty(commonBlock) ? null : Build(companion, commonBlock);
            Dialogue[] branches = new Dialogue[branchBlocks.Length];
            for (int i = 0; i < branchBlocks.Length; i++)
                branches[i] = Build(companion, branchBlocks[i], commonBlock);

            int options = branchBlocks.Length + 1;
            var choices = new StoryEngine.Choice[options];
            string prefix = scene + "_c" + choiceNumber + "_";
            int branchIndex = 0;
            for (int opt = 1; opt <= options; opt++)
            {
                Dialogue target = opt == mainline ? common : branches[branchIndex++];
                choices[opt - 1] = DualText.Choice(prefix + opt, target);
            }
            DualText.Choices(root, choices);
            Finish(client, root, scene, flags);
            return Ready(client, root, presentationBlock);
        }

        private static StoreClient CreateDv01()
        {
            StoreClient client = Lydia("dual_dv01");
            var tracker = ConfigureLydiaLuxuryBuy(client, 500);
            Dialogue root = Build("Eleanor", "dv01_b001", "dv01_b004", "dv01_shop");
            StoryEngine.InterceptDismiss(client, () => TradeOutcome("dv01", "Eleanor", tracker, seller: false), () =>
            {
                DualState.SetSceneDay("dv01", DualState.Today);
                DualDirector.CompleteScene("dv01");
            });
            return Ready(client, root, "dv01_b001");
        }

        private static StoryEngine.DealTracker ConfigureLydiaLuxuryBuy(StoreClient client, int budget)
        {
            client.clientIntent = StoreClient.ClientIntent.BUY;
            client.clientBuyingTagList.Add(TypeHelper.LUXURY_ITEM);
            client.clientBuyingTagList.Add(TypeHelper.ART);
            client.clientBuyingTagList.Add(TypeHelper.HIGHEND);
            client.SetBudget(budget);
            var tracker = new StoryEngine.DealTracker();
            client.onItemBought += (item, paid) =>
            {
                if (item != null) tracker.Record(item, paid, eleanorIsSeller: false);
            };
            return tracker;
        }

        private static Dialogue TradeOutcome(string prefix, string companion, StoryEngine.DealTracker tracker, bool seller)
        {
            string suffix = !tracker.Any ? "_t_none"
                : seller ? (tracker.Lowball ? "_t_low" : tracker.Discount ? "_t_over" : "_t_fair")
                : (tracker.Overcharge ? "_t_over" : tracker.Discount ? "_t_disc" : "_t_fair");
            string label = prefix + suffix;
            DualState.SetInt("cursor." + label, 0);
            return Build(companion, label);
        }

        private static void SpawnDv08Stock()
        {
            if (!DualState.Writable) return;
            StoryEngine.StockCounter("er.dual.stock.dv08", false, false,
                ("cup_noodle", TableMaster.packedFoodTable), ("processed_meat", TableMaster.packedFoodTable),
                ("water_ration_small", null), ("kotton_fabric", null), ("kotton_fabric", null));
        }

        private static StoreClient CreateDv02()
        {
            StoreClient client = Lydia("dual_dv02");
            Dialogue root = BuildForChoice("Eleanor", "dv02_b001");
            Dialogue hidden = Build("Eleanor", "dv02_b002");
            Dialogue common = Build("Eleanor", "dv02_b003");
            DualText.Choices(root,
                DualText.Choice("dv02_c2_1", common),
                DualText.Choice("dv02_c2_2", hidden,
                    () => DualState.Flag("dv02.c2_hidden", true)));
            Finish(client, root, "dv02");
            return Ready(client, root, "dv02_b001");
        }

        private static StoreClient CreateDv03()
        {
            StoreClient client = Lydia("dual_dv03");
            client.clientIntent = StoreClient.ClientIntent.BUY;
            client.clientBuyingTagList.Add("FOOD");
            client.SetBudget(120);

            var tracker = new StoryEngine.DealTracker();
            client.onItemBought += (item, paid) =>
            {
                if (item != null) tracker.Record(item, paid, eleanorIsSeller: false);
            };

            Dialogue root = Build("Eleanor", "dv03_b001", "dv03_b003", "dv03_snack");
            StoryEngine.InterceptDismiss(client, () => TradeReaction(tracker), () =>
            {
                DualState.SetSceneDay("dv03", DualState.Today);
                DualDirector.CompleteScene("dv03");
            });
            return Ready(client, root, "dv03_b001");
        }

        private static Dialogue TradeReaction(StoryEngine.DealTracker tracker)
        {
            string label = !tracker.Any ? "dv03_b007"
                : tracker.Dominant == 'F' ? "dv03_b004"
                : tracker.Dominant == 'D' ? "dv03_b005"
                : "dv03_b006";
            DualState.SetInt("cursor." + label, 0);
            return Build("Eleanor", label);
        }

        private static StoreClient CreateDv04()
        {
            StoreClient client = Thug("dual_dv04");
            bool clout = WorldContext.HasStreetClout
                || WorldContext.HasBlackMarketRespect
                || WorldContext.IsArmedOrAlarmed;
            Dialogue root = clout
                ? Build(null, "dv04_clout")
                : Build(null, "dv04_b001", "dv04_b004");
            Finish(client, root, "dv04");
            return Ready(client, root);
        }

        private static StoreClient CreateDv05()
        {
            bool sec = WorldContext.HasSecStanding;
            bool clout = WorldContext.HasStreetClout;
            string block = (sec && clout) ? "dv05_b001_both"
                : sec ? "dv05_b001_sec"
                : clout ? "dv05_b001_clout"
                : "dv05_b001";
            return Single(Lydia("dual_dv05"), "dv05", "Eleanor", block, block);
        }

        private static StoreClient CreateDv06()
        {
            StoreClient client = Lydia("dual_dv06");
            string openBlock = WorldContext.HasSecStanding ? "dv06_b001_sec" : "dv06_b001";
            bool clout = WorldContext.HasStreetClout;
            bool gun = WorldContext.HasGunDeterrence;
            bool alarm = !gun && WorldContext.HasActiveAlarm;
            Dialogue root;
            if (clout)
            {
                root = gun
                    ? Build("Eleanor", openBlock, "dv06_b003_clout_a", "dv06_b003_gun", "dv06_b003_clout_b")
                    : alarm
                        ? Build("Eleanor", openBlock, "dv06_b003_clout_a", "dv06_b003_alarm", "dv06_b003_clout_b")
                        : Build("Eleanor", openBlock, "dv06_b003_clout_a", "dv06_b003_clout_b");
            }
            else if (gun || alarm)
            {
                string deter = gun ? "dv06_b003_gun" : "dv06_b003_alarm";
                root = Build("Eleanor", openBlock, "dv06_b003_def_a", deter, "dv06_b003_def_b");
            }
            else
            {
                root = Build("Eleanor", openBlock, "dv06_b003");
            }
            Finish(client, root, "dv06", () =>
            {
                DualState.Flag("dv06.injured", true);
                DualState.Flag("dv06.store_damaged", true);
            });
            return Ready(client, root, openBlock);
        }

        private static StoreClient CreateDv07() => Single(Eleanor("dual_dv07"),
            "dv07", "Lydia", "dv07_b001", "dv07_b001");

        private static StoreClient CreateDv08()
        {
            StoreClient client = EleanorStory.NewEleanorClient(
                "dual_dv08", ModConstants.EleanorPlainCasualPortrait, StoreClient.ClientIntent.SELL);
            client.SetWholesale(20);
            var tracker = new StoryEngine.DealTracker();
            client.onItemSold += (item, paid) =>
            {
                if (item != null) tracker.Record(item, paid, eleanorIsSeller: true);
            };
            Dialogue root = Build(null, "dv08_b001", "dv08_b004");
            StoryEngine.OnDialogueFinished(root, () =>
            {
                SpawnDv08Stock();
                if (!DualState.Flag("cg.dv08_shown"))
                {
                    DualState.Flag("cg.dv08_shown", true);
                    StoryEngine.ShowMidDialogueCg(
                        next => EndingPageUI.ShowChapterPage("er_cg_dv08_title", "er_event_harem_first_kiss_cg", "er_cg_dv08_text", next),
                        () => Build(null, "dv08_b005"),
                        null);
                }
            });
            StoryEngine.InterceptDismiss(client, () => TradeOutcome("dv08", null, tracker, seller: true), () =>
            {
                DualState.Relation = 1;
                DualState.Flag("d.act3a", true);
                DualState.SetSceneDay("dv08", DualState.Today);
                DualDirector.CompleteScene("dv08");
            });
            return Ready(client, root);
        }

        private static StoreClient CreateDv09()
        {
            StoreClient client = LydiaDate("dual_dv09");
            string open = (WorldContext.HasStreetClout || WorldContext.HasSecStanding || WorldContext.HasUpperPrestige)
                ? "dv09_b001_world" : "dv09_b001";
            Dialogue root = Build(null, open, "dv09_b004");
            Finish(client, root, "dv09", () => DualState.Flag("dv09.agreed", true));
            return Ready(client, root);
        }

        private static StoreClient CreateDv10()
        {
            StoreClient client = LydiaDate("dual_dv10");
            Dialogue root = Build(null, "dv10_b001", "dv10_b004");
            StoryEngine.OnDialogueFinished(root, DualClosingDay.Finish);
            return Ready(client, root);
        }

        private static StoreClient CreateDv11()
        {
            StoreClient client = Lydia("dual_dv11");
            var tracker = ConfigureLydiaLuxuryBuy(client, 500);
            Dialogue root = Build(null, "dv11_b001", "dv11_b004", "dv11_shop");
            StoryEngine.InterceptDismiss(client, () => TradeOutcome("dv11", null, tracker, seller: false), () =>
            {
                DualState.Flag("dv11.told", true);
                DualState.Flag("d.act3b", true);
                DualState.SetSceneDay("dv11", DualState.Today);
                DualDirector.CompleteScene("dv11");
            });
            return Ready(client, root);
        }

        private static StoreClient CreateDv12() => SimpleChoice(Lydia("dual_dv12"),
            "dv12", null, 1, "dv12_b001", "dv12_b004", 1,
            new[] { "dv12_b002", "dv12_b003" }, null,
            () => DualState.Flag("d.act4a", true));

        private static StoreClient CreateDv13()
        {
            StoreClient client = Eleanor("dual_dv13");
            Dialogue root = BuildForChoice("Lydia", "dv13_b001");
            Dialogue branch = Build("Lydia", "dv13_b002", "dv13_b004");
            Dialogue branch3 = Build("Lydia", "dv13_b003", "dv13_b004");
            Dialogue common = Build("Lydia", "dv13_b004");
            DualText.Choices(root,
                DualText.Choice("dv13_c2_1", branch),
                DualText.Choice("dv13_c2_2", branch3),
                DualText.Choice("dv13_c2_3", common));
            StoryEngine.OnDialogueFinished(root, () =>
            {
                DualDirector.CompleteScene("dv13", () =>
                {
                    DualState.Relation = 2;
                    DualState.Flag("d.act4", true);
                });
                DualDirector.FinishRewrittenCore();
                StoryEngine.ShowMidDialogueCg(
                    next => EndingPageUI.ShowChapterPage("er_cg_dv13_title", "er_event_harem_nod_cg", "er_cg_dv13_text", next),
                    () =>
                    {
                        Dialogue post = Build("Lydia", "dv13_b005");
                        if (post != null)
                            post.SetStartAction(() => StoryPresentation.ShowBackups(
                                ModConstants.LydiaPortraitBeauty, backup1Name: L.Get("er_name_lydia")));
                        return post;
                    },
                    StoryEngine.Dismiss);
            });
            return Ready(client, root, "dv13_b001");
        }
    }
}
