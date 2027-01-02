using System;

namespace EleanorRomance
{
    /// <summary>Scene builders for the Lydia dual-romance extension.</summary>
    public static class DualStory
    {
        public static StoreClient CreateScene(string id)
        {
            if(id.StartsWith("dv",StringComparison.Ordinal))return DualV2Story.Create(id);
            switch (id)
            {
                case "entry": return CreateD01();
                case "reward": return CreateReward();
                case "daily": return CreateDaily();
                default:
                    ModEntry.LogError("Dual scene body not connected yet: " + id);
                    return null;
            }
        }

        private static StoreClient Lydia(string id)
        {
            return EleanorStory.NewNpcClient(id, L.Get("er_name_lydia"),
                EleanorStory.LydiaSpriteKey(), EleanorStory.FactionKind.Upper);
        }

        private static StoreClient Ready(StoreClient client, Dialogue root, string presentationBlock = null)
        {
            var presentation = presentationBlock == null ? null : DualContent.GetPresentation(presentationBlock);
            if (presentation != null)
                root.SetStartAction(() => StoryPresentation.Apply(presentation));
            client.mainDialogue = root;
            client.CompleteClientCreation();
            return client;
        }

        private static void Finish(Dialogue root, string scene, Action commit)
        {
            DualText.Finish(root, () =>
            {
                commit?.Invoke();
                DualDirector.CompleteScene(scene);
            });
        }

        /// <summary>
        /// Lydia is an Upper Level patron, never a seller. Scenes using this
        /// helper continue the written conversation, then let her buy luxury,
        /// art or high-end stock through the native haggling flow. The scene
        /// commits only when she leaves, so a mid-visit save cannot skip the
        /// trade half.
        /// </summary>
        private static void FinishAfterTrade(StoreClient client, string scene, Action commit = null, int budget = 500)
        {
            bool bought = false;
            client.clientIntent = StoreClient.ClientIntent.BUY;
            client.clientBuyingTagList.Add(TypeHelper.LUXURY_ITEM);
            client.clientBuyingTagList.Add(TypeHelper.ART);
            client.clientBuyingTagList.Add(TypeHelper.HIGHEND);
            client.SetBudget(budget);
            client.onItemBought += (item, paid) => { if (item != null) bought = true; };
            StoryEngine.InterceptDismiss(client,
                () => StoryEngine.Text(L.Get("er_name_lydia"),
                    L.Get(bought ? "er_dual_trade_close_bought" : "er_dual_trade_close_none")),
                () =>
                {
                    commit?.Invoke();
                    DualDirector.CompleteScene(scene);
                });
        }

        private static StoreClient CreateD01()
        {
            StoreClient client = Lydia("dual_d01");

            Dialogue root = DualText.BuildForChoice(
                "d01_b001", "d01_b002", "d01_b003", "d01_b006", "d01_b007", "d01_b010");
            Dialogue accept = DualText.Build("d01_b011");
            Dialogue decline = DualText.Build("d01_b012");
            DualText.Finish(accept, () =>
            {
                DualState.Accept();
                DualState.Flag("d.act1", true);
                DualDirector.CompleteScene("entry");
            });
            DualText.Finish(decline, () =>
            {
                DualState.Entry = 3;
                DualDirector.CompleteScene("entry");
            });
            DualText.Choices(root,
                DualText.Choice("d01_c3_1", accept),
                DualText.Choice("d01_c3_2", decline));

            return Ready(client, root, "d01_b001");
        }

        private static StoreClient CreateReward()
        {
            int stage = DualRewards.DueRewrittenReward(DualState.Today);
            if (stage == 0) return null;
            var client = Lydia("dual_reward");
            var root = StoryEngine.Text(client.displayName,
                L.Get(DualRewards.Received(stage) ? "er_dual_claim_line" : "er_dual_reputation_gift",
                    DualRewards.Name(stage)));
            Finish(root, "reward", () =>
            {
                if (!DualRewards.Give(stage)) StoryDirector.Notify(L.Get("er_dual_plaque_full"));
                DualState.SetInt("reward.visit_day", DualState.Today);
            });
            return Ready(client, root);
        }

        private static StoreClient Eleanor(string id, string sprite = ModConstants.EleanorPlainCasualPortrait)
        {
            return EleanorStory.NewEleanorClient(id, sprite, StoreClient.ClientIntent.DIALOGUE);
        }

        private static StoreClient CreateDaily()
        {
            if (WorldContext.IsUpperHousehold && !WorldContext.MilestoneShown("ul_household"))
            {
                StoreClient tea = Eleanor("dual_daily_ul_tea");
                Dialogue teaRoot = DualText.Build("dr_daily_6_open_ul");
                if (teaRoot != null)
                {
                    DualText.Finish(teaRoot, () =>
                    {
                        WorldContext.MarkMilestoneShown("ul_household");
                        DualState.LastDailyDay = DualState.Today;
                        DualDirector.CompleteScene("daily");
                    });
                    return Ready(tea, teaRoot);
                }
            }
            StoreClient milestone = PostEndingDaily.TryCreateWorldMilestoneClient(
                "dual", ModConstants.EleanorPlainCasualPortrait, true, () =>
                {
                    DualState.LastDailyDay = DualState.Today;
                    DualDirector.CompleteScene("daily");
                });
            if (milestone != null) return milestone;

            int rotation = DualState.DailyIndex % 3;
            int index = rotation + 1;
            bool trio = index == 1;
            bool lydia = index == 2;
            StoreClient client = (trio || lydia) ? Lydia("dual_daily_" + index)
                : Eleanor("dual_daily_" + index);
            Dialogue root = trio
                ? DualText.BuildBackup(L.Eleanor, "dr_daily_1_open")
                : lydia
                    ? DualText.Build("dr_daily_2_open", "dr_daily_2_shop")
                    : DualText.Build("dr_daily_3_open");
            if (root == null) root = StoryEngine.Text(L.Get("er_name_narrator"), L.Get("er_dual_entry_resume"));
            Action advance = () =>
            {
                DualState.DailyIndex = (rotation + 1) % 3;
                DualState.LastDailyDay = DualState.Today;
            };
            if (lydia) FinishAfterTrade(client, "daily", advance, 300);
            else DualText.Finish(root, () =>
            {
                advance();
                DualDirector.CompleteScene("daily");
            });
            return Ready(client, root, trio ? "dr_daily_1_open" : null);
        }

    }
}
